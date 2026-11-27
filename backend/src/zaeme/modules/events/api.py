"""Events with sign-up: the members' pages (``/api/events``) and the public sign-up page without
login (``/api/public/events``).

Who may do what: every logged-in member sees the planned events and signs up with their member
record (an external person only the public ones and those of their groups); ``events.manage``
(board) and the leaders of the event's organising group (module ``groups``) change the event, see the sign-ups and export them as CSV. A public event can be
signed up for without login (name, e-mail, number of people) with the same spam protection as the
membership application: a honeypot field, a signed form token that must be a few seconds old, and
a per-address limit.
"""

from __future__ import annotations

import csv
import datetime as dt
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from itsdangerous import BadSignature, SignatureExpired, TimestampSigner, URLSafeSerializer
from pydantic import BaseModel

from ...api.deps import Ctx, ctx_dep, module, secret_key, user_dep
from ...api.schemas import MessageOut, Out, Partial, file
from ...core import i18n, pdf
from ...core.i18n import _
from ...core.members import full_name
from ...core.util import csv_cell
from ..groups import core as G
from . import core as E

router = APIRouter(prefix="/api/events", tags=["events"], dependencies=[Depends(module("events"))])
public_router = APIRouter(prefix="/api/public/events", tags=["events"], dependencies=[Depends(module("events"))])

MIN_SECONDS = 3            # humans need longer than this to fill the form
MAX_AGE = 24 * 3600
PER_IP = 10                # stored public sign-ups per address and hour


# ---------------------------------------------------------------- request models
class EventIn(BaseModel):
    title: str | None = None
    start: str | None = None
    end: str | None = None
    location: str | None = None
    description: str | None = None
    places: int | None = None          # 0: no limit
    waitlist: bool | None = None
    public: bool | None = None         # also on the public sign-up page, for non-members
    group: str | None = None           # the organising group ("" for none); its leaders manage the event
    signup_until: str | None = None    # "" or None: until the start


class EventMail(BaseModel):
    email: bool = False


class MemberSignupIn(BaseModel):
    people: int = 1
    note: str = ""


class PublicSignupIn(BaseModel):
    name: str = ""
    email: str = ""
    people: int = 1
    note: str = ""
    consent_privacy: bool = False
    token: str = ""
    website: str = ""      # honeypot: invisible to people, bots fill it


class CancelIn(BaseModel):
    token: str = ""


# ---------------------------------------------------------------- response models
class EventCounts(Out):
    confirmed: int        # people with a place
    waiting: int          # people on the waiting list
    signups: int
    free: int | None      # null: no limit


class EventGroup(Out):
    key: str
    name: str


class MySignup(Out):
    id: str
    people: int
    status: str           # confirmed or waiting
    note: str


class Event(Out):
    id: str
    title: str
    start: str
    end: str | None
    location: str
    description: str
    places: int
    waitlist: bool
    public: bool
    status: str           # planned or cancelled
    signup_until: str | None
    open: bool            # one can sign up now
    group: EventGroup | None
    counts: EventCounts
    my_signup: MySignup | None
    can_manage: bool
    purged: int | None    # non-members' sign-ups deleted after the event (DSG)


class EventList(Out):
    upcoming: list[Event]
    past: list[Event]
    can_create: bool
    groups: list[EventGroup]   # the groups the user may organise an event for
    can_manage_all: bool       # events.manage: events of the association, every group's
    retention_days: int


class Signup(Out):
    id: str
    at: str
    name: str
    email: str
    people: int
    status: str
    note: str
    member: str | None


class EventDetail(Partial):
    event: Event
    public_url: str | None                # the public sign-up page, for public events
    signups: list[Signup] | None = None   # for those who manage the event
    groups: list[EventGroup] | None = None   # for those who manage it: the groups they may choose
    can_manage_all: bool
    retention_days: int


class EventSaved(Out):
    event: Event
    message: str


class PublicEvent(Out):
    id: str
    title: str
    start: str
    end: str | None
    location: str
    description: str
    places: int
    free: int | None
    waitlist: bool
    status: str
    open: bool
    signup_until: str | None


class PublicList(Out):
    name: str
    events: list[PublicEvent]


class PublicForm(Out):
    name: str
    event: PublicEvent
    privacy_url: str
    max_people: int
    retention_days: int
    token: str


class SignedUp(Out):
    message: str
    status: str            # confirmed, waiting, or "" (looked like a bot: nothing stored)


# ---------------------------------------------------------------- helpers
def _mid(ctx: Ctx) -> str | None:
    return (ctx.member or {}).get("id")


