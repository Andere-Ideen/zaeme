"""Member administration (board)."""

from __future__ import annotations

import csv
import datetime as dt
import io
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from ...core import modules
from ...core.auth import INVITE_DAYS
from ...core.errors import UserError
from ...core.i18n import _
from ...core.members import BOARD_FIELDS, CUSTOM, CUSTOM_PREFIX, SELF_FIELDS, custom_fields, full_name
from ...core.util import csv_cell, fmt_date
from ...modules.applications import core as applications
from ...modules.households import api as households_api
from ...modules.inventory import api as inventory_api
from ...modules.invoices import archive
from ...modules.mail import core as mail
from .. import serialize as S
from ..deps import Ctx, module, require
from ..schemas import Commit, Invoice, Member, MemberIn, MessageOut, Out, User, file

router = APIRouter(prefix="/api/members", tags=["members"])


class LoginRequest(BaseModel):
    username: str = ""
    roles: list[str] = []
    send_mail: bool = False


class InvoiceRequest(BaseModel):
    amount: str
    date: str = ""
    text: str = ""
    due: str = ""
    account: str = ""


class MemberRow(Member):
    login: str | None = None


class MemberList(Out):
    rows: list[MemberRow]


class MemberSaved(Out):
    member: Member
    message: str


class MemberView(Out):
    member: Member
    login: User | None
    invoices: list[Invoice]
    household: households_api.HouseholdBrief | None   # null while the households module is off
    loans: list[inventory_api.MemberLoan]             # what the member borrowed (module "inventory")
    history: list[Commit]
    purgeable: bool


class MemberUpdated(Out):
    member: Member
    changed: list[str]
    message: str


class LoginLink(Out):
    invite_link: str
    mailed: bool
    message: str


class Accepted(Out):
    member: Member
    invoice: str | None
    message: str


class InvoiceCreated(Out):
    number: str
    message: str


@router.get("", response_model=MemberList)
def members_list(q: str = "", status: str = "current", category: str = "",
                 ctx: Ctx = Depends(require("members.read"))):
    rows = ctx.members.all()
    if status == "current":
        rows = [m for m in rows if m.get("status") in ("active", "resigning")]
    elif status and status != "all":
        rows = [m for m in rows if m.get("status") == status]
    if category:
        rows = [m for m in rows if m.get("category") == category]
    q = q.strip().lower()
    if q:
        keys = ("id", "first_name", "last_name", "email", "city", "phone")
        rows = [m for m in rows if q in " ".join([str(m.get(k, "")) for k in keys]
                                                 + [str(v) for v in (m.get(CUSTOM) or {}).values()]).lower()]
    logins = {u.get("member_id"): n for n, u in ctx.users.all().items()}
    cats = ctx.settings.get("categories")
    return {"rows": [dict(S.member(m, cats), login=logins.get(m["id"])) for m in rows]}


