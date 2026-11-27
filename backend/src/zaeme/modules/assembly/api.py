"""General assembly: plan, invite, sign up, attendance, decisions, minutes.

Every logged-in member sees the assemblies they were invited to (not those still in planning),
the agenda, the decisions and, once approved, the minutes; members with a vote sign up or excuse
themselves. Planning, inviting, attendance, decisions and minutes need ``assembly.manage`` (board).
Who was present is shown to the board only; members see the numbers.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from ...api.deps import Ctx, module, reader, require, user_dep
from ...api.schemas import Date, Out, Partial, file
from ...core import i18n, pdf
from ...core.i18n import _
from ...core.members import CURRENT, full_name
from ..groups import ical
from ..mail import core as mail
from . import attendance as attendance_list
from . import core as A

router = APIRouter(prefix="/api/assemblies", tags=["assembly"], dependencies=[Depends(module("assembly"))])

ICS = "text/calendar; charset=utf-8"


# ---------------------------------------------------------------- request bodies
class AssemblyIn(BaseModel):
    title: str | None = None
    kind: str | None = None
    start: str | None = None
    end: str | None = None
    location: str | None = None
    note: str | None = None
    template: bool = True          # new ordinary assembly: start with the usual agenda


class AgendaItemIn(BaseModel):
    id: str = ""
    title: str = ""
    text: str = ""
    kind: str = "info"
    majority: str = ""


class AgendaIn(BaseModel):
    items: list[AgendaItemIn] = []


class EmailIn(BaseModel):
    email: bool = False


class ReplyIn(BaseModel):
    answer: str = ""
    note: str = ""


class AttendanceIn(BaseModel):
    present: list[str] = []
    guests: int = 0


class DecisionIn(BaseModel):
    yes: int | None = None
    no: int | None = None
    abstain: int | None = None
    result: str = ""               # "" = what the votes give
    text: str = ""
    note: str = ""


class MinutesIn(BaseModel):
    text: str = ""


class ApproveIn(BaseModel):
    date: str = ""


# ---------------------------------------------------------------- response models
class DecisionOut(Out):
    yes: int | None
    no: int | None
    abstain: int | None
    result: str
    result_label: str
    majority: str
    majority_label: str
    text: str
    note: str
    line: str                      # the decision as one line, as in the minutes
    recorded: str
    recorded_by: str


class AgendaItem(Out):
    id: str
    title: str
    text: str
    kind: str
    kind_label: str
    majority: str                  # the rule that applies (the item's own or the default)
    majority_label: str
    own_majority: str              # "" = the default of the settings
    announced: bool                # in the last invitation: the assembly may decide on it
    decision: DecisionOut | None


class AssemblyOut(Out):
    id: str
    title: str
    kind: str
    kind_label: str
    status: str
    status_label: str
    start: str
    end: str | None
    when: str
    location: str
    note: str
    agenda: list[AgendaItem]
    sequence: int
    invited: str | None            # time of the last invitation
    changed_since_invitation: bool
    notice_days: int
    notice_deadline: Date
    held: bool                     # the day has come: attendance and decisions can be recorded
    has_minutes: bool
    minutes_approved: Date | None


class AssemblyRow(Out):
    id: str
    title: str
    kind_label: str
    status: str
    status_label: str
    start: str
    end: str | None
    location: str
    my_answer: str | None


class AssemblyList(Out):
    assemblies: list[AssemblyRow]
    can_manage: bool
    notice_days: int
    kinds: dict[str, str]


class AssemblySmall(Out):
    id: str
    title: str
    start: str
    end: str | None
    location: str
    my_answer: str | None


class MyReply(Out):
    answer: str
    note: str


class Counts(Out):
    voters: int
    yes: int                       # signed up
    no: int                        # excused
    present: int
    guests: int


class Attendee(Out):
    member_id: str
    name: str
    email: bool
    answer: str | None
    note: str
    present: bool


class InvitationOut(Out):
    date: str
    by: str
    emailed: int
    letters: int
    notice_days: int


class AssemblyDetail(Partial):
    """``attendees``, ``invitations``, ``minutes_draft`` and the form lists only for the board."""

    assembly: AssemblyOut
    my_reply: MyReply | None
    can_reply: bool
    can_manage: bool
    counts: Counts
    minutes: str | None            # the board always, members once approved
    attendees: list[Attendee] | None = None
    invitations: list[InvitationOut] | None = None
    minutes_draft: str | None = None
    mail: bool | None = None
    kinds: dict[str, str] | None = None
    item_kinds: dict[str, str] | None = None
    majorities: dict[str, str] | None = None
    default_majority: str | None = None


class AssemblySaved(Out):
    assembly: AssemblyOut
    message: str


class Invited(Out):
    emailed: int
    letters: int
    message: str


# ---------------------------------------------------------------- helpers
def _manage(ctx: Ctx) -> bool:
    return ctx.can("assembly.manage")


def _visible(ctx: Ctx, assembly_id: str) -> dict:
    """An assembly the user may see; one still being planned only for the board. Else 404."""
    try:
        a = A.get(ctx.repo, assembly_id)
    except A.AssemblyError:
        raise HTTPException(404) from None
    if (ctx.outsider or not A.visible_to_members(a)) and not _manage(ctx):
        raise HTTPException(404)
    return a


def _managed(ctx: Ctx, assembly_id: str) -> dict:
    ctx.require("assembly.manage")
    return _visible(ctx, assembly_id)


def _voter(ctx: Ctx) -> dict | None:
    m = ctx.member
    return m if m and m.get("status") in CURRENT else None


def _link(ctx: Ctx, a: dict) -> str:
    """The link in a letter or calendar file the board prints or downloads itself (e-mails: ``invite``)."""
    return ctx.shown_link(f"/assembly/{a['id']}")


def _decision(it: dict, d: dict) -> dict:
    return {"yes": d.get("yes"), "no": d.get("no"), "abstain": d.get("abstain"), "result": d.get("result", ""),
            "result_label": A.result_label(it.get("kind", "vote"), d.get("result", "")),
            "majority": d.get("majority", ""), "majority_label": _(A.MAJORITIES.get(d.get("majority", ""), "")),
            "text": d.get("text", ""), "note": d.get("note", ""), "line": A.decision_line(it, d),
            "recorded": d.get("recorded", ""), "recorded_by": d.get("recorded_by", "")}


def assembly_out(ctx: Ctx, a: dict) -> dict:
    cfg = ctx.settings
    announced, decisions = A.announced(a), a.get("decisions") or {}
    default = A.default_majority(cfg)
    agenda = []
    for it in a.get("agenda") or []:
        rule = (it.get("majority") or default) if it.get("kind") != "info" else ""
        d = decisions.get(it["id"])
        agenda.append({"id": it["id"], "title": it["title"], "text": it.get("text", ""), "kind": it["kind"],
                       "kind_label": _(A.ITEM_KINDS.get(it["kind"], it["kind"])), "majority": rule,
                       "majority_label": _(A.MAJORITIES[rule]) if rule else "", "own_majority": it.get("majority", ""),
                       "announced": it["id"] in announced, "decision": _decision(it, d) if d else None})
    invitations = a.get("invitations") or []
    days = A.notice_days(cfg)
    minutes = a.get("minutes") or {}
    return {"id": a["id"], "title": a["title"], "kind": a.get("kind", "ordinary"),
            "kind_label": _(A.KINDS.get(a.get("kind", "ordinary"), "")), "status": a["status"],
            "status_label": _(A.STATUSES.get(a["status"], a["status"])), "start": a["start"], "end": a.get("end"),
            "when": A.when(a), "location": a.get("location", ""), "note": a.get("note", ""), "agenda": agenda,
            "sequence": int(a.get("sequence") or 0), "invited": invitations[-1]["date"] if invitations else None,
            "changed_since_invitation": A.changed_since_invitation(a), "notice_days": days,
            "notice_deadline": A.notice_deadline(a, days).isoformat(), "held": A.held(a),
            "has_minutes": bool(minutes.get("path")), "minutes_approved": minutes.get("approved")}


def _counts(a: dict, voter_ids: set[str]) -> dict:
    replies = a.get("replies") or {}
    att = a.get("attendance") or {}
    return {"voters": len(voter_ids), "yes": sum(1 for r in replies.values() if r.get("answer") == "yes"),
            "no": sum(1 for r in replies.values() if r.get("answer") == "no"),
            "present": len(att.get("present") or []), "guests": int(att.get("guests") or 0)}


def _people(ctx: Ctx, a: dict, voters: list[dict]) -> list[dict]:
    """The voters and those recorded as present who resigned since (for the board's lists)."""
    present = set((a.get("attendance") or {}).get("present") or [])
    return voters + [m for m in (ctx.members.get(i) for i in sorted(present - {m["id"] for m in voters})) if m]


def _saved(ctx: Ctx, a: dict, message: str) -> dict:
    return {"assembly": assembly_out(ctx, a), "message": message}


def _pdf(data: bytes, filename: str) -> Response:
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={filename}"})


def _letter(ctx: Ctx, a: dict, member: dict | None) -> pdf.TextLetter:
    """The invitation as a letter, in the member's language (a sample without address: the association's)."""
    cfg = ctx.settings
    lang = pdf.letter_language(cfg, member)
    with i18n.using(lang):
        __, text = A.invitation_text(cfg, a, member, _link(ctx, a))
    invitations = a.get("invitations") or []
    day = invitations[-1]["date"][:10] if invitations else None
    return pdf.TextLetter(title=a["title"], text=text, member=member, date=day, language=lang)


def _mail_all(ctx: Ctx, a: dict, members: list[dict], kind: str, link: str = "") -> int:
    """E-mails to ``members``; an invitation carries ``link`` (``ctx.external()``, not the Host header)."""
    cfg = ctx.settings
    n = 0
    for m in members:
        with i18n.using(pdf.letter_language(cfg, m)):
            subject, body = (A.invitation_text(cfg, a, m, link) if kind == "invite" else A.cancel_text(cfg, a, m))
        # the calendar file in the member's language too (the worker renders it)
        attach = ({"type": "assembly-ics", "assembly": a["id"], "base_url": ctx.config.base_url, "link": link,
                   "lang": pdf.letter_language(cfg, m)} if kind == "invite" else None)
        if mail.queue(ctx.repo, m, subject, body, attach, {"assembly": a["id"], "mail": kind}):
            n += 1
    return n


# ---------------------------------------------------------------- list, create
@router.get("", response_model=AssemblyList)
def assemblies(ctx: Ctx = Depends(reader("members.read"))):
    manage, me = _manage(ctx), (ctx.member or {}).get("id")
    rows = []
    for a in A.records(ctx.repo):
        if (ctx.outsider or not A.visible_to_members(a)) and not manage:
            continue
        reply = (a.get("replies") or {}).get(me or "")
        rows.append({"id": a["id"], "title": a["title"], "kind_label": _(A.KINDS.get(a.get("kind", "ordinary"), "")),
                     "status": a["status"], "status_label": _(A.STATUSES.get(a["status"], a["status"])),
                     "start": a["start"], "end": a.get("end"), "location": a.get("location", ""),
                     "my_answer": reply["answer"] if reply else None})
    return {"assemblies": rows, "can_manage": manage, "notice_days": A.notice_days(ctx.settings),
            "kinds": {k: _(v) for k, v in A.KINDS.items()}}


@router.post("", status_code=201, response_model=AssemblySaved)
def assembly_create(body: AssemblyIn, ctx: Ctx = Depends(require("assembly.manage"))):
    with ctx.write("Versammlung geplant"):
        a = A.create(ctx.repo, ctx.settings, body.model_dump(exclude={"template"}), ctx.user["username"],
                     with_template=body.template)
    return _saved(ctx, a, _("Versammlung %(id)s angelegt.", id=a["id"]))


def upcoming_for(ctx: Ctx) -> dict | None:
    """The next assembly for the dashboard (None when the module is off or none is coming)."""
    if not ctx.has("assembly"):
        return None
    if ctx.outsider and not _manage(ctx):
        return None
    a = A.upcoming(ctx.repo)
    if not a:
        return None
    reply = (a.get("replies") or {}).get((ctx.member or {}).get("id", ""))
    return {"id": a["id"], "title": a["title"], "start": a["start"], "end": a.get("end"),
            "location": a.get("location", ""), "my_answer": reply["answer"] if reply else None}


# ---------------------------------------------------------------- one assembly
@router.get("/{assembly_id}", response_model=AssemblyDetail)
def assembly_detail(assembly_id: str, ctx: Ctx = Depends(reader("members.read"))):
    a = _visible(ctx, assembly_id)
    manage = _manage(ctx)
    voters = A.voters(ctx.members)
    voter_ids = {m["id"] for m in voters}
    me = _voter(ctx)
    reply = (a.get("replies") or {}).get(me["id"]) if me else None
    text = A.minutes_text(ctx.repo, a)
    data: dict = {"assembly": assembly_out(ctx, a), "my_reply": {"answer": reply["answer"], "note": reply.get("note", "")}
                  if reply else None, "can_reply": bool(me) and A.can_reply(a), "can_manage": manage,
                  "counts": _counts(a, voter_ids), "minutes": text if manage or A.minutes_approved(a) else None}
    if manage:
        replies, present = a.get("replies") or {}, set((a.get("attendance") or {}).get("present") or [])
        people = _people(ctx, a, voters)
        data["attendees"] = [{"member_id": m["id"], "name": full_name(m), "email": bool(m.get("email")),
                              "answer": (replies.get(m["id"]) or {}).get("answer"),
                              "note": (replies.get(m["id"]) or {}).get("note", ""), "present": m["id"] in present}
                             for m in people]
        data["invitations"] = [{"date": i["date"], "by": i.get("by", ""), "emailed": len(i.get("emailed") or []),
                                "letters": len(i.get("letters") or []), "notice_days": i.get("notice_days", 0)}
                               for i in a.get("invitations") or []]
        if text is None and A.held(a) and a["status"] == "invited":
            names = {m["id"]: full_name(m) for m in ctx.members.all()}
            with i18n.using(ctx.settings.get("language")):     # the minutes are in the association's language
                data["minutes_draft"] = A.draft_minutes(ctx.settings, a, names)
        data["mail"] = ctx.has("mail")
        data["kinds"] = {k: _(v) for k, v in A.KINDS.items()}
        data["item_kinds"] = {k: _(v) for k, v in A.ITEM_KINDS.items()}
        data["majorities"] = {k: _(v) for k, v in A.MAJORITIES.items()}
        data["default_majority"] = A.default_majority(ctx.settings)
    return data


@router.put("/{assembly_id}", response_model=AssemblySaved)
def assembly_update(assembly_id: str, body: AssemblyIn, ctx: Ctx = Depends(user_dep)):
    a = _managed(ctx, assembly_id)
    with ctx.write(f"Versammlung geändert ({a['id']})"):
        a = A.update(ctx.repo, A.get(ctx.repo, a["id"]), body.model_dump(exclude={"template"}))
    message = _("Gespeichert.")
    if A.changed_since_invitation(a) and not A.held(a):
        message += " " + _("Die Mitglieder wurden mit den alten Angaben eingeladen; bitte nochmals einladen.")
    return _saved(ctx, a, message)


@router.put("/{assembly_id}/agenda", response_model=AssemblySaved)
def agenda_update(assembly_id: str, body: AgendaIn, ctx: Ctx = Depends(user_dep)):
    a = _managed(ctx, assembly_id)
    with ctx.write(f"Traktanden geändert ({a['id']})"):
        a = A.set_agenda(ctx.repo, A.get(ctx.repo, a["id"]), [i.model_dump() for i in body.items])
    message = _("Traktanden gespeichert.")
    if A.changed_since_invitation(a) and not A.held(a):
        message += " " + _("Die Mitglieder wurden mit den alten Angaben eingeladen; bitte nochmals einladen.")
    return _saved(ctx, a, message)


@router.post("/{assembly_id}/invite", response_model=Invited)
def invite(assembly_id: str, body: EmailIn, ctx: Ctx = Depends(user_dep)):
    """Invite every member with a vote: by e-mail (module mail) where there is an address, the
    others get a letter (``letters.pdf``). Refused when the notice period can't be kept."""
    a = _managed(ctx, assembly_id)
    cfg = ctx.settings
    A.check_invite(a, A.notice_days(cfg))
    send = body.email and ctx.has("mail")
    mail_link = ctx.external(f"/assembly/{a['id']}") if send else None   # before the write (no ZAEME_BASE_URL: refused)
    with ctx.write(f"Einladung zur Versammlung {a['id']}"):
        # read under the lock: the text kept, the e-mails and the announced items show the same agenda
        a = A.get(ctx.repo, a["id"])
        voters = A.voters(ctx.members)
        emailed = [m for m in voters if send and m.get("email")]
        letters = [m for m in voters if not (send and m.get("email"))]
        with i18n.using(cfg.get("language")):             # the document as sent, in the association's language
            __, text = A.invitation_text(cfg, a, None, mail_link or _link(ctx, a))
        a = A.invite(ctx.repo, a, cfg, emailed=[m["id"] for m in emailed],
                     letters=[m["id"] for m in letters], text=text, user=ctx.user["username"])
    mailed = _mail_all(ctx, a, emailed, "invite", mail_link or "")
    return {"emailed": mailed, "letters": len(letters),
            "message": _("Einladung versandt: %(emails)s per E-Mail, %(letters)s Briefe zum Drucken.",
                         emails=mailed, letters=len(letters))}


@router.get("/{assembly_id}/letters.pdf", **file("application/pdf"))
def letters_pdf(assembly_id: str, all: bool = False, ctx: Ctx = Depends(user_dep)):
    """The invitation letters to print: for the members without e-mail (``all``: for every member)."""
    a = _managed(ctx, assembly_id)
    invitations = a.get("invitations") or []
    if not invitations:
        raise A.AssemblyError(_("Zuerst die Mitglieder einladen."))
    if all:
        members = A.voters(ctx.members)
    else:
        members = [m for m in (ctx.members.get(i) for i in invitations[-1].get("letters") or []) if m]
    if not members:
        raise A.AssemblyError(_("Alle Mitglieder wurden per E-Mail eingeladen; es gibt keine Briefe zu drucken."))
    members.sort(key=lambda m: (str(m.get("postcode", "")), str(m.get("last_name", "")).lower(),
                                str(m.get("first_name", "")).lower()))
    data = pdf.render_text(ctx.settings, [_letter(ctx, a, m) for m in members])
    return _pdf(data, f"{a['id']}-einladungen.pdf")


@router.get("/{assembly_id}/attendance.pdf", **file("application/pdf"))
def attendance_pdf(assembly_id: str, ctx: Ctx = Depends(user_dep)):
    """The attendance list to print: every member with a vote, the answer and a signature column."""
    a = _managed(ctx, assembly_id)
    data = attendance_list.render(ctx.settings, a, _people(ctx, a, A.voters(ctx.members)))
    return _pdf(data, f"{a['id']}-praesenzliste.pdf")


@router.get("/{assembly_id}/invitation.pdf", **file("application/pdf"))
def invitation_pdf(assembly_id: str, ctx: Ctx = Depends(reader("members.read"))):
    """A member's own invitation; for the board a sample without address."""
    a = _visible(ctx, assembly_id)
    member = None if _manage(ctx) else ctx.member
    return _pdf(pdf.render_text(ctx.settings, [_letter(ctx, a, member)]), f"{a['id']}-einladung.pdf")


@router.get("/{assembly_id}/calendar.ics", **file("text/calendar"))
def calendar(assembly_id: str, ctx: Ctx = Depends(reader("members.read"))):
    a = _visible(ctx, assembly_id)
    text = ical.calendar([ical.event(A.ical_meeting(a), "assembly", ctx.settings.get("name", ""),
                                     ctx.config.base_url, _link(ctx, a))])
    return Response(text.encode("utf-8"), media_type=ICS,
                    headers={"Content-Disposition": f"attachment; filename={a['id']}.ics"})


@router.post("/{assembly_id}/reply", response_model=AssemblySaved)
def reply(assembly_id: str, body: ReplyIn, ctx: Ctx = Depends(user_dep)):
    a = _visible(ctx, assembly_id)
    me = _voter(ctx)
    if not me:
        raise A.AssemblyError(_("An- und abmelden können sich nur stimmberechtigte Mitglieder."))
    with ctx.write(f"Anmeldung zur Versammlung {a['id']}"):
        a = A.reply(ctx.repo, A.get(ctx.repo, a["id"]), me["id"], body.answer, body.note)
    return _saved(ctx, a, _("Danke, deine Anmeldung ist gespeichert.") if body.answer == "yes"
                  else _("Danke, du bist entschuldigt."))


@router.put("/{assembly_id}/attendance", response_model=AssemblySaved)
def attendance(assembly_id: str, body: AttendanceIn, ctx: Ctx = Depends(user_dep)):
    a = _managed(ctx, assembly_id)
    known = {m["id"] for m in A.voters(ctx.members)} | set((a.get("attendance") or {}).get("present") or [])
    with ctx.write(f"Präsenz erfasst ({a['id']})"):
        a = A.set_attendance(ctx.repo, A.get(ctx.repo, a["id"]), body.present, body.guests, known)
    return _saved(ctx, a, _("Präsenz gespeichert: %(n)s Stimmberechtigte anwesend.",
                            n=len(a["attendance"]["present"])))


@router.post("/{assembly_id}/decisions/{item_id}", response_model=AssemblySaved)
def decide(assembly_id: str, item_id: str, body: DecisionIn, ctx: Ctx = Depends(user_dep)):
    a = _managed(ctx, assembly_id)
    with ctx.write(f"Beschluss erfasst ({a['id']}/{item_id[:10]})"):
        a = A.decide(ctx.repo, A.get(ctx.repo, a["id"]), item_id, body.model_dump(), ctx.settings,
                     ctx.user["username"])
    it = A.item(a, item_id)
    return _saved(ctx, a, _("Beschluss zu «%(title)s» gespeichert: %(result)s.", title=it["title"],
                            result=A.result_label(it["kind"], a["decisions"][item_id]["result"])))


@router.delete("/{assembly_id}/decisions/{item_id}", response_model=AssemblySaved)
def decision_clear(assembly_id: str, item_id: str, ctx: Ctx = Depends(user_dep)):
    a = _managed(ctx, assembly_id)
    with ctx.write(f"Beschluss entfernt ({a['id']}/{item_id[:10]})"):
        a = A.clear_decision(ctx.repo, A.get(ctx.repo, a["id"]), item_id)
    return _saved(ctx, a, _("Beschluss entfernt."))


@router.put("/{assembly_id}/minutes", response_model=AssemblySaved)
def minutes_save(assembly_id: str, body: MinutesIn, ctx: Ctx = Depends(user_dep)):
    a = _managed(ctx, assembly_id)
    with ctx.write(f"Protokoll gespeichert ({a['id']})"):
        a = A.save_minutes(ctx.repo, A.get(ctx.repo, a["id"]), body.text, ctx.user["username"])
    return _saved(ctx, a, _("Protokoll gespeichert."))


@router.post("/{assembly_id}/minutes/approve", response_model=AssemblySaved)
def minutes_approve(assembly_id: str, body: ApproveIn, ctx: Ctx = Depends(user_dep)):
    a = _managed(ctx, assembly_id)
    with ctx.write(f"Protokoll genehmigt ({a['id']})"):
        a = A.approve_minutes(ctx.repo, A.get(ctx.repo, a["id"]), ctx.user["username"], body.date)
    return _saved(ctx, a, _("Protokoll genehmigt; die Versammlung ist abgeschlossen. Alle Mitglieder sehen jetzt das Protokoll."))


@router.get("/{assembly_id}/minutes.pdf", **file("application/pdf"))
def minutes_pdf(assembly_id: str, ctx: Ctx = Depends(reader("members.read"))):
    a = _visible(ctx, assembly_id)
    text = A.minutes_text(ctx.repo, a)
    if not text or not (_manage(ctx) or A.minutes_approved(a)):
        raise HTTPException(404)
    minutes = a.get("minutes") or {}
    cfg = ctx.settings
    with i18n.using(cfg.get("language")):
        title = _("Protokoll: %(title)s", title=a["title"])
    head, __, rest = text.strip().partition("\n")
    if head.strip() == title:            # the draft starts with the same heading: not twice
        text = rest.strip("\n")
    letter = pdf.TextLetter(title=title, text=text, language=cfg.get("language"),
                            date=minutes.get("approved") or (minutes.get("saved") or "")[:10] or None)
    return _pdf(pdf.render_text(cfg, [letter]), f"{a['id']}-protokoll.pdf")


@router.get("/{assembly_id}/documents/{name}", **file("text/plain"))
def assembly_document(assembly_id: str, name: str, download: bool = False, ctx: Ctx = Depends(reader("members.read"))):
    """An invitation as sent or the minutes, as the text kept in ``documents/<year>/assembly/``
    (listed read-only in the documents module): members once invited, the minutes once approved."""
    a = _visible(ctx, assembly_id)
    doc = next((d for d in A.documents(a, _manage(ctx)) if d["name"] == name), None)
    p = ctx.repo.file(doc["path"]) if doc else None
    if not p or not p.is_file():
        raise HTTPException(404)
    return FileResponse(p, media_type="text/plain; charset=utf-8", filename=name,
                        content_disposition_type="attachment" if download else "inline")


@router.post("/{assembly_id}/cancel", response_model=AssemblySaved)
def assembly_cancel(assembly_id: str, body: EmailIn, ctx: Ctx = Depends(user_dep)):
    a = _managed(ctx, assembly_id)
    was_invited = a.get("status") == "invited"
    with ctx.write(f"Versammlung abgesagt ({a['id']})"):
        a = A.cancel(ctx.repo, A.get(ctx.repo, a["id"]), ctx.user["username"])
    mailed = 0
    if was_invited and body.email and ctx.has("mail"):
        mailed = _mail_all(ctx, a, [m for m in A.voters(ctx.members) if m.get("email")], "cancel")
    message = _("Versammlung abgesagt.")
    if mailed:
        message += " " + _("%(n)s E-Mails werden versandt.", n=mailed)
    return _saved(ctx, a, message)


