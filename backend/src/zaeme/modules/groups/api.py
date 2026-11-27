"""Groups, their messages and meetings; the personal calendar feed.

Who may do what (see ``core.py``): members of a group see it and answer its meetings,
leaders write messages and plan meetings, ``groups.manage`` acts as leader everywhere and creates,
renames and deletes groups. Anyone else gets 403.
"""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

from ...api.deps import Ctx, Services, module, reader, services_dep, user_dep
from ...api.schemas import MessageOut, Open, Out, Partial, Person, file
from ...core import i18n, modules, pdf, provider
from ...core.i18n import _
from ...core.members import EXTERNAL, full_name
from ..mail import core as mail
from . import core as G
from . import ical

router = APIRouter(prefix="/api/groups", tags=["groups"], dependencies=[Depends(module("groups"))])
meetings_router = APIRouter(prefix="/api", tags=["groups"], dependencies=[Depends(module("groups"))])

ICS = "text/calendar; charset=utf-8"


class GroupIn(BaseModel):
    name: str = ""
    key: str = ""
    description: str = ""


class GroupUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    members: list[str] | None = None
    leaders: list[str] | None = None
    list_address: str | None = None     # the part before the @ ("" removes it; module "addressbooks")


class MessageIn(BaseModel):
    subject: str = ""
    body: str = ""
    email: bool = False


class OptionIn(BaseModel):
    id: str | None = None
    start: str = ""
    end: str | None = None


class RepeatIn(BaseModel):
    """A series: ``freq`` weekly, biweekly, monthly (same day of the month) or monthly-day (same
    weekday, e.g. the second Tuesday); "" for a single meeting. ``skip``: dates left out."""
    freq: str = ""
    until: str = ""
    skip: list[str] = []


class MeetingIn(BaseModel):
    title: str | None = None
    location: str | None = None
    agenda: str | None = None
    start: str | None = None
    end: str | None = None
    options: list[OptionIn] | None = None
    repeat: RepeatIn | None = None      # None on an update: the series stays as it is
    email: bool = False


class EmailIn(BaseModel):
    email: bool = False


class ReplyIn(BaseModel):
    answer: str = ""
    note: str = ""


class VoteIn(BaseModel):
    options: list[str] = []


class DecideIn(BaseModel):
    option: str = ""
    email: bool = False


# ---------------------------------------------------------------- response models
class GroupRef(Out):
    key: str
    name: str


class MeetingOption(Out):
    id: str
    start: str
    end: str | None


class MyReply(Out):
    answer: str
    note: str


class Repeat(Out):
    freq: str
    until: str
    skip: list[str]


class NextDate(Out):
    start: str
    end: str


class Meeting(Open):
    """A meeting or date poll, without the raw replies and votes."""

    id: str
    title: str
    status: str                 # planned, poll or cancelled
    start: str | None
    end: str | None
    options: list[MeetingOption]
    my_reply: MyReply | None
    my_votes: list[str] | None
    counts: dict[str, int]
    group: GroupRef
    location: str | None = None
    agenda: str | None = None
    created_by: str | None = None
    sequence: int | None = None
    repeat: Repeat | None = None        # a series
    next: NextDate | None = None        # a series: its next date (or its last, when it is over)


class MeetingSmall(Out):
    id: str
    title: str
    start: str | None     # a series: its next date
    end: str | None
    location: str


class GroupRow(Out):
    key: str
    name: str
    description: str
    auto: bool
    member_count: int
    member: bool
    leader: bool
    next_meeting: MeetingSmall | None


class GroupList(Out):
    groups: list[GroupRow]
    can_manage: bool


class GroupOut(Out):
    key: str
    name: str
    description: str
    auto: bool
    members: list[Person]
    leaders: list[Person]
    created: str | None
    list_address: str | None      # the part before the @ of the group's list address, if any


class GroupSaved(Out):
    group: GroupOut
    message: str


class GroupMessage(Out):
    id: str
    date: str
    author: str
    author_name: str
    subject: str
    body: str
    mailed: int = 0
    can_delete: bool