@router.get("/export.csv", **file("text/csv"))
def members_csv(ctx: Ctx = Depends(require("members.read"))):
    buf = io.StringIO()
    keys = ["id"] + [k for k, __, ___ in SELF_FIELDS] + [k for k, __, ___ in BOARD_FIELDS if k != "notes"]
    members = ctx.members.all()
    # custom fields as defined, then values of fields whose definition was removed (they stay stored)
    custom = [f["key"] for f in custom_fields(ctx.settings)]
    custom += sorted({k for m in members for k in (m.get(CUSTOM) or {})} - set(custom))
    w = csv.writer(buf, delimiter=";")
    w.writerow(keys + [CUSTOM_PREFIX + k for k in custom])
    for m in members:
        values = m.get(CUSTOM) or {}
        w.writerow([csv_cell(m.get(k, "")) for k in keys] + [csv_cell(values.get(k, "")) for k in custom])
    return Response("﻿" + buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=mitglieder.csv"})


@router.post("", status_code=201, response_model=MemberSaved)
def member_create(body: MemberIn, ctx: Ctx = Depends(require("members.write"))):
    with ctx.write("Mitglied erfasst"):
        m = ctx.members.create(body.given())
    return {"member": S.member(m, ctx.settings.get("categories")),
            "message": _("%(name)s wurde als %(id)s erfasst.", name=full_name(m), id=m["id"])}


def member_or_404(ctx: Ctx, member_id: str) -> dict:
    m = ctx.members.get(member_id)
    if not m:
        raise HTTPException(404)
    return m


@router.get("/{member_id}", response_model=MemberView)
def member_view(member_id: str, ctx: Ctx = Depends(require("members.read"))):
    m = member_or_404(ctx, member_id)
    login = ctx.users.for_member(member_id)
    invoices = ctx.ledger.invoices(member_id) if ctx.can("finance.read") and ctx.has("invoices") else []
    if ctx.can("finance.read") and ctx.has("households"):
        # household invoices to another member (the contact) that cover this one
        invoices = sorted(invoices + households_api.covering_invoices(ctx, member_id=member_id),
                          key=lambda i: (i.date, i.number), reverse=True)   # newest first, like invoices()
    names = {mid: full_name(ctx.members.get(mid)) for mid in {i.member_id for i in invoices}}
    return {
        "member": S.member(m, ctx.settings.get("categories")),
        "login": S.user(login["username"], login) if login else None,
        "invoices": [S.invoice(i, names) for i in invoices],
        "household": households_api.brief(ctx, member_id) if ctx.has("households") else None,
        "loans": inventory_api.loans_for(ctx, member_id) if ctx.has("inventory") else [],
        "history": ctx.repo.history(20, f"members/{member_id}.yaml"),
        # not while a module still needs the data (an item lent; the files count, module on or off)
        "purgeable": ctx.members.is_purgeable(m) and not delete_blockers(ctx, member_id),
    }


def _guarded(m, fn, *args):
    """An external module's deletion hook that raises refuses the deletion (rolled back): a member
    who is half deleted is worse than one who can't be deleted yet."""
    try:
        return fn(*args)
    except UserError:
        raise
    except Exception as exc:
        if not m.external:
            raise
        logging.getLogger("zaeme.modules").exception("Modul %s: Löschen des Mitglieds fehlgeschlagen", m.key)
        raise UserError(_("Das Modul %(module)s konnte die Daten des Mitglieds nicht löschen; es wurde nichts gelöscht.",
                          module=modules.label(m.key))) from exc


def delete_blockers(ctx: Ctx, member_id: str) -> list[str]:
    """Why the member's data can't be deleted yet, from the modules (translated; empty: it can).

    Hook ``delete_blockers`` (an item still lent …) and ``keep_until`` (a module must keep its
    records longer, Art. 958f OR), for every loaded module, on or off; a module that left data but
    is broken or no longer installed blocks too, since it can't forget the member."""
    out: list[str] = []
    for m, fn in modules.hooks("delete_blockers"):
        out += _guarded(m, fn, ctx, member_id) or []
    today = dt.date.today()
    for m, fn in modules.hooks("keep_until"):
        until = _guarded(m, fn, ctx, member_id)
        if until and until >= today:
            out.append(_("Das Modul %(module)s muss die Daten bis %(date)s aufbewahren.",
                         module=modules.label(m.key), date=fmt_date(until)))
    out += [_("Das Modul %(module)s fehlt oder lässt sich nicht laden; seine Daten zum Mitglied können nicht gelöscht werden.",
              module=k) for k in modules.unreadable(ctx.repo, ctx.settings)]
    return out


@router.put("/{member_id}", response_model=MemberUpdated)
def member_update(member_id: str, body: MemberIn, ctx: Ctx = Depends(require("members.write"))):
    member_or_404(ctx, member_id)
    with ctx.write(f"Mitglied {member_id} geändert"):
        m, changed = ctx.members.update(member_id, body.given(), board=True)
    return {"member": S.member(m, ctx.settings.get("categories")), "changed": changed,
            "message": _("Gespeichert (%(fields)s).", fields=", ".join(changed)) if changed else _("Keine Änderungen.")}


@router.post("/{member_id}/login", response_model=LoginLink)
def member_login(member_id: str, body: LoginRequest, ctx: Ctx = Depends(require("users.manage"))):
    member_or_404(ctx, member_id)
    login = ctx.users.for_member(member_id)
    m = ctx.members.get(member_id) or {}
    mailing = bool(body.send_mail and ctx.has("mail") and m.get("email"))
    base = ctx.external("") if mailing else ctx.shown_link("")   # a link mailed needs ZAEME_BASE_URL
    with ctx.write(f"Login für {member_id} {'zurückgesetzt' if login else 'erstellt'}"):
        if login:
            token = ctx.users.new_invite(login["username"])
        else:
            token = ctx.users.create(body.username, member_id, body.roles)
    if not login:   # a new login never inherits a second factor or API tokens left behind under the same name
        name = ctx.users.for_member(member_id)["username"]
        ctx.totp.remove(name, forget=True)
        ctx.tokens.forget_user(name)
    link = f"{base}/invite/{token}"
    if mailing:
        mail.queue_invitation(ctx.repo, m, link, INVITE_DAYS)
        return {"invite_link": link, "mailed": True,
                "message": _("Einladung per E-Mail an %(email)s unterwegs.", email=m["email"])}
    return {"invite_link": link, "mailed": False,
            "message": _("Einladungslink erstellt. Bitte dem Mitglied persönlich zustellen.")}


class AcceptIn(BaseModel):
    joined: str = ""
    invoice: bool = True
    due: str = ""


@router.post("/{member_id}/application/accept", response_model=Accepted)
def application_accept(member_id: str, body: AcceptIn, ctx: Ctx = Depends(require("members.write"))):
    member_or_404(ctx, member_id)
    if body.invoice and not ctx.has("invoices"):
        raise UserError(_("Das Modul Mitgliederbeiträge ist ausgeschaltet."))
    if body.invoice:
        ctx.require("finance.write")
    with ctx.write(f"Antrag {member_id} angenommen"):
        m, number = applications.accept(ctx.repo, ctx.ledger, member_id, ctx.user["username"], body.joined,
                                        body.invoice, body.due)
    if number:
        archive.queue(ctx.repo, [number])
    msg = _("%(name)s ist jetzt Mitglied.", name=full_name(m))
    if number:
        msg += " " + _("Rechnung %(number)s erstellt.", number=number)
    return {"member": S.member(m, ctx.settings.get("categories")), "invoice": number, "message": msg}


@router.post("/{member_id}/application/reject", response_model=MessageOut)
def application_reject(member_id: str, ctx: Ctx = Depends(require("members.write"))):
    member_or_404(ctx, member_id)
    with ctx.write(f"Antrag {member_id} abgelehnt"):
        applications.reject(ctx.repo, member_id, ctx.user["username"])
    return {"message": _("Antrag abgelehnt und Angaben entfernt.")}


@router.delete("/{member_id}", response_model=MessageOut)
def member_delete(member_id: str, ctx: Ctx = Depends(require("members.write"))):
    if not ctx.members.is_purgeable(ctx.members.get(member_id)):
        raise UserError(_("Personendaten dürfen erst nach Ablauf der Aufbewahrungsfrist gelöscht werden."))
    after = []
    with ctx.write(f"Mitglied {member_id} gelöscht (Aufbewahrungsfrist abgelaufen)"):
        blockers = delete_blockers(ctx, member_id)   # under the lock, before anything is written
        if blockers:
            raise UserError(" ".join(blockers))
        login = ctx.users.for_member(member_id)
        if login:
            ctx.users.delete(login["username"])
        ctx.members.delete(member_id)
        # each module forgets the member in the same commit (also while switched off: its data is
        # still there); one that raises refuses the whole deletion, which is rolled back. What it
        # keeps in .zaeme/ (outside git and its rollback) it returns as a callable for after the
        # commit: a rolled-back deletion must not end the SSO link or the calendar feed
        for m, forget in modules.hooks("forget_member"):
            done = _guarded(m, forget, ctx, member_id)
            if callable(done):
                after.append((m, done))
    if login:   # the second factor and the API tokens go too (local files, so only after the commit)
        ctx.totp.remove(login["username"], forget=True)
        ctx.tokens.forget_user(login["username"])
    for m, done in after:   # the deletion is committed: a failure here is logged, never undone
        try:
            done()
        except Exception:
            logging.getLogger("zaeme.modules").exception("Modul %s: lokale Daten des gelöschten Mitglieds %s",
                                                         m.key, member_id)
    return {"message": _("Mitgliederdaten gelöscht. Buchungen bleiben gemäss Art. 958f OR erhalten.")}


@router.post("/{member_id}/invoices", status_code=201, response_model=InvoiceCreated, dependencies=[Depends(module("invoices"))])
def member_invoice(member_id: str, body: InvoiceRequest, ctx: Ctx = Depends(require("finance.write"))):
    m = member_or_404(ctx, member_id)
    with ctx.write(f"Rechnung an {member_id}"):
        number = ctx.ledger.create_invoice(
            m, body.amount, body.date or dt.date.today(), body.text.strip() or _("Rechnung"),
            body.due or None, income_account=body.account or None, user=ctx.user["username"])
    archive.queue(ctx.repo, [number])
    return {"number": number, "message": _("Rechnung %(number)s erstellt.", number=number)}