def _groups(ctx: Ctx) -> G.Groups:
    return G.Groups(ctx.repo, ctx.members, ctx.users)


def can_manage(ctx: Ctx, gs: G.Groups, ev: dict) -> bool:
    if ctx.can("events.manage"):
        return True
    group = gs.get(ev.get("group") or "") if ev.get("group") else None
    me = _mid(ctx)
    return bool(group and me and me in gs.leader_ids(group))


def visible(ctx: Ctx, gs: G.Groups, ev: dict) -> bool:
    """A non-public event is for the members: an external person (``ctx.outsider``) sees it only
    as a person of its organising group, or when they manage it."""
    if not ctx.outsider or ev.get("public") or can_manage(ctx, gs, ev):
        return True
    group = gs.get(ev["group"]) if ev.get("group") else None
    me = _mid(ctx)
    return bool(group and me and me in gs.member_ids(group))


def _lead_groups(ctx: Ctx, gs: G.Groups) -> list[G.Group]:
    """Groups the user may organise events for (``events.manage``: all hand-made ones)."""
    me = _mid(ctx)
    if ctx.can("events.manage"):
        return gs.handmade()
    return [g for g in gs.handmade() if me and me in gs.leader_ids(g)]


def event_out(ctx: Ctx, gs: G.Groups, ev: dict, rows: list[dict] | None = None) -> dict:
    rows = E.signups(ctx.repo, ev["id"]) if rows is None else rows
    group = gs.get(ev["group"]) if ev.get("group") else None
    mine = E.of_member(rows, _mid(ctx))
    return {"id": ev["id"], "title": ev.get("title", ""), "start": ev["start"], "end": ev.get("end"),
            "location": ev.get("location", ""), "description": ev.get("description", ""),
            "places": int(ev.get("places") or 0), "waitlist": bool(ev.get("waitlist")), "public": bool(ev.get("public")),
            "status": ev.get("status", "planned"), "signup_until": ev.get("signup_until") or None,
            "open": E.is_open(ev), "group": {"key": group.key, "name": group.label} if group else None,
            "counts": E.counts(ev, rows),
            "my_signup": {"id": mine["id"], "people": mine["people"], "status": mine["status"],
                          "note": mine.get("note", "")} if mine else None,
            "can_manage": can_manage(ctx, gs, ev), "purged": (ev.get("purged") or {}).get("signups")}


def public_out(ctx: Ctx, ev: dict) -> dict:
    rows = E.signups(ctx.repo, ev["id"])
    return {"id": ev["id"], "title": ev.get("title", ""), "start": ev["start"], "end": ev.get("end"),
            "location": ev.get("location", ""), "description": ev.get("description", ""),
            "places": int(ev.get("places") or 0), "free": E.free(ev, rows), "waitlist": bool(ev.get("waitlist")),
            "status": ev.get("status", "planned"), "open": E.is_open(ev), "signup_until": ev.get("signup_until") or None}


def _event_or_404(ctx: Ctx, event_id: str, gs: G.Groups | None = None) -> dict:
    ev = E.get(ctx.repo, event_id)
    if not ev or not visible(ctx, gs or _groups(ctx), ev):
        raise HTTPException(404)
    return ev


def _manage(ctx: Ctx, event_id: str) -> tuple[G.Groups, dict]:
    gs, ev = _groups(ctx), _event_or_404(ctx, event_id)
    if not can_manage(ctx, gs, ev):
        raise HTTPException(403)
    return gs, ev


def _check_group(ctx: Ctx, gs: G.Groups, key: str | None, current: str = "") -> None:
    """A user without ``events.manage`` organises only for a group they lead, and keeps it."""
    key = (key or "").strip()
    if key and not gs.get(key) or key.startswith(G.AUTO_PREFIX):
        raise E.EventError(_("Unbekannte Gruppe."))
    if not ctx.can("events.manage") and key != current and key not in {g.key for g in _lead_groups(ctx, gs)}:
        raise HTTPException(403)
    if not ctx.can("events.manage") and not key:
        raise HTTPException(403)


def _signer(ctx: Ctx) -> TimestampSigner:
    return TimestampSigner(secret_key(ctx.config), salt="zaeme-event-signup")


def _cancel_serializer(ctx: Ctx) -> URLSafeSerializer:
    return URLSafeSerializer(secret_key(ctx.config), salt="zaeme-event-cancel")


def _event_path(ev: dict) -> str:
    return f"/events/{ev['id']}"