class Meetings(Out):
    upcoming: list[Meeting]
    past: list[Meeting]


class GroupDetail(Partial):
    group: GroupOut
    can_lead: bool
    can_manage: bool
    messages: list[GroupMessage]
    meetings: Meetings
    candidates: list[Person] | None = None    # for those who may change the members
    list_domain: str | None = None            # the mail domain of list addresses (module "addressbooks")


class MessageCreated(Out):
    message: str
    mailed: int
    item: GroupMessage


class MeetingSaved(Out):
    meeting: Meeting
    mailed: int
    message: str


class MeetingAnswered(Out):
    meeting: Meeting
    message: str


class ReplyRow(Out):
    member_id: str
    name: str
    answer: str | None
    note: str


class VoteRow(Out):
    member_id: str
    name: str
    options: list[str]
    voted: bool


class MeetingDetail(Out):
    meeting: Meeting
    group: GroupRef
    replies: list[ReplyRow]
    counts: dict[str, int]
    votes: list[VoteRow]
    my_reply: MyReply | None
    my_votes: list[str] | None
    can_lead: bool
    can_answer: bool


class MyMeetings(Out):
    upcoming: list[Meeting]
    polls: list[Meeting]
    feed: bool


class Feed(Out):
    url: str
    message: str


# ---------------------------------------------------------------- helpers
def _mid(ctx: Ctx) -> str | None:
    return (ctx.member or {}).get("id")


def _groups(ctx: Ctx) -> G.Groups:
    return G.Groups(ctx.repo, ctx.members, ctx.users)


def _open(ctx: Ctx, key: str) -> tuple[G.Groups, G.Group, bool]:
    """(groups, group, may lead); 404 for an unknown group, 403 for someone not in it."""
    gs = _groups(ctx)
    group = gs.get(key)
    if not group:
        raise HTTPException(404)
    view, lead = gs.access(group, _mid(ctx), ctx.can("groups.manage"))
    if not view:
        raise HTTPException(403)
    return gs, group, lead


def _lead(ctx: Ctx, key: str) -> tuple[G.Groups, G.Group]:
    gs, group, lead = _open(ctx, key)
    if not lead:
        raise HTTPException(403)
    return gs, group


def _meeting_or_404(gs: G.Groups, group: G.Group, meeting_id: str) -> dict:
    m = gs.meeting(group, meeting_id)
    if not m:
        raise HTTPException(404)
    return m


def _mail_base(ctx: Ctx, email: bool) -> str | None:
    """The address for the links in the e-mails, checked before the write; None: no e-mail."""
    return ctx.external("") if email and ctx.has("mail") else None


def _meeting_path(group: G.Group, m: dict) -> str:
    return f"/groups/{group.key}/meetings/{m['id']}"


def group_out(gs: G.Groups, group: G.Group) -> dict:
    return {"key": group.key, "name": group.label, "description": group.description, "auto": group.auto,
            "members": gs.people(gs.member_ids(group)), "leaders": gs.people(gs.leader_ids(group)),
            "created": group.created or None, "list_address": group.list_address or None}


def meeting_out(gs: G.Groups, group: G.Group, m: dict, member_id: str | None) -> dict:
    """A meeting without the raw replies and votes, with counts and the user's own answer."""
    out = {k: v for k, v in m.items() if k not in ("replies", "votes", "options")}
    out.setdefault("end", None)
    out["options"] = m.get("options") or [] if m.get("status") == "poll" else []
    reply = (m.get("replies") or {}).get(member_id or "")
    out["my_reply"] = {"answer": reply["answer"], "note": reply.get("note", "")} if reply else None
    out["my_votes"] = (m.get("votes") or {}).get(member_id or "") if m.get("status") == "poll" else None
    out["counts"] = gs.counts(group, m)
    out["group"] = {"key": group.key, "name": group.label}
    nxt = G.next_date(m)
    if nxt:
        out["next"] = {"start": nxt[0], "end": nxt[1]}
    return out


def _small(m: dict | None) -> dict | None:
    if not m:
        return None
    start, end = G.next_date(m) or (m.get("start"), m.get("end"))
    return {"id": m["id"], "title": m.get("title", ""), "start": start, "end": end,
            "location": m.get("location", "")}


