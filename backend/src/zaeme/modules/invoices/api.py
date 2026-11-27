"""Invoices: list, membership fee run, single invoice with Swiss QR bill, payments."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from ...api import serialize as S
from ...api.deps import Ctx, module, reader, require, user_dep
from ...api.schemas import Account, Date, IdMessage, Invoice, Member, Money, Out, file
from ...core import pdf, qr
from ...core.i18n import _
from ...core.members import full_name
from ...core.util import parse_date, safe_filename
from ..mail import core as mail
from ..reminders import core as reminders
from . import archive

router = APIRouter(prefix="/api/invoices", tags=["invoices"], dependencies=[Depends(module("invoices"))])


class FeeRun(BaseModel):
    period: str = ""
    date: str = ""
    due: str = ""
    text: str = ""
    categories: list[str] = []


class Payment(BaseModel):
    date: str = ""
    amount: str = ""
    money: str


class InvoiceList(Out):
    rows: list[Invoice]
    status: str
    year: int
    qr_ready: bool
    qr_problem: str | None


class FeeRunDone(Out):
    created: int
    skipped: int
    households: int   # of the created invoices, those to a household (module "households")
    message: str


class Sent(Out):
    queued: int
    without_email: list[str]
    message: str


class Creditor(Out):
    name: str
    street: str
    house_no: str
    postcode: str
    city: str
    country: str
    email: str
    iban: str


class ReminderSent(Out):
    level: int
    date: Date
    due: Date
    fee: Money
    original: bool


class MailSent(Out):
    sent: str
    subject: str


class InvoiceView(Out):
    invoice: Invoice
    member: Member | None
    creditor: Creditor
    money: list[Account]
    qr_problem: str | None
    reference: str
    original: bool
    reminders: list[ReminderSent]
    mails: list[MailSent]


@router.get("", response_model=InvoiceList)
def invoices(status: str = "open", ctx: Ctx = Depends(require("finance.read"))):
    rows = ctx.ledger.invoices()
    if status == "open":
        rows = [i for i in rows if i.open_amount > 0]
    names = {m["id"]: full_name(m) for m in ctx.members.all()}
    return {"rows": [S.invoice(i, names) for i in rows], "status": status, "year": dt.date.today().year,
            "qr_ready": qr.ready(ctx.settings), "qr_problem": qr.problem(ctx.settings)}


@router.post("/fee-run", status_code=201, response_model=FeeRunDone)
def fee_run(body: FeeRun, ctx: Ctx = Depends(require("finance.write"))):
    """Invoice the membership fee to every current member of the chosen categories (idempotent per
    period). With the households module: one invoice per household, to its contact."""
    from ..households import core as households   # lazy: households builds on invoices, not the other way round
    cfg, L = ctx.settings, ctx.ledger
    period = body.period.strip() or str(dt.date.today().year)
    day = parse_date(body.date) or dt.date.today()
    due = parse_date(body.due)
    text = body.text.strip() or _("Mitgliederbeitrag %(period)s", period=period)
    created, n_households = [], 0
    with ctx.write(f"Mitgliederbeiträge {period} verrechnet"), L.batch():
        # under the write lock: a second, concurrent fee run sees the invoices of the first one
        already: set[str] = set()
        for t in L.transactions(kind="invoice"):
            if t.meta.get("period") == period and not t.reversed_by:
                # a household invoice goes to its contact but covers only the members in ``covers``
                already.update(str(t.meta.get("covers") or "").split() or [t.meta.get("member")])
        plan, skipped = households.plan_fees(ctx.members.current(day), cfg["categories"], set(body.categories), already,
                                             households.records(ctx.repo) if ctx.has("households") else None)
        for inv in plan:
            meta = {"period": period}
            label = text
            if inv.household:
                n_households += 1
                meta |= {"household": inv.household["id"], "covers": " ".join(m["id"] for m in inv.covers)}
                label = f"{text} ({', '.join(full_name(m) for m in inv.covers)})"
            created.append(L.create_invoice(inv.payer, inv.amount, day, label, due, user=ctx.user["username"],
                                            extra_meta=meta))
    archive.queue(ctx.repo, created)
    n = len(created)
    msg = (_("%(n)s Rechnungen erstellt, %(skipped)s bereits verrechnet.", n=n, skipped=skipped) if skipped
           else _("%(n)s Rechnungen erstellt.", n=n))
    if n_households:
        msg += " " + _("%(n)s davon gehen an Haushalte.", n=n_households)
    return {"created": n, "skipped": skipped, "households": n_households, "message": msg}


def _pdf_response(data: bytes, filename: str) -> Response:
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{filename}"', "Cache-Control": "no-store"})


def _select(ctx: Ctx, numbers: str | list[str] = "", period: str = "", status: str = "open") -> list:
    """Invoices by number, else all open ones (optionally of one fee period); never cancelled ones."""
    L = ctx.ledger
    if isinstance(numbers, list):
        numbers = ",".join(numbers)
    if numbers.strip():
        wanted = [n.strip() for n in numbers.split(",") if n.strip()]
        invs = [i for n in wanted if (i := L.invoice(n))]
    else:
        invs = [i for i in L.invoices() if i.open_amount > 0 or status == "all"]
        if period.strip():
            in_period = {t.meta.get("invoice") for t in L.transactions(kind="invoice")
                         if t.meta.get("period") == period.strip()}
            invs = [i for i in invs if i.number in in_period]
    return [i for i in invs if not i.cancelled]


class InvoiceSendIn(BaseModel):
    numbers: list[str] = []
    period: str = ""


@router.get("/print.pdf", **file("application/pdf"))
def print_batch(numbers: str = "", period: str = "", status: str = "open", without_email: bool = False,
                ctx: Ctx = Depends(require("finance.read"))):
    """Several invoices in one PDF for printing and posting, sorted by postcode, with a cover page.

    ``numbers`` (comma separated) picks invoices; otherwise all open invoices, optionally of one fee period.
    ``without_email`` leaves out members who get their invoices by e-mail.
    """
    invs = _select(ctx, numbers, period, status)
    members = {m["id"]: m for m in ctx.members.all()}
    if without_email:
        invs = [i for i in invs if not (members.get(i.member_id) or {}).get("email")]
    data = pdf.render(ctx.settings, pdf.invoice_letters(ctx.settings, invs, members), cover=True)
    suffix = safe_filename(period.strip()) if period.strip() else dt.date.today().isoformat()
    return _pdf_response(data, f"rechnungen-{suffix}.pdf")


@router.post("/send", status_code=202, response_model=Sent)
def send_invoices(body: InvoiceSendIn, ctx: Ctx = Depends(require("finance.write"))):
    """E-mail open invoices (with the PDF) to members who have an address; the rest are to be printed."""
    if not ctx.has("mail"):
        raise HTTPException(422, _("E-Mail-Versand ist nicht eingerichtet (SMTP in der Server-Konfiguration)."))
    members = {m["id"]: m for m in ctx.members.all()}
    queued, without = 0, []
    for inv in _select(ctx, body.numbers, body.period):
        if inv.open_amount <= 0:
            continue
        m = members.get(inv.member_id) or {}
        if mail.queue_invoice(ctx.repo, inv, m):
            queued += 1
        else:
            without.append(inv.number)
    msg = _("%(n)s Rechnungen per E-Mail unterwegs.", n=queued)
    if without:
        msg += " " + _("%(n)s Mitglieder ohne E-Mail-Adresse: bitte per Post senden.", n=len(without))
    return {"queued": queued, "without_email": without, "message": msg}


def invoice_or_404(ctx: Ctx, number: str):
    inv = ctx.ledger.invoice(number)
    if not inv:
        raise HTTPException(404)
    if not (ctx.can("finance.read") or inv.member_id == ctx.user.get("member_id")):
        raise HTTPException(403)
    return inv


@router.get("/{number}", response_model=InvoiceView)
def invoice_view(number: str, ctx: Ctx = Depends(reader("finance.read"))):
    inv = invoice_or_404(ctx, number)
    m = ctx.members.get(inv.member_id)
    cfg = ctx.settings
    # the auditors check invoices but don't get the member list (no contact details, no board notes)
    scope = ("board" if ctx.can("members.read") else
             "self" if inv.member_id == ctx.user.get("member_id") else "address")
    creditor = {k: cfg.get(k, "") for k in ("name", "street", "house_no", "postcode", "city", "country", "email", "iban")}
    return {"invoice": S.invoice(inv, {inv.member_id: full_name(m)}),
            "member": S.member(m, cfg.get("categories"), scope) if m else None, "creditor": creditor,
            "money": [S.account(a) for a in ctx.ledger.money_accounts()] if ctx.can("finance.write") else [],
            "qr_problem": qr.problem(cfg), "reference": qr.payment_reference(cfg, inv),
            "original": bool(archive.original(ctx.repo, inv.number)),
            "reminders": [{"level": e["level"], "date": e["date"], "due": e["due"], "fee": S.money(e.get("fee", 0)),
                           "original": bool(archive.reminder_original(ctx.repo, e))}
                          for e in reminders.history(ctx.repo, inv.number)],
            "mails": [{"sent": e.get("sent", e["ts"]), "subject": e.get("subject", "")}
                      for e in mail.sent_log(ctx.repo, inv.number)] if ctx.can("finance.read") else []}


@router.get("/{number}/qr.svg", **file("image/svg+xml"))
def invoice_qr(number: str, ctx: Ctx = Depends(reader("finance.read"))):
    inv = invoice_or_404(ctx, number)
    try:
        svg = qr.bill_svg(ctx.settings, inv, ctx.members.get(inv.member_id))
    except Exception as exc:  # invalid IBAN/address etc.
        raise HTTPException(422, _("QR-Rechnung kann nicht erzeugt werden: %(error)s", error=exc)) from exc
    return Response(svg, media_type="image/svg+xml")


@router.get("/{number}/pdf", **file("application/pdf"))
def invoice_pdf(number: str, ctx: Ctx = Depends(reader("finance.read"))):
    inv = invoice_or_404(ctx, number)
    m = ctx.members.get(inv.member_id)
    data = pdf.render(ctx.settings, [pdf.Letter(invoice=inv, member=m)])
    return _pdf_response(data, f"{inv.number}.pdf")


@router.get("/{number}/original.pdf", **file("application/pdf"))
def invoice_original(number: str, ctx: Ctx = Depends(reader("finance.read"))):
    """The PDF as issued, archived by the worker (voucher for the auditors)."""
    inv = invoice_or_404(ctx, number)
    path = archive.original(ctx.repo, inv.number)
    if not path:
        raise HTTPException(404)
    return FileResponse(path, media_type="application/pdf", filename=path.name, content_disposition_type="inline",
                        headers={"Cache-Control": "no-store"})


@router.get("/{number}/reminders/{level}.pdf", **file("application/pdf"))
def reminder_original(number: str, level: int, ctx: Ctx = Depends(reader("finance.read"))):
    """An archived reminder letter for this invoice, as sent."""
    inv = invoice_or_404(ctx, number)
    sent = [e for e in reminders.history(ctx.repo, inv.number) if int(e["level"]) == level]
    path = archive.reminder_original(ctx.repo, sent[-1]) if sent else None
    if not path:
        raise HTTPException(404)
    return FileResponse(path, media_type="application/pdf", filename=path.name, content_disposition_type="inline",
                        headers={"Cache-Control": "no-store"})


@router.post("/{number}/payments", status_code=201, response_model=IdMessage)
def invoice_pay(number: str, body: Payment, ctx: Ctx = Depends(require("finance.write"))):
    invoice_or_404(ctx, number)
    with ctx.write(f"Zahlung {number}"):
        txn_id = ctx.ledger.record_payment(number, body.date or dt.date.today(), body.amount, body.money,
                                           ctx.user["username"])
    return {"id": txn_id, "message": _("Zahlung als Beleg %(id)s gebucht.", id=txn_id)}