def _public_path(ev: dict) -> str:
    return f"/signup/{ev['id']}"


def _mail(ctx: Ctx, ev: dict, row: dict, kind: str) -> int:
    """One mail about a sign-up while module "mail" is on; with links only when the instance knows
    its public address (``ctx.public_base()``)."""
    if not ctx.has("mail"):
        return 0
    base = ctx.public_base()
    link = cancel = ""
    if base and row.get("member"):
        link = base + _event_path(ev)
    elif base:
        link = base + _public_path(ev) if ev.get("public") else ""
        token = _cancel_serializer(ctx).dumps([ev["id"], row["id"]])
        cancel = f"{base}{_public_path(ev)}?cancel={token}"
    return 1 if E.queue_mail(ctx.repo, ev, row, kind, ctx.config.base_url, link, cancel) else 0


def _status_message(status: str) -> str:
    if status == "waiting":
        return _("Der Anlass ist ausgebucht: du stehst auf der Warteliste. Wird ein Platz frei, rückst du nach.")
    return _("Danke! Deine Anmeldung ist bestätigt.")


# ---------------------------------------------------------------- members' pages
@router.get("", response_model=EventList)
def event_list(ctx: Ctx = Depends(user_dep)):
    gs = _groups(ctx)
    upcoming, past = E.split(E.records(ctx.repo))
    leads = _lead_groups(ctx, gs)
    return {"upcoming": [event_out(ctx, gs, ev) for ev in upcoming if visible(ctx, gs, ev)],
            "past": [event_out(ctx, gs, ev) for ev in past if ctx.can("events.manage") or can_manage(ctx, gs, ev)],
            "can_create": ctx.can("events.manage") or bool(leads), "can_manage_all": ctx.can("events.manage"),
            "groups": [{"key": g.key, "name": g.label} for g in leads],
            "retention_days": E.retention_days(ctx.settings)}


@router.post("", status_code=201, response_model=EventSaved)
def event_create(body: EventIn, ctx: Ctx = Depends(user_dep)):
    gs = _groups(ctx)
    _check_group(ctx, gs, body.group)
    with ctx.write("Anlass ausgeschrieben"):
        ev = E.create(ctx.repo, body.model_dump(), _mid(ctx) or ctx.user["username"])
    return {"event": event_out(ctx, gs, ev, []), "message": _("Anlass «%(title)s» gespeichert.", title=ev["title"])}


@router.get("/{event_id}", response_model=EventDetail)
def event_detail(event_id: str, ctx: Ctx = Depends(user_dep)):
    gs = _groups(ctx)
    ev = _event_or_404(ctx, event_id, gs)
    rows = E.signups(ctx.repo, ev["id"])
    out = {"event": event_out(ctx, gs, ev, rows),
           "public_url": ctx.shown_link(_public_path(ev)) if ev.get("public") else None,
           "can_manage_all": ctx.can("events.manage"), "retention_days": E.retention_days(ctx.settings)}
    if can_manage(ctx, gs, ev):
        out["groups"] = [{"key": g.key, "name": g.label} for g in _lead_groups(ctx, gs)]
        out["signups"] = [{"id": r["id"], "at": r.get("at", ""), "name": r.get("name", ""), "email": r.get("email", ""),
                           "people": int(r.get("people") or 0), "status": r.get("status", ""), "note": r.get("note", ""),
                           "member": r.get("member") or None} for r in rows]
    return out


@router.put("/{event_id}", response_model=EventSaved)
def event_update(event_id: str, body: EventIn, ctx: Ctx = Depends(user_dep)):
    with ctx.write(f"Anlass geändert ({event_id})"):    # checked under the lock
        gs, ev = _manage(ctx, event_id)
        if body.group is not None:
            _check_group(ctx, gs, body.group, ev.get("group") or "")
        ev, moved = E.update(ctx.repo, ev, body.model_dump())
    mailed = sum(_mail(ctx, ev, r, "promoted") for r in moved)
    return {"event": event_out(ctx, gs, ev), "message": _saved(_("Gespeichert."), mailed)}


def _saved(text: str, mailed: int) -> str:
    return text + (" " + _("%(n)s E-Mails werden versandt.", n=mailed) if mailed else "")


@router.post("/{event_id}/cancel", response_model=EventSaved)
def event_cancel(event_id: str, body: EventMail, ctx: Ctx = Depends(user_dep)):
    with ctx.write(f"Anlass abgesagt ({event_id})"):
        gs, ev = _manage(ctx, event_id)
        ev = E.cancel(ctx.repo, ev)
    rows = E.signups(ctx.repo, ev["id"])
    mailed = sum(_mail(ctx, ev, r, "cancelled") for r in rows) if body.email else 0
    return {"event": event_out(ctx, gs, ev, rows), "message": _saved(_("Anlass abgesagt."), mailed)}