def _reply_to(ctx: Ctx) -> str | None:
    return (ctx.member or {}).get("email") or None


def _mail_meeting(ctx: Ctx, gs: G.Groups, group: G.Group, m: dict, kind: str, base: str | None) -> int:
    if base is None:
        return 0
    return mail.queue_meeting(ctx.repo, group, m, kind, gs.mail_recipients(group, exclude=_mid(ctx)),
                              ctx.config.base_url, base + _meeting_path(group, m), _reply_to(ctx))


def _saved(text: str, mailed: int) -> str:
    return text + (" " + _("%(n)s E-Mails werden versandt.", n=mailed) if mailed else "")


def _ics_response(text: str, filename: str | None = None) -> Response:
    headers = {"Content-Disposition": f"attachment; filename={filename}"} if filename else {}
    return Response(text.encode("utf-8"), media_type=ICS, headers=headers)


# ---------------------------------------------------------------- groups
@router.get("", response_model=GroupList)
def groups_list(ctx: Ctx = Depends(reader("members.read"))):
    gs = _groups(ctx)
    manage, me = ctx.can("groups.manage"), _mid(ctx)
    rows = []
    for g in gs.all():
        ids = gs.member_ids(g)
        if not manage and me not in ids:
            continue
        rows.append({"key": g.key, "name": g.label, "description": g.description, "auto": g.auto,
                     "member_count": len(ids), "member": bool(me) and me in ids,
                     "leader": bool(me) and me in gs.leader_ids(g), "next_meeting": _small(gs.next_meeting(g))})
    return {"groups": rows, "can_manage": manage}


@router.post("", status_code=201, response_model=GroupSaved)
def group_create(body: GroupIn, ctx: Ctx = Depends(user_dep)):
    ctx.require("groups.manage")
    gs = _groups(ctx)
    with ctx.write("Gruppe angelegt"):
        group = gs.create(body.name, body.key or None, body.description)
    return {"group": group_out(gs, group), "message": _("Gruppe «%(name)s» angelegt.", name=group.label)}


@router.get("/{key}", response_model=GroupDetail)
def group_detail(key: str, ctx: Ctx = Depends(reader("members.read"))):
    gs, group, lead = _open(ctx, key)
    manage, me = ctx.can("groups.manage"), _mid(ctx)
    upcoming, past = gs.split(gs.meetings(group))
    data = {
        "group": group_out(gs, group), "can_lead": lead, "can_manage": manage,
        "messages": [dict(m, can_delete=manage or (bool(me) and m.get("author") == me))
                     for m in gs.messages(group)],
        "meetings": {"upcoming": [meeting_out(gs, group, m, me) for m in upcoming],
                     "past": [meeting_out(gs, group, m, me) for m in past]},
    }
    if lead and not group.auto:
        data["candidates"] = gs.people(gs.current)
    if ctx.has("addressbooks"):
        data["list_domain"] = provider.domain(ctx.config) or None
    return data


@router.put("/{key}", response_model=GroupSaved)
def group_update(key: str, body: GroupUpdate, ctx: Ctx = Depends(user_dep)):
    if not ctx.has("addressbooks"):           # list addresses belong to the module "addressbooks"
        body.list_address = None
    # read and check under the lock: a save that started meanwhile, a removed leader or a
    # deleted group is seen here, and a partial update never writes back another request's old fields
    with ctx.write(f"Gruppe geändert ({key})"):
        gs, group = _lead(ctx, key)
        if group.auto:
            raise G.GroupError(_("Automatische Gruppen können nicht geändert werden."))
        if not ctx.can("groups.manage"):      # leaders change the members only
            changed = (body.name is not None and body.name.strip() != group.name
                       or body.description is not None and body.description.strip() != group.description
                       or body.leaders is not None and set(body.leaders) != set(gs.leader_ids(group))
                       or body.list_address is not None and body.list_address.strip().lower() != group.list_address)
            if changed:
                raise HTTPException(403)
            body = GroupUpdate(members=body.members)
        group = gs.update(group, body.name, body.description, body.members, body.leaders, body.list_address)
    return {"group": group_out(gs, group), "message": _("Gespeichert.")}


