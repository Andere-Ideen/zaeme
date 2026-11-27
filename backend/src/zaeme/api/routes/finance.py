"""Bookkeeping: overview, journal, bookings with receipts, accounts, reports and the year-end close."""

from __future__ import annotations

import csv
import datetime as dt
import io
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from ...core import images
from ...core import projects as P
from ...core.chart import ROOTS
from ...core.errors import UserError
from ...core.i18n import _
from ...core.ledger import LedgerError
from ...core.util import csv_cell, fiscal_year_by_label, fmt_date, fmt_money, parse_date, safe_filename, to_money
from ...modules.budget.api import ReportBudget, report_column
from .projects import ProjectReport, report_section
from ...modules.invoices import archive
from .. import serialize as S
from ..schemas import Account, AccountAmount, AccountBalance, Date, IdMessage, Money, Out, Project, Txn, file
from ..deps import Ctx, require

router = APIRouter(prefix="/api/finance", tags=["finance"])

ALLOWED_UPLOADS = {"pdf", "png", "jpg", "jpeg", "heic", "heif", "webp", "txt", "xml", "csv"}   # HEIC: refused by images.shrink() with its own message
MAX_UPLOAD = 15 * 1024 * 1024
INLINE_DOCUMENTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}   # the rest is always downloaded


class Reverse(BaseModel):
    date: str = ""
    reason: str = ""


class NewAccount(BaseModel):
    root: str
    number: str
    label: str


class Close(BaseModel):
    confirm: str = ""


class FinanceOverview(Out):
    fy: str
    fys: list[str]
    rows: list[AccountBalance]
    recent: list[Txn]
    errors: list[str]


class JournalRow(Out):
    txn: Txn
    amount: Money
    balance: Money | None


class Journal(Out):
    fy: str
    fys: list[str]
    account: str | None
    account_label: str | None
    opening: Money | None
    rows: list[JournalRow]
    accounts: list[Account]
    project: str | None
    project_label: str | None
    projects: list[Project]   # for the filter: the defined ones


class TxnView(Out):
    txn: Txn
    closed: bool
    project_label: str | None
    projects: list[Project]   # active ones, to put the booking on another project
    movable: bool             # the project can be changed here (plain bookings)


class Accounts(Out):
    accounts: list[Account]
    money: list[str]
    roots: dict[str, str]
    projects: list[Project]   # active ones, offered when booking


class AccountCreated(Out):
    name: str
    message: str


class Statement(Out):
    start: Date | None
    end: Date | None
    income: list[AccountAmount]
    expenses: list[AccountAmount]
    sum_income: Money
    sum_expenses: Money
    result: Money


class BalanceSheet(Out):
    date: Date | None
    sections: dict[str, list[AccountAmount]]
    prior_results: Money
    current_result: Money
    sum_assets: Money
    sum_liabilities: Money
    sum_equity: Money
    balanced: bool


class Address(Out):
    street: str
    house_no: str
    postcode: str
    city: str


class Reports(Out):
    fy: str
    fys: list[str]
    prev_label: str
    upto: Date | None
    final: bool
    association: str
    address: Address
    income: Statement
    income_prev: Statement
    balance: BalanceSheet
    balance_prev: BalanceSheet
    budget: ReportBudget | None   # null while the budget module is off
    projects: ProjectReport | None   # null while there are no projects


class CloseCheck(Out):
    label: str
    ok: bool
    detail: str
    blocking: bool


class CloseInfo(Out):
    label: str
    start: Date | None
    end: Date | None
    closed_through: Date | None
    checks: list[CloseCheck]
    blocked: bool


class Closed(Out):
    label: str
    tag: str
    message: str


def fiscal_year(ctx: Ctx, fy: str | None):
    labels = ctx.ledger.fiscal_years()
    label = fy if fy in labels else labels[0]
    start, end, label = fiscal_year_by_label(label, int(ctx.settings.get("fiscal_year_start_month", 1)))
    return start, end, label, labels


@router.get("", response_model=FinanceOverview)
def overview(fy: str | None = None, ctx: Ctx = Depends(require("finance.read"))):
    L = ctx.ledger
    start, end, label, labels = fiscal_year(ctx, fy)
    bal = L.rolled_up(L.balances(end=end))
    period = L.rolled_up(L.balances(start=start, end=end))
    rows = [{"account": S.account(a),
             "balance": S.money(period.get(a.name, Decimal(0)) if a.root in ("Income", "Expenses")
                                else bal.get(a.name, Decimal(0)))}
            for a in L.accounts()]
    recent = list(reversed(L.transactions(start, end)))[:12]
    return {"fy": label, "fys": labels, "rows": rows, "recent": [_txn(ctx, t) for t in recent],
            "errors": L.errors()}


