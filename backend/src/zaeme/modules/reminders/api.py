"""Reminders: which invoices are due for one, send a batch, print the letters again."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ...api import serialize as S
from ...api.deps import Ctx, module, require
from ...api.schemas import Date, Invoice, Money, Out, file
from ...core import pdf
from ...core.i18n import _
from ...core.members import full_name
from ...core.util import parse_date
from ..invoices import archive
from ..invoices.api import _pdf_response
from ..mail import core as mail
from . import core as reminders

router = APIRouter(prefix="/api/reminders", tags=["reminders"], dependencies=[Depends(module("reminders"))])


class ReminderSendIn(BaseModel):
    numbers: list[str]
    date: str = ""
    email: bool = False         # e-mail members who have an address; the PDF then holds only the others


class ReminderLevelOut(Out):
    after_days: int
    fee: Money
    title: str
    text: str


class ReminderDue(Out):
    invoice: Invoice
    level: int
    title: str
    fee: Money
    since: Date | None


class ReminderBatch(Out):
    batch: str
    date: Date
    user: str
    count: int


class RemindersOverview(Out):
    due: list[ReminderDue]
    batches: list[ReminderBatch]
    levels: list[ReminderLevelOut]
    pay_days: int
    no_reminders: list[str]


class RemindersCreated(Out):
    batch: str
    created: int
    mailed: int
    to_print: int
    pdf: str
    message: str


def _members(ctx: Ctx) -> dict[str, dict]:
    return {m["id"]: m for m in ctx.members.all()}


@router.get("", response_model=RemindersOverview)
def overview(ctx: Ctx = Depends(require("finance.read"))):
    members = _members(ctx)
    names = {k: full_name(m) for k, m in members.items()}
    conf = reminders.config(ctx.settings)
    levels = [{**lv, "title": reminders.level_title(lv, i)} for i, lv in enumerate(conf["levels"])]
    due = [{"invoice": S.invoice(c.invoice, names), "level": c.level + 1, "title": levels[c.level]["title"],
            "fee": S.money(c.fee), "since": S.date(c.since)}
           for c in reminders.due(ctx.repo, ctx.ledger, members)]
    batches: dict[str, dict] = {}
    for e in reversed(reminders.history(ctx.repo)):
        b = batches.setdefault(e.get("batch", ""), {"batch": e.get("batch", ""), "date": e["date"],
                                                    "user": e.get("user", ""), "count": 0})
        b["count"] += 1
    skipped = sorted(names[k] for k, m in members.items() if m.get("no_reminders"))
    return {"due": due, "batches": list(batches.values())[:20], "levels": levels, "pay_days": conf["pay_days"],
            "no_reminders": skipped}


@router.post("", status_code=201, response_model=RemindersCreated)
def send(body: ReminderSendIn, ctx: Ctx = Depends(require("finance.write"))):
    day = parse_date(body.date) or dt.date.today()
    if not body.numbers:
        raise HTTPException(422, _("Keine Rechnungen ausgewählt."))
    with ctx.write("Mahnungen erstellt"):
        batch, sent = reminders.send(ctx.repo, ctx.ledger, _members(ctx), body.numbers, ctx.user["username"], day)
        if not sent:
            raise HTTPException(422, _("Keine der gewählten Rechnungen ist fällig für eine Mahnung."))
    archive.queue(ctx.repo, reminder_events=sent)
    mailed = 0
    if body.email and ctx.has("mail"):
        members = _members(ctx)
        for e in sent:
            m = members.get(e["member"]) or {}
            if m.get("email") and mail.queue_reminder(ctx.repo, ctx.ledger, e, m):
                mailed += 1
    to_print = len(sent) - mailed
    msg = _("%(n)s Mahnungen erstellt.", n=len(sent))
    if mailed:
        msg += " " + _("%(n)s per E-Mail, %(p)s zum Drucken.", n=mailed, p=to_print)
    return {"batch": batch, "created": len(sent), "mailed": mailed, "to_print": to_print,
            "pdf": f"/api/reminders/{batch}.pdf" + ("?without_email=1" if mailed else ""), "message": msg}


@router.get("/{batch}.pdf", **file("application/pdf"))
def batch_pdf(batch: str, without_email: bool = False, ctx: Ctx = Depends(require("finance.read"))):
    sent = [e for e in reminders.history(ctx.repo) if e.get("batch") == batch]
    if not sent:
        raise HTTPException(404)
    members = _members(ctx)
    if without_email:
        sent = [e for e in sent if not (members.get(e["member"]) or {}).get("email")]
    letters = reminders.letters(ctx.repo, ctx.ledger, members, sent)
    day = sent[0]["date"] if sent else dt.date.today().isoformat()
    return _pdf_response(pdf.render(ctx.settings, letters, cover=len(letters) > 1), f"mahnungen-{day}.pdf")