@router.delete("/{key}", response_model=MessageOut)
def group_delete(key: str, ctx: Ctx = Depends(user_dep)):
    ctx.require("groups.manage")
    gs = _groups(ctx)
    group = gs.get(key)
    if not group:
        raise HTTPException(404)
    with ctx.write(f"Gruppe gelöscht ({group.key})"):
        gs.delete(group)
    return {"message": _("Gruppe «%(name)s» gelöscht.", name=group.label)}


# ---------------------------------------------------------------- messages
@router.post("/{key}/messages", status_code=201, response_model=MessageCreated)
def message_create(key: str, body: MessageIn, ctx: Ctx = Depends(user_dep)):
    gs, group = _lead(ctx, key)
    send = body.email and ctx.has("mail")
    recipients = gs.mail_recipients(group, exclude=_mid(ctx)) if send else []
    base = _mail_base(ctx, bool(recipients))
    author_name = full_name(ctx.member) or ctx.user["username"]
    with ctx.write(f"Nachricht an Gruppe {group.key}"):
        msg = gs.add_message(group, _mid(ctx) or "", author_name, body.subject, body.body, len(recipients))
    mailed = mail.queue_group_message(ctx.repo, group, msg, recipients, _reply_to(ctx),
                                      f"{base}/groups/{group.key}") if recipients else 0
    return {"message": _saved(_("Nachricht gespeichert."), mailed), "mailed": mailed,
            "item": dict(msg, can_delete=True)}


@router.delete("/{key}/messages/{msg_id}", response_model=MessageOut)
def message_delete(key: str, msg_id: str, ctx: Ctx = Depends(user_dep)):
    gs, group, __ = _open(ctx, key)
    msg = gs.message(group, msg_id)
    if not msg:
        raise HTTPException(404)
    me = _mid(ctx)
    if not (ctx.can("groups.manage") or (me and msg.get("author") == me)):
        raise HTTPException(403)
    with ctx.write(f"Nachricht gelöscht ({group.key}/{msg_id})"):
        gs.delete_message(group, msg_id)
    return {"message": _("Nachricht gelöscht.")}


# ---------------------------------------------------------------- meetings
def _meeting_data(body: MeetingIn) -> dict:
    data = body.model_dump(exclude={"email"})
    if body.options is not None:
        data["options"] = [o.model_dump() for o in body.options]
    if body.repeat is None:
        data.pop("repeat")
    return data


@router.post("/{key}/meetings", status_code=201, response_model=MeetingSaved)
def meeting_create(key: str, body: MeetingIn, ctx: Ctx = Depends(user_dep)):
    gs, group = _lead(ctx, key)
    base = _mail_base(ctx, body.email)
    with ctx.write(f"Termin angelegt ({group.key})"):
        m = gs.create_meeting(group, _meeting_data(body), _mid(ctx) or ctx.user["username"])
    poll = m["status"] == "poll"
    mailed = _mail_meeting(ctx, gs, group, m, "poll" if poll else "invite", base)
    text = _("Terminumfrage gespeichert.") if poll else _("Termin gespeichert.")
    return {"meeting": meeting_out(gs, group, m, _mid(ctx)), "mailed": mailed, "message": _saved(text, mailed)}


@router.get("/{key}/meetings/{meeting_id}.ics", **file("text/calendar"))
def meeting_ics(key: str, meeting_id: str, ctx: Ctx = Depends(reader("members.read"))):
    gs, group, __ = _open(ctx, key)
    m = _meeting_or_404(gs, group, meeting_id)
    if not m.get("start"):
        raise G.GroupError(_("Für diese Terminumfrage ist noch kein Datum festgelegt."))
    text = ical.calendar([ical.event(m, group.key, group.label, ctx.config.base_url,
                                     ctx.shown_link(_meeting_path(group, m)))])
    return _ics_response(text, f"{group.key}-{m['id']}.ics")