@router.get("/journal", response_model=Journal)
def journal(fy: str | None = None, account: str | None = None, project: str | None = None, format: str = "",
            ctx: Ctx = Depends(require("finance.read"))):
    L = ctx.ledger
    start, end, label, labels = fiscal_year(ctx, fy)
    account, project = account or None, project or None
    txns = L.transactions(start, end, account=account, project=project)
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow([_("Beleg"), _("Datum"), _("Text"), _("Konto"), _("Betrag"), _("Projekt")])
        for t in txns:
            for p in t.postings:
                w.writerow([t.id, t.date.isoformat(), csv_cell(t.narration), p.account, str(p.amount), csv_cell(t.project or "")])
        name = f"journal-{label.replace('/', '-')}.csv"
        return Response("﻿" + buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename={name}"})
    rows, opening = [], None
    if account:
        # With a project filter only part of the account's bookings are listed: an opening or a
        # running balance would mix the whole account with the project's bookings, so none is shown.
        opening = running = None if project else L.account_balance(account, end=start - dt.timedelta(days=1))
        for t in txns:
            amt = t.amount_on(account)
            running = running + amt if running is not None else None
            rows.append({"txn": _txn(ctx, t), "amount": S.money(amt),
                         "balance": S.money(running) if running is not None else None})
    else:
        rows = [{"txn": _txn(ctx, t), "amount": S.money(t.amount), "balance": None} for t in txns]
    return {"fy": label, "fys": labels, "account": account, "account_label": L.label(account) if account else None,
            "opening": S.money(opening) if opening is not None else None, "rows": rows,
            "accounts": [S.account(a) for a in L.accounts(include_children=True)],
            "project": project, "project_label": P.label(ctx.settings, project), "projects": P.defined(ctx.settings)}


def txn_or_404(ctx: Ctx, txn_id: str):
    t = ctx.ledger.txn(txn_id)
    if not t:
        raise HTTPException(404)
    return t


@router.get("/transactions/{txn_id}", response_model=TxnView)
def txn_view(txn_id: str, ctx: Ctx = Depends(require("finance.read"))):
    t = txn_or_404(ctx, txn_id)
    return {"txn": _txn(ctx, t), "closed": _is_closed(ctx, t.date), "project_label": P.label(ctx.settings, t.project),
            "projects": P.active(ctx.settings), "movable": P.movable(t)}


def _txn(ctx: Ctx, t) -> dict:
    out = S.txn(t, ctx.ledger.label)
    out["document"] = _document(ctx, t)
    return out


def _document(ctx: Ctx, t) -> str | None:
    """The voucher file: the attached receipt, or the archived invoice / reminder letter."""
    if t.document:
        return t.document
    number = t.meta.get("invoice")
    if t.kind == "invoice" and number and archive.original(ctx.repo, number):
        return archive.path(number)
    level = t.meta.get("reminder_level")
    if t.kind == "charge" and number and str(level or "").isdigit():
        rel = archive.reminder_path(number, level, t.date.isoformat())
        if ctx.repo.file(rel).is_file():
            return rel
    return None


def _is_closed(ctx: Ctx, day: dt.date) -> bool:
    closed = parse_date(ctx.settings.get("closed_through"))
    return bool(closed and day <= closed)


@router.post("/transactions/{txn_id}/reverse", status_code=201, response_model=IdMessage)
def txn_reverse(txn_id: str, body: Reverse, ctx: Ctx = Depends(require("finance.write"))):
    txn_or_404(ctx, txn_id)
    with ctx.write(f"Storno {txn_id}"):
        new = ctx.ledger.reverse(txn_id, body.date or None, body.reason, ctx.user["username"])
    return {"id": new, "message": _("Buchung %(id)s mit %(new)s storniert.", id=txn_id, new=new)}


@router.get("/transactions/{txn_id}/document", **file("application/octet-stream"))
def txn_document(txn_id: str, download: bool = False, ctx: Ctx = Depends(require("finance.read"))):
    t = txn_or_404(ctx, txn_id)
    document = _document(ctx, t)
    if not document:
        raise HTTPException(404)
    path = ctx.repo.file(document)
    if ctx.repo.file("documents") not in path.parents or not path.exists():
        raise HTTPException(404)
    inline = not download and path.suffix.lower() in INLINE_DOCUMENTS
    return FileResponse(path, filename=path.name, content_disposition_type="inline" if inline else "attachment")


@router.get("/accounts", response_model=Accounts)
def accounts(ctx: Ctx = Depends(require("finance.read"))):
    L = ctx.ledger
    return {"accounts": [S.account(a) for a in L.accounts(include_children=True)],
            "money": [a.name for a in L.money_accounts()],
            "roots": {k: _(v) for k, v in ROOTS.items()}, "projects": P.active(ctx.settings)}


@router.post("/accounts", status_code=201, response_model=AccountCreated)
def account_create(body: NewAccount, ctx: Ctx = Depends(require("finance.write"))):
    with ctx.write("Konto eröffnet"):
        name = ctx.ledger.add_account(body.root, body.number, body.label.strip())
    return {"name": name, "message": _("Konto %(name)s eröffnet.", name=name)}


@router.post("/bookings", status_code=201, response_model=IdMessage)
def book(kind: str = Form("income"), date: str = Form(""), amount: str = Form(""), text: str = Form(""),
         payee: str = Form(""), money: str = Form(""), category: str = Form(""), debit: str = Form(""),
         credit: str = Form(""), project: str = Form(""), document: UploadFile | None = File(None),
         ctx: Ctx = Depends(require("finance.write"))):
    """One booking. ``kind`` income/expense use ``money`` + ``category``; transfer uses ``debit`` + ``credit``;
    ``project`` (optional) is the key of an active project, stored as the tag ``#projekt-<key>``."""
    value = to_money(amount)
    if value <= 0:
        raise LedgerError(_("Betrag muss grösser als 0 sein"))
    if kind == "income":
        dr, cr = money, category
    elif kind == "expense":
        dr, cr = category, money
    elif kind == "transfer":
        dr, cr = debit, credit
    else:
        raise UserError(_("Unbekannte Buchungsart"))
    if not dr or not cr or dr == cr:
        raise LedgerError(_("Bitte zwei verschiedene Konten wählen"))
    day = parse_date(date)
    tags = P.tags(ctx.settings, project)
    meta = {"user": ctx.user["username"]}
    upload = None
    if document is not None and document.filename:
        ext = document.filename.rsplit(".", 1)[-1].lower()
        if ext not in ALLOWED_UPLOADS:
            raise LedgerError(_("Dateityp .%(ext)s nicht erlaubt", ext=ext))
        if document.size is not None and document.size > MAX_UPLOAD:
            raise LedgerError(_("Datei zu gross (max. 15 MB)"))
        if day:
            ctx.ledger.check_open_period(day)   # before the photo is decoded; checked again by book()
        data = document.file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise LedgerError(_("Datei zu gross (max. 15 MB)"))
        upload = images.shrink(data, ext)   # decoding takes a while: before the write lock
    with ctx.write(f"Buchung erfasst: {text[:60]}"):
        if upload is not None:
            data, new_ext = upload
            name = safe_filename(document.filename)
            if new_ext != ext:
                meta["document_name"] = document.filename   # the photo was made smaller
                name = name.rsplit(".", 1)[0] + "." + new_ext
            year = day.year if day else dt.date.today().year
            rel = f"documents/{year}/{ctx.ledger.next_id(year)}_{name}"
            dest = ctx.repo.file(rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            meta["document"] = rel
        txn_id = ctx.ledger.book(day, text, [(dr, value), (cr, -value)], payee=payee, meta=meta, tags=tags)
    return {"id": txn_id, "message": _("Gebucht als Beleg %(id)s.", id=txn_id)}


def _statement(inc: dict) -> dict:
    return {"start": S.date(inc["start"]), "end": S.date(inc["end"]),
            "income": [{"account": S.account(a), "amount": S.money(v)} for a, v in inc["income"]],
            "expenses": [{"account": S.account(a), "amount": S.money(v)} for a, v in inc["expenses"]],
            "sum_income": S.money(inc["sum_income"]), "sum_expenses": S.money(inc["sum_expenses"]),
            "result": S.money(inc["result"])}


def _balance(bs: dict) -> dict:
    return {"date": S.date(bs["date"]),
            "sections": {root: [{"account": S.account(a), "amount": S.money(v)} for a, v in lines]
                         for root, lines in bs["sections"].items()},
            "prior_results": S.money(bs["prior_results"]), "current_result": S.money(bs["current_result"]),
            "sum_assets": S.money(bs["sum_assets"]), "sum_liabilities": S.money(bs["sum_liabilities"]),
            "sum_equity": S.money(bs["sum_equity"]), "balanced": bs["balanced"]}


@router.get("/reports", response_model=Reports)
def reports(fy: str | None = None, ctx: Ctx = Depends(require("finance.read"))):
    """Annual accounts: income statement and balance sheet, each with the previous year."""
    L = ctx.ledger
    start, end, label, labels = fiscal_year(ctx, fy)
    today = dt.date.today()
    upto = today if start <= today < end else end
    prev = fiscal_year_by_label(str(start.year - 1), int(ctx.settings.get("fiscal_year_start_month", 1)))
    statement = L.income_statement(start, upto)
    return {"fy": label, "fys": labels, "prev_label": prev[2], "upto": S.date(upto), "final": upto == end,
            "association": ctx.settings.get("name", ""),
            "address": {k: ctx.settings.get(k, "") for k in ("street", "house_no", "postcode", "city")},
            "income": _statement(statement),
            "income_prev": _statement(L.income_statement(prev[0], prev[1])),
            "balance": _balance(L.balance_sheet(upto)), "balance_prev": _balance(L.balance_sheet(prev[1])),
            "budget": report_column(ctx, label, statement) if ctx.has("budget") else None,
            "projects": report_section(ctx, start, upto)}


def _close_state(ctx: Ctx):
    L = ctx.ledger
    closed = parse_date(ctx.settings.get("closed_through"))
    if closed:
        start, end, label = L.fiscal_year(closed + dt.timedelta(days=1))
    else:
        first = min((t.date for t in L.transactions()), default=dt.date.today())
        start, end, label = L.fiscal_year(first)
    errs = L.errors()
    open_inv = [i for i in L.invoices() if i.open_amount > 0 and i.date <= end]
    problems = ctx.repo.verify()
    checks = [
        {"label": _("Buchhaltung fehlerfrei (beancount)"), "ok": not errs, "detail": "; ".join(errs[:3]),
         "blocking": True},
        {"label": _("Geschäftsjahr ist vorbei"), "ok": end < dt.date.today(),
         "detail": _("Ende %(date)s", date=fmt_date(end)), "blocking": True},
        {"label": _("Bilanz ausgeglichen"), "ok": L.balance_sheet(end)["balanced"], "detail": "", "blocking": True},
        {"label": _("Keine offenen Rechnungen (Hinweis)"), "ok": not open_inv, "blocking": False,
         "detail": _("%(n)s offen – bleiben als Forderungen in der Bilanz", n=len(open_inv)) if open_inv else ""},
        {"label": _("Datenintegrität (git fsck)"), "ok": not problems, "detail": "; ".join(problems), "blocking": True},
    ]
    blocked = any(c["blocking"] and not c["ok"] for c in checks)
    return start, end, label, closed, checks, blocked


@router.get("/close", response_model=CloseInfo)
def close_info(ctx: Ctx = Depends(require("finance.write"))):
    start, end, label, closed, checks, blocked = _close_state(ctx)
    return {"label": label, "start": S.date(start), "end": S.date(end), "closed_through": S.date(closed),
            "checks": checks, "blocked": blocked}


@router.post("/close", response_model=Closed)
def close_year(body: Close, ctx: Ctx = Depends(require("finance.write"))):
    # checks, setting and tag under one lock: nothing can be booked in between, and the tag sits on
    # the closing commit before a push is queued
    with ctx.write("Geschäftsjahresabschluss") as repo:
        start, end, label, closed, checks, blocked = _close_state(ctx)
        if blocked:
            raise UserError(_("Abschluss nicht möglich – bitte Prüfpunkte beheben."))
        if body.confirm != label:
            raise UserError(_("Zur Bestätigung bitte «%(label)s» eingeben.", label=label))
        cfg = ctx.repo.settings
        cfg["closed_through"] = end.isoformat()
        ctx.repo.save_settings(cfg)
        tag = f"abschluss-{label.replace('/', '-')}"
        result = fmt_money(ctx.ledger.income_statement(start, end)["result"])
        repo.pending_message = f"Geschäftsjahr {label} abgeschlossen [{ctx.user['username']}]"
        repo.pending_tag = (tag, f"Jahresabschluss {label}: Ergebnis {result}")
    return {"label": label, "tag": tag,
            "message": _("Geschäftsjahr %(label)s abgeschlossen (git-Tag %(tag)s).", label=label, tag=tag)}