@router.delete("/{event_id}", response_model=MessageOut)
def event_delete(event_id: str, ctx: Ctx = Depends(user_dep)):
    with ctx.write(f"Anlass gelöscht ({event_id})"):    # under the lock: a second delete is a 404, not a 500
        __, ev = _manage(ctx, event_id)
        E.delete(ctx.repo, ev)
    return {"message": _("Anlass «%(title)s» gelöscht.", title=ev.get("title", ""))}


@router.get("/{event_id}/signups.csv", **file("text/csv"))
def signups_csv(event_id: str, ctx: Ctx = Depends(user_dep)):
    __, ev = _manage(ctx, event_id)
    status = {"confirmed": _("bestätigt"), "waiting": _("Warteliste")}
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([_("Name"), _("E-Mail"), _("Personen"), _("Status"), _("Mitglied"), _("Bemerkung"), _("Angemeldet am")])
    for r in E.signups(ctx.repo, ev["id"]):
        w.writerow([csv_cell(v) for v in (r.get("name", ""), r.get("email", ""), r.get("people", ""),
                                           status.get(r.get("status", ""), r.get("status", "")), r.get("member", ""),
                                           r.get("note", ""), (r.get("at") or "")[:16].replace("T", " "))])
    return Response("﻿" + buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=anmeldungen-{ev['id']}.csv"})


@router.post("/{event_id}/signup", response_model=EventSaved)
def member_signup(event_id: str, body: MemberSignupIn, ctx: Ctx = Depends(user_dep)):
    """A member signs up (or changes the number of people) while logged in."""
    gs = _groups(ctx)
    _event_or_404(ctx, event_id, gs)
    me = ctx.member
    if not me:
        raise E.EventError(_("Dafür braucht dein Login einen Mitgliederdatensatz."))
    data = {"name": full_name(me), "email": me.get("email") or "", "people": body.people,
            "note": body.note, "lang": pdf.letter_language(ctx.settings, me)}
    moved: list[dict] | None = None
    with ctx.write(f"Anmeldung zu Anlass ({event_id})"):
        ev = _event_or_404(ctx, event_id, gs)
        if E.of_member(E.signups(ctx.repo, ev["id"]), me["id"]):
            row, moved = E.change(ctx.repo, ev, me["id"], data)
        else:
            row = E.sign_up(ctx.repo, ev, data, me["id"])
    if moved is not None:          # fewer people: those who move up get their mail, the member too
        for r in moved:
            _mail(ctx, ev, r, "promoted")
        up = any(r["id"] == row["id"] for r in moved)
        return {"event": event_out(ctx, gs, ev), "message": _status_message("confirmed") if up else _("Gespeichert.")}
    _mail(ctx, ev, row, row["status"])
    return {"event": event_out(ctx, gs, ev), "message": _status_message(row["status"])}


@router.delete("/{event_id}/signup", response_model=EventSaved)
def member_signoff(event_id: str, ctx: Ctx = Depends(user_dep)):
    gs, ev = _groups(ctx), E.get(ctx.repo, event_id)
    mine = E.of_member(E.signups(ctx.repo, ev["id"]), _mid(ctx)) if ev else None
    if not ev or not mine and not visible(ctx, gs, ev):
        raise HTTPException(404)       # one's own sign-up can always be cancelled, e.g. after leaving the group
    if not mine:
        raise E.EventError(_("Anmeldung nicht gefunden."))
    with ctx.write(f"Abmeldung von Anlass ({event_id})"):
        ev = E.get(ctx.repo, event_id)
        if not ev:
            raise HTTPException(404)
        __, moved = E.remove(ctx.repo, ev, mine["id"])
    for r in moved:
        _mail(ctx, ev, r, "promoted")
    return {"event": event_out(ctx, gs, ev), "message": _("Du bist abgemeldet.")}


@router.delete("/{event_id}/signups/{signup_id}", response_model=EventSaved)
def signup_remove(event_id: str, signup_id: str, ctx: Ctx = Depends(user_dep)):
    with ctx.write(f"Anmeldung entfernt ({event_id})"):
        gs, ev = _manage(ctx, event_id)
        __, moved = E.remove(ctx.repo, ev, signup_id)
    mailed = sum(_mail(ctx, ev, r, "promoted") for r in moved)
    return {"event": event_out(ctx, gs, ev), "message": _saved(_("Anmeldung entfernt."), mailed)}


# ---------------------------------------------------------------- public sign-up (no login)
def _public_or_404(ctx: Ctx, event_id: str) -> dict:
    ev = E.get(ctx.repo, event_id)
    if not ev or not ev.get("public"):
        raise HTTPException(404)
    return ev


@public_router.get("", response_model=PublicList)
def public_list(ctx: Ctx = Depends(ctx_dep)):
    upcoming, __ = E.split(E.records(ctx.repo))
    return {"name": ctx.settings.get("name", ""),
            "events": [public_out(ctx, ev) for ev in upcoming if ev.get("public") and ev.get("status") == "planned"]}


@public_router.get("/{event_id}", response_model=PublicForm)
def public_form(event_id: str, ctx: Ctx = Depends(ctx_dep)):
    ev = _public_or_404(ctx, event_id)
    return {"name": ctx.settings.get("name", ""), "event": public_out(ctx, ev),
            "privacy_url": ctx.settings.get("privacy_url", ""), "max_people": E.MAX_PEOPLE,
            "retention_days": E.retention_days(ctx.settings), "token": _signer(ctx).sign(event_id.encode()).decode()}


@public_router.post("/{event_id}", status_code=201, response_model=SignedUp)
def public_signup(event_id: str, body: PublicSignupIn, ctx: Ctx = Depends(ctx_dep)):
    ev = _public_or_404(ctx, event_id)
    limiter, errors = ctx.request.app.state.event_limiter, ctx.request.app.state.event_error_limiter
    ip = ctx.request.client.host if ctx.request.client else "-"
    if limiter.blocked(ip) or errors.blocked(ip):
        raise HTTPException(429, _("Zu viele Anmeldungen. Bitte später nochmals versuchen."))
    try:
        signed, age = _signer(ctx).unsign(body.token, max_age=MAX_AGE, return_timestamp=True)
    except (BadSignature, SignatureExpired):
        raise HTTPException(422, _("Das Formular ist abgelaufen. Bitte Seite neu laden.")) from None
    if signed.decode() != event_id:
        raise HTTPException(422, _("Das Formular ist abgelaufen. Bitte Seite neu laden."))
    too_fast = (dt.datetime.now(dt.timezone.utc) - age).total_seconds() < MIN_SECONDS
    if body.website or too_fast:       # looks like a bot: pretend success, store nothing
        return {"message": _status_message("confirmed"), "status": ""}
    try:
        if not body.consent_privacy:
            raise E.EventError(_("Bitte die Datenschutzerklärung bestätigen."))
        with ctx.write(f"Anmeldung zu Anlass ({event_id}) [online]"):
            row = E.sign_up(ctx.repo, _public_or_404(ctx, event_id),
                            {"name": body.name, "email": body.email, "people": body.people, "note": body.note,
                             "lang": i18n.get_lang()})
    except E.EventError:
        errors.fail(ip)   # a typo, or the event is full: doesn't use up one of the sign-ups per hour
        raise
    limiter.fail(ip)
    _mail(ctx, ev, row, row["status"])
    return {"message": _status_message(row["status"]), "status": row["status"]}


@public_router.post("/{event_id}/cancel", response_model=MessageOut)
def public_cancel(event_id: str, body: CancelIn, ctx: Ctx = Depends(ctx_dep)):
    """Sign off with the link from the confirmation mail (the token names the sign-up)."""
    errors = ctx.request.app.state.event_error_limiter
    ip = ctx.request.client.host if ctx.request.client else "-"
    if errors.blocked(ip):
        raise HTTPException(429, _("Zu viele Anmeldungen. Bitte später nochmals versuchen."))
    ev = _public_or_404(ctx, event_id)
    try:
        ev_id, signup_id = _cancel_serializer(ctx).loads(body.token)
    except (BadSignature, ValueError, TypeError):
        errors.fail(ip)
        raise HTTPException(404) from None
    if ev_id != event_id or not E.find(E.signups(ctx.repo, event_id), signup_id):
        raise E.EventError(_("Diese Anmeldung gibt es nicht mehr."))
    with ctx.write(f"Abmeldung von Anlass ({event_id}) [online]"):
        __, moved = E.remove(ctx.repo, _public_or_404(ctx, event_id), signup_id)
    for r in moved:
        _mail(ctx, ev, r, "promoted")
    return {"message": _("Du bist abgemeldet. Danke für die Nachricht.")}