@router.get("/{key}/meetings/{meeting_id}", response_model=MeetingDetail)
def meeting_detail(key: str, meeting_id: str, ctx: Ctx = Depends(reader("members.read"))):
    gs, group, lead = _open(ctx, key)
    m = _meeting_or_404(gs, group, meeting_id)
    me = _mid(ctx)
    ids = gs.member_ids(group)
    replies, votes = m.get("replies") or {}, m.get("votes") or {}
    rows, vote_rows = [], []
    for person in gs.people(ids):
        r = replies.get(person["id"]) or {}
        rows.append({"member_id": person["id"], "name": person["name"], "answer": r.get("answer"),
                     "note": r.get("note", "")})
        if m.get("status") == "poll":
            vote_rows.append({"member_id": person["id"], "name": person["name"],
                              "options": votes.get(person["id"]) or [], "voted": person["id"] in votes})
    out = meeting_out(gs, group, m, me)
    return {"meeting": out, "group": out["group"], "replies": rows, "counts": out["counts"], "votes": vote_rows,
            "my_reply": out["my_reply"], "my_votes": out["my_votes"], "can_lead": lead,
            "can_answer": bool(me) and me in ids}


@router.put("/{key}/meetings/{meeting_id}", response_model=MeetingSaved)
def meeting_update(key: str, meeting_id: str, body: MeetingIn, ctx: Ctx = Depends(user_dep)):
    gs, group = _lead(ctx, key)
    _meeting_or_404(gs, group, meeting_id)
    base = _mail_base(ctx, body.email)
    with ctx.write(f"Termin geändert ({group.key}/{meeting_id})"):
        m = gs.update_meeting(group, meeting_id, _meeting_data(body))
    mailed = _mail_meeting(ctx, gs, group, m, "poll" if m["status"] == "poll" else "update", base)
    return {"meeting": meeting_out(gs, group, m, _mid(ctx)), "mailed": mailed,
            "message": _saved(_("Gespeichert."), mailed)}


@router.post("/{key}/meetings/{meeting_id}/cancel", response_model=MeetingSaved)
def meeting_cancel(key: str, meeting_id: str, body: EmailIn, ctx: Ctx = Depends(user_dep)):
    gs, group = _lead(ctx, key)
    _meeting_or_404(gs, group, meeting_id)
    base = _mail_base(ctx, body.email)
    with ctx.write(f"Termin abgesagt ({group.key}/{meeting_id})"):
        m = gs.cancel_meeting(group, meeting_id)
    mailed = _mail_meeting(ctx, gs, group, m, "cancel", base)
    return {"meeting": meeting_out(gs, group, m, _mid(ctx)), "mailed": mailed,
            "message": _saved(_("Termin abgesagt."), mailed)}


@router.post("/{key}/meetings/{meeting_id}/reply", response_model=MeetingAnswered)
def meeting_reply(key: str, meeting_id: str, body: ReplyIn, ctx: Ctx = Depends(user_dep)):
    gs, group, __ = _open(ctx, key)
    _meeting_or_404(gs, group, meeting_id)
    with ctx.write(f"Antwort auf Termin ({group.key}/{meeting_id})"):
        m = gs.reply(group, meeting_id, _mid(ctx), body.answer, body.note)
    return {"meeting": meeting_out(gs, group, m, _mid(ctx)), "message": _("Antwort gespeichert.")}


@router.post("/{key}/meetings/{meeting_id}/vote", response_model=MeetingAnswered)
def meeting_vote(key: str, meeting_id: str, body: VoteIn, ctx: Ctx = Depends(user_dep)):
    gs, group, __ = _open(ctx, key)
    _meeting_or_404(gs, group, meeting_id)
    with ctx.write(f"Abstimmung zu Termin ({group.key}/{meeting_id})"):
        m = gs.vote(group, meeting_id, _mid(ctx), body.options)
    return {"meeting": meeting_out(gs, group, m, _mid(ctx)), "message": _("Abstimmung gespeichert.")}


