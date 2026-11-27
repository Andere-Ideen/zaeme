"""Bank statement import (camt.052/053/054): upload, preview with proposals, book confirmed lines.

Invoice payments are matched while ``invoices`` is on, payments of approved expense claims while
``expenses`` is on (booked by ``expenses.core.pay``, as from *Bookkeeping → Expenses*), and the
payouts of any other module that is on through its hooks ``bank_candidates`` (its open and paid
payouts as ``bank.Due``) and ``bank_pay`` (books one; ``employment``: payslips). Other lines are
booked to the account (and project) the treasurer picks.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from ...core import modules
from ...core import projects as P
from ...core.errors import UserError
from ...core.i18n import _
from ...core.ledger import LedgerError
from ...core.members import full_name
from ...core.util import safe_filename
from ...api import serialize as S
from ...api.deps import Ctx, module, require
from ...api.schemas import Account, Date, Invoice, Money, Ok, Out, Project, Txn
from ...api.routes.finance import MAX_UPLOAD
from . import core as bank

router = APIRouter(prefix="/api/bank", tags=["bank"], dependencies=[Depends(module("bank"))])

IMPORT_TOKEN = re.compile(r"[A-Za-z0-9_-]{20,64}")
IMPORT_MAX_AGE = 7 * 24 * 3600


class Line(BaseModel):
    index: int
    take: bool = False
    account: str = ""
    text: str = ""
    project: str = ""


class ImportConfirm(BaseModel):
    money: str
    remember: bool = False
    lines: list[Line] = []


class Recent(Out):
    imported: list[Txn]


class Uploaded(Out):
    token: str


class LineClaim(Out):
    id: str
    member_name: str
    amount: Money
    module: str          # whose payout: "expenses" (a claim), "employment" (a payslip) …


class PreviewLine(Out):
    index: int
    booked: Date | None
    amount: Money
    currency: str
    reference: str
    text: str
    counterparty: str
    action: str
    how: str
    by_reference: bool
    needs_review: bool
    checked: bool
    notes: list[str]
    account: str | None   # a booking line's suggested account (a TWINT payout: the TWINT clearing account)
    invoice: Invoice | None
    claim: LineClaim | None


class AccountChoice(Out):
    income: list[Account]
    expenses: list[Account]
    others: list[Account]


class Preview(Out):
    token: str
    meta: dict[str, str]
    kind: str
    iban: str
    currency: str
    period: list[Date | None]
    lines: list[PreviewLine]
    counts: dict[str, int]
    money: list[Account]
    money_selected: str | None
    remembered: bool
    accounts: AccountChoice
    projects: list[Project]   # active ones, offered for the other bookings


class Booked(Out):
    booked: int
    payments: int
    claims: int
    wages: int           # payouts of payslips (module "employment")
    account: str
    fy: str
    message: str


def imports_dir(ctx: Ctx) -> Path:
    d = ctx.repo.local / "imports"
    d.mkdir(exist_ok=True)
    return d


def bank_account_for(ctx: Ctx, iban: str) -> str | None:
    """Money account an IBAN is assigned to: settings first, then the association's IBAN -> 1020."""
    L, cfg = ctx.ledger, ctx.settings
    names = {a.name for a in L.money_accounts()}
    mapped = (cfg.get("bank_accounts") or {}).get(iban)
    if mapped in names:
        return mapped
    if iban and iban == str(cfg.get("iban") or "").replace(" ", "").upper():
        try:
            return L.by_number(1020)
        except LedgerError:
            return None
    return None


def load_import(ctx: Ctx, token: str):
    if not IMPORT_TOKEN.fullmatch(token):
        raise HTTPException(404)
    path = imports_dir(ctx) / f"{token}.xml"
    if not path.exists():
        raise HTTPException(404, _("Dieser Import ist abgelaufen oder wurde bereits gebucht."))
    raw = path.read_bytes()
    meta_path = path.with_suffix(".json")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    return raw, meta, bank.parse(raw)


def due_claims(ctx: Ctx, members: dict[str, dict]) -> list[bank.DueClaim]:
    """The approved expense claims (open or paid) while ``expenses`` is on."""
    if not ctx.has("expenses"):
        return []
    from ..expenses import core as E   # lazy: the bank import does not need the expenses module

    out = []
    for c in E.claims(ctx.repo, ctx.ledger):
        if c.status in (E.APPROVED, E.PAID):
            m = members.get(c.member_id) or {}
            out.append(bank.DueClaim(c.id, c.amount, bank.normalize_reference(str(m.get("iban") or "")),
                                     full_name(m) or c.member_id, c.payment_id))
    return out


def due_payouts(ctx: Ctx, members: dict[str, dict]) -> list[bank.DueClaim]:
    """The expense claims and the payouts of the other modules that are on (hook ``bank_candidates``)."""
    out = due_claims(ctx, members)
    for m, fn in modules.hooks("bank_candidates", ctx.modules):
        out += [d for d in fn(ctx) if d.module == m.key]
    return out