@router.post("/{key}/meetings/{meeting_id}/decide", response_model=MeetingSaved)
def meeting_decide(key: str, meeting_id: str, body: DecideIn, ctx: Ctx = Depends(user_dep)):
    gs, group = _lead(ctx, key)
    _meeting_or_404(gs, group, meeting_id)
    base = _mail_base(ctx, body.email)
    with ctx.write(f"Termin festgelegt ({group.key}/{meeting_id})"):
        m = gs.decide(group, meeting_id, body.option)
    mailed = _mail_meeting(ctx, gs, group, m, "invite", base)
    return {"meeting": meeting_out(gs, group, m, _mid(ctx)), "mailed": mailed,
            "message": _saved(_("Datum festgelegt."), mailed)}


# ---------------------------------------------------------------- all my meetings, calendar feed
def _need_member(ctx: Ctx) -> str:
    me = _mid(ctx)
    if not me:
        raise G.GroupError(_("Dafür braucht dein Login einen Mitgliederdatensatz."))
    return me


@meetings_router.get("/meetings", response_model=MyMeetings)
def my_meetings(ctx: Ctx = Depends(user_dep)):
    gs, me = _groups(ctx), _mid(ctx)
    upcoming, polls = [], []
    for g in gs.groups_of(me):
        coming, __ = gs.split(gs.meetings(g))
        for m in coming:
            (polls if m.get("status") == "poll" else upcoming).append(meeting_out(gs, g, m, me))
    upcoming.sort(key=G.sort_key)
    polls.sort(key=G.sort_key)
    return {"upcoming": upcoming, "polls": polls, "feed": G.has_token(ctx.repo, me)}


@meetings_router.post("/meetings/feed", response_model=Feed)
def feed_create(ctx: Ctx = Depends(user_dep)):
    me = _need_member(ctx)
    token = G.create_token(ctx.repo, me)
    path = f"/api/calendar/{token}.ics"
    base = ctx.config.base_url
    return {"url": base.rstrip("/") + path if base else path,
            "message": _("Dein persönlicher Kalender-Link ist bereit.")}


@meetings_router.delete("/meetings/feed", response_model=MessageOut)
def feed_delete(ctx: Ctx = Depends(user_dep)):
    me = _need_member(ctx)
    G.remove_token(ctx.repo, me)
    return {"message": _("Der Kalender-Link wurde entfernt.")}


@meetings_router.get("/calendar/{token}.ics", **file("text/calendar"))
def calendar_feed(token: str, request: Request, services: Services = Depends(services_dep)):
    """The personal feed: no session, the token in the URL is the key."""
    repo = services.repo
    member_id = G.member_for_token(repo, token)
    login = services.users.for_member(member_id) if member_id else None
    if not login or not login.get("active"):  # the feed ends with the login
        raise HTTPException(404)
    config = request.app.state.config
    base = (config.base_url or str(request.base_url)).rstrip("/")
    gs = G.Groups(repo, services.members, services.users)
    # in the member's language, not in whatever the calendar client asks for
    with i18n.using(pdf.letter_language(repo.settings, services.members.get(member_id))):
        events = [ical.event(m, g.key, g.label, config.base_url,
                             f"{base}/groups/{g.key}/meetings/{m.get('series') or m['id']}")
                  for g, m in gs.feed_meetings(member_id)]
        person = services.members.get(member_id) or {}
        if "assembly" in modules.enabled(repo.settings, config) and person.get("status") != EXTERNAL:   # members only
            from ..assembly import core as assembly

            events += [ical.event(assembly.ical_meeting(a), "assembly", repo.settings.get("name", ""),
                                  config.base_url, f"{base}/assembly/{a['id']}") for a in assembly.feed(repo)]
        if "events" in modules.enabled(repo.settings, config):     # the events the member signed up for
            from ..events import core as event_signups

            since = ical.now_local() - dt.timedelta(days=G.FEED_DAYS)      # like the meetings: recent and coming ones
            events += [ical.event(event_signups.as_meeting(ev), "event", "", config.base_url, f"{base}/events/{ev['id']}")
                       for ev, __ in event_signups.member_signups(repo, member_id) if event_signups.end(ev) >= since]
        return _ics_response(ical.calendar(events, repo.settings.get("name", "")))