def proposals(ctx: Ctx, stmt: bank.Statement) -> list[bank.Proposal]:
    L = ctx.ledger
    members = {m["id"]: m for m in ctx.members.all()}
    return bank.match(stmt, L.invoices() if ctx.has("invoices") else [], L.bank_refs(), members,
                      currency=L.currency, period_open=L.check_open_period, claims=due_payouts(ctx, members))


@router.get("/imports", response_model=Recent)
def recent(ctx: Ctx = Depends(require("finance.write"))):
    L = ctx.ledger
    done = [t for t in reversed(L.transactions()) if t.meta.get("bank_ref")][:10]
    return {"imported": [S.txn(t, L.label) for t in done]}


@router.post("/imports", status_code=201, response_model=Uploaded)
def upload(file: UploadFile = File(...), ctx: Ctx = Depends(require("finance.write"))):
    if not file.filename:
        raise UserError(_("Bitte eine Datei wählen."))
    if not file.filename.lower().endswith(".xml"):
        raise UserError(_("Bitte die camt-Datei (.xml) aus dem E-Banking hochladen."))
    raw = file.file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise UserError(_("Datei zu gross (max. 15 MB)"))
    stmt = bank.parse(raw)
    if not stmt.lines:
        raise UserError(_("Die Datei enthält keine gebuchten Bewegungen."))
    d = imports_dir(ctx)
    token = secrets.token_urlsafe(24)
    (d / f"{token}.xml").write_bytes(raw)
    (d / f"{token}.json").write_text(json.dumps(
        {"filename": safe_filename(file.filename), "user": ctx.user["username"],
         "uploaded": dt.datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
    # unconfirmed uploads older than IMPORT_MAX_AGE are removed by the worker's housekeeping
    return {"token": token}


@router.get("/imports/{token}", response_model=Preview)
def preview(token: str, ctx: Ctx = Depends(require("finance.write"))):
    L = ctx.ledger
    raw, meta, stmt = load_import(ctx, token)
    props = proposals(ctx, stmt)
    names = {m["id"]: full_name(m) for m in ctx.members.all()}
    twint = None
    if ctx.has("twint"):
        from ..twint import core as twint_core
        twint = twint_core.clearing_account(L, create=False)
    lines = []
    for p in props:
        ln = p.line
        lines.append({
            "index": ln.index, "booked": S.date(ln.booked), "amount": S.money(ln.amount), "currency": ln.currency,
            "reference": ln.reference, "text": ln.text, "counterparty": ln.counterparty,
            "action": p.action, "how": _(p.how) if p.how else "", "by_reference": p.how == bank.BY_REFERENCE,
            "needs_review": p.needs_review, "checked": p.checked, "notes": p.notes,
            "account": twint if twint and p.action == bank.BOOKING and ln.amount > 0
            and "twint" in f"{ln.text} {ln.counterparty} {ln.reference}".lower() else None,
            "invoice": S.invoice(p.invoice, names) if p.invoice else None,
            "claim": {"id": p.claim.id, "member_name": p.claim.name, "amount": S.money(p.claim.amount),
                      "module": p.claim.module}
            if p.claim else None,
        })
    counts = {k: sum(1 for p in props if p.action == k)
              for k in (bank.PAYMENT, bank.CLAIM, bank.BOOKING, bank.DUPLICATE, bank.BLOCKED)}
    return {
        "token": token, "meta": meta, "kind": stmt.kind, "iban": stmt.iban, "currency": stmt.currency,
        "period": [S.date(stmt.period[0]), S.date(stmt.period[1])], "lines": lines, "counts": counts,
        "money": [S.account(a) for a in L.money_accounts()], "money_selected": bank_account_for(ctx, stmt.iban),
        "remembered": stmt.iban in (ctx.settings.get("bank_accounts") or {}),
        "accounts": {
            "income": [S.account(a) for a in L.accounts(["Income"])],
            "expenses": [S.account(a) for a in L.accounts(["Expenses"])],
            "others": [S.account(a) for a in L.accounts(["Assets", "Liabilities", "Equity"])],
        },
        "projects": P.active(ctx.settings),
    }


@router.post("/imports/{token}", response_model=Booked)
def confirm(token: str, body: ImportConfirm, ctx: Ctx = Depends(require("finance.write"))):
    # The proposals are made under the write lock: a second confirmation of the same file (double
    # click, two tabs) then sees the lines of the first one as duplicates and books nothing (422
    # "Keine Zeile ausgewählt.", or 404 once the upload is gone). The upload is removed only once
    # the commit went through: a failed commit rolls the bookings back and keeps the file for
    # another try.
    with ctx.write(f"Bankimport ({token[:8]})") as repo:
        result = _confirm(token, body, ctx, repo)
    discard(token, ctx)
    return result


def _confirm(token: str, body: ImportConfirm, ctx: Ctx, repo) -> dict:
    L = ctx.ledger
    raw, meta, stmt = load_import(ctx, token)
    props = proposals(ctx, stmt)
    money_names = {a.name for a in L.money_accounts()}
    bookable = {a.name for a in L.accounts(include_children=True)}
    money = body.money
    if money not in money_names:
        raise UserError(_("Bitte das Bankkonto in der Buchhaltung wählen."))
    choice = {ln.index: ln for ln in body.lines}
    todo, missing = [], []
    for p in props:
        c = choice.get(p.line.index)
        if p.action not in (bank.PAYMENT, bank.CLAIM, bank.BOOKING) or not c or not c.take:
            continue
        if p.action == bank.BOOKING:
            if c.account not in bookable or c.account == money:
                missing.append(str(p.line.index + 1))
                continue
            text = c.text.strip() or p.line.text or p.line.counterparty or _("Bankbuchung")
            todo.append((p, c.account, text, P.tags(ctx.settings, c.project)))
        else:
            todo.append((p, None, None, []))
    if missing:
        raise UserError(_("Für Zeile %(lines)s fehlt das Gegenkonto.", lines=", ".join(missing)))
    if not todo:
        raise UserError(_("Keine Zeile ausgewählt."))
    claims = {}
    if any(p.action == bank.CLAIM and p.claim.module == "expenses" for p, *__ in todo):
        from ..expenses import core as E   # only proposed while the module is on

        claims = {c.id: c for c in E.claims(ctx.repo, L)}
    last = max(p.line.booked for p, *__ in todo)
    rel = f"documents/{last.year}/bank/{last.isoformat()}_{stmt.iban[-4:] or 'bank'}_{token[:8]}.xml"
    user = ctx.user["username"]
    repo.pending_message = f"Bankimport {meta.get('filename', '')} ({len(todo)} Buchungen) [{user}]"
    with L.batch():
        dest = ctx.repo.file(rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        if body.remember and stmt.iban:
            cfg = ctx.repo.settings
            cfg["bank_accounts"] = {**(cfg.get("bank_accounts") or {}), stmt.iban: money}
            ctx.repo.save_settings(cfg)
        for p, acc, text, tags in todo:
            extra = {"bank_ref": p.line.uid, "document": rel}
            if p.action == bank.PAYMENT:
                L.record_payment(p.invoice.number, p.line.booked, p.line.amount, money, user,
                                 invoice=p.invoice, meta=extra)
            elif p.action == bank.CLAIM and p.claim.module == "expenses":
                E.pay(L, [claims[p.claim.id]], date=p.line.booked, money_account=money, user=user,
                      member_id=ctx.user.get("member_id"), meta=extra)
            elif p.action == bank.CLAIM:   # a payout of another module: its hook books it
                pay = modules.hook(modules.MODULES[p.claim.module], "bank_pay")
                pay(ctx, L, p.claim.id, date=p.line.booked, money_account=money, user=user, meta=extra)
            else:
                L.book(p.line.booked, text, [(money, p.line.amount), (acc, -p.line.amount)],
                       payee=p.line.counterparty, meta={**extra, "user": user}, tags=tags)
    payments = sum(1 for p, *__ in todo if p.action == bank.PAYMENT)
    paid_claims = sum(1 for p, *__ in todo if p.action == bank.CLAIM and p.claim.module == "expenses")
    wages = sum(1 for p, *__ in todo if p.action == bank.CLAIM and p.claim.module != "expenses")
    if wages:
        message = _("%(n)s Buchungen aus der Bankdatei erfasst, davon %(p)s Rechnungszahlungen, %(c)s "
                    "Spesenauszahlungen und %(w)s Lohnzahlungen.", n=len(todo), p=payments, c=paid_claims, w=wages)
    elif paid_claims:
        message = _("%(n)s Buchungen aus der Bankdatei erfasst, davon %(p)s Rechnungszahlungen und %(c)s "
                    "Spesenauszahlungen.", n=len(todo), p=payments, c=paid_claims)
    else:
        message = _("%(n)s Buchungen aus der Bankdatei erfasst, davon %(p)s Rechnungszahlungen.", n=len(todo), p=payments)
    return {"booked": len(todo), "payments": payments, "claims": paid_claims, "wages": wages, "account": money,
            "fy": L.fiscal_year(last)[2], "message": message}


@router.delete("/imports/{token}", response_model=Ok)
def discard(token: str, ctx: Ctx = Depends(require("finance.write"))):
    if not IMPORT_TOKEN.fullmatch(token):
        raise HTTPException(404)
    for suffix in (".xml", ".json"):
        (imports_dir(ctx) / f"{token}{suffix}").unlink(missing_ok=True)
    return {"ok": True}
