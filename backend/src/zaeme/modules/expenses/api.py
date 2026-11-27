"""Expense claims and work bills: members and external people (status ``external``) submit them,
the treasurer approves or rejects, pays with pain.001.

Every member sees only their own claims (``/mine``, a single claim and its receipt when it is
theirs) and can withdraw their own as long as it is not decided; the board and the auditors see all
of them (``finance.read``); approving, rejecting, paying and the payment file need ``finance.write``.
With the ``mail`` module on, the treasurers get a short e-mail on every new claim.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from ...api import serialize as S
from ...api.deps import Ctx, module, require, user_dep
from ...api.schemas import Account, Date, IdMessage, MessageOut, Money, Out, Project, file
from ...core import projects as P
from ...core import pain001
from ...core.errors import UserError
from ...core.i18n import _
from ...core.members import EXTERNAL, full_name
from ...core.util import fmt_money, parse_date, to_money
from ..mail import core as mail
from . import core as E

router = APIRouter(prefix="/api/expenses", tags=["expenses"], dependencies=[Depends(module("expenses"))])

INLINE = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
IMAGES = (".png", ".jpg", ".jpeg", ".webp")   # shown as a picture on the claim page


class Approve(BaseModel):
    account: str
    date: str = ""
    project: str = ""


class Reject(BaseModel):
    reason: str


class Pay(BaseModel):
    ids: list[str]
    money: str
    date: str = ""


class ClaimOut(Out):
    id: str
    member_id: str
    member_name: str
    date: Date
    amount: Money
    text: str
    kind: str               # "expense" or "work"
    kind_label: str
    hours: str | None       # work: the hours as submitted
    rate: Money | None      # work: the rate per hour, when the amount is hours × rate
    self_employed: bool     # work: the person says they are self-employed (else: a wage, see wage_hint)
    wage_hint: str | None   # for the treasurer: the AHV note on work of someone not self-employed
    work_year: Money | None  # for the treasurer: what the person billed for work in that calendar year
    external: bool          # the person is not a member (status "external")
    generated: bool         # the voucher is the work report Zäme made (no own bill attached)
    status: str
    status_label: str
    reason: str
    account: str | None
    account_label: str | None
    project: str | None           # the project of the approval booking
    project_label: str | None
    txn_id: str | None
    payment_id: str | None
    submitted: str
    decided: str | None
    decided_by: str | None
    withdrawn: str | None   # when the member withdrew it (status "zurückgezogen")
    self_approved: bool     # approved by a login of the claim's own member (internal control, for the auditors)
    self_paid: bool         # the payment booked by a login of the claim's own member (same)
    receipt_name: str
    receipt_image: bool     # the stored receipt is a picture the browser shows (a photo is stored as JPEG, PNG or WebP)
    has_iban: bool


class MyClaims(Out):
    claims: list[ClaimOut]
    member: bool         # the login has a member record (only then it can submit)
    iban: str            # the member's IBAN as stored ("" when missing)


class DebtorAccount(Out):
    iban: str
    account: str | None


class ClaimsView(Out):
    claims: list[ClaimOut]
    expense_accounts: list[Account]
    money_accounts: list[Account]
    debtor_accounts: list[DebtorAccount]
    payable_count: int
    payable_sum: Money
    payable_without_iban: list[str]
    statuses: dict[str, str]
    pain001_problem: str | None


class ClaimView(Out):
    claim: ClaimOut
    expense_accounts: list[Account]
    projects: list[Project]       # active ones, offered when approving
    closed_through: Date | None


class Paid(Out):
    ids: list[str]
    message: str


class DashboardClaim(Out):
    id: str
    member_name: str
    date: Date
    amount: Money
    text: str


class DashboardClaims(Out):
    """The dashboard card of the treasurer: claims to decide and approved ones to pay."""
    submitted: list[DashboardClaim]   # the oldest first, at most ``DASHBOARD_LIMIT``
    submitted_count: int
    submitted_sum: Money
    payable_count: int
    payable_sum: Money


DASHBOARD_LIMIT = 5


def dashboard(ctx: Ctx) -> dict | None:
    """The open claims for the dashboard: only for those who decide them (``finance.write``)."""
    if not ctx.has("expenses") or not ctx.can("finance.write"):
        return None
    submitted, payable = E.open_claims(ctx.repo, ctx.ledger)
    if not submitted and not payable:
        return None
    oldest = sorted(submitted, key=lambda c: (c.record.get("submitted", ""), c.id))[:DASHBOARD_LIMIT]
    members = ctx.members.some(c.member_id for c in oldest)
    return {"submitted": [{"id": c.id, "member_name": full_name(members.get(c.member_id)) or c.member_id,
                           "date": S.date(c.date), "amount": S.money(c.amount), "text": c.text} for c in oldest],
            "submitted_count": len(submitted), "submitted_sum": S.money(sum((c.amount for c in submitted), Decimal("0"))),
            "payable_count": len(payable), "payable_sum": S.money(sum((c.amount for c in payable), Decimal("0")))}


def treasurers(ctx: Ctx) -> list[dict] | None:
    """The member records of the active treasurer logins with an e-mail address, without the
    logged-in user (who knows about their own claim); ``None`` when no treasurer has an address."""
    found = []
    for name, u in ctx.users.all().items():
        if u.get("active") and "treasurer" in u.get("roles", []) and u.get("member_id"):
            m = ctx.members.get(u["member_id"])
            if m and m.get("email"):
                found.append((name, m))
    if not found:
        return None
    return [m for name, m in found if name != ctx.user["username"]]


def _iban_ok(m: dict | None) -> bool:
    try:
        E.normalize_iban((m or {}).get("iban", ""))
        return True
    except UserError:
        return False


def _out(ctx: Ctx, c: E.Claim, members: dict[str, dict], all_claims: list[E.Claim] | None = None) -> dict:
    rec, m = c.record, members.get(c.member_id)
    account = rec.get("account") if c.txn_id else None
    return {"id": c.id, "member_id": c.member_id, "member_name": full_name(m) or c.member_id,
            "date": S.date(c.date), "amount": S.money(c.amount), "text": c.text,
            "kind": c.kind, "kind_label": _(E.KINDS[c.kind]), "hours": rec.get("hours") if c.work else None,
            "rate": S.money(to_money(rec["rate"])) if c.work and rec.get("rate") else None,
            "self_employed": bool(c.work and rec.get("self_employed")),
            "wage_hint": E.wage_hint(c) if ctx.can("finance.read") else None,
            "work_year": S.money(E.work_total(all_claims, c.member_id, c.date.year))
                         if all_claims is not None and c.work else None,
            "external": bool(m and m.get("status") == EXTERNAL), "generated": bool(rec.get("generated")),
            "status": c.status,
            "status_label": _(c.status), "reason": rec.get("reason", ""), "account": account,
            "account_label": ctx.ledger.label(account) if account else None,
            "project": c.project, "project_label": P.label(ctx.settings, c.project),
            "txn_id": c.txn_id or None, "payment_id": c.payment_id or None,
            "submitted": rec.get("submitted", ""), "decided": rec.get("decided"), "decided_by": rec.get("decided_by"),
            "withdrawn": rec.get("withdrawn") if c.status == E.WITHDRAWN else None,
            "self_approved": bool(rec.get("self_approved")), "self_paid": c.self_paid,
            "receipt_name": rec.get("receipt_name") or c.receipt.rsplit("/", 1)[-1].split("_", 1)[-1],
            "receipt_image": c.receipt.lower().endswith(IMAGES), "has_iban": _iban_ok(m)}


def _members(ctx: Ctx) -> dict[str, dict]:
    return {m["id"]: m for m in ctx.members.all()}


def _visible(ctx: Ctx, claim_id: str) -> E.Claim:
    """A claim the logged-in user may see: their own, or any with ``finance.read``. Else 404."""
    try:
        c = E.get(ctx.repo, ctx.ledger, claim_id)
    except UserError:
        raise HTTPException(404) from None
    if c.member_id != ctx.user.get("member_id") and not ctx.can("finance.read"):
        raise HTTPException(404)
    return c


def _expense_accounts(ctx: Ctx) -> list[dict]:
    return [S.account(a) for a in ctx.ledger.accounts(["Expenses"], include_children=True)]


def debtor_accounts(ctx: Ctx) -> list[dict]:
    """The association's own IBANs that can pay (no QR-IBAN), with the money account they belong to."""
    return pain001.debtor_accounts(ctx.settings)


def _pain_problem(ctx: Ctx) -> str | None:
    return pain001.problem(ctx.settings)


@router.get("/mine", response_model=MyClaims)
def mine(ctx: Ctx = Depends(user_dep)):
    mid = ctx.user.get("member_id")
    members = {mid: ctx.member} if ctx.member else {}
    items = E.claims(ctx.repo, ctx.ledger, mid) if mid else []
    return {"claims": [_out(ctx, c, members) for c in items], "member": bool(ctx.member),
            "iban": E.format_iban(str(ctx.member.get("iban", ""))) if ctx.member and ctx.member.get("iban") else ""}


@router.post("", status_code=201, response_model=IdMessage)
def submit(date: str = Form(""), amount: str = Form(""), text: str = Form(""), member: str = Form(""),
           kind: str = Form(E.EXPENSE), hours: str = Form(""), rate: str = Form(""),
           self_employed: bool = Form(False), receipt: UploadFile | None = File(None),
           ctx: Ctx = Depends(user_dep)):
    """A new claim: expenses with their receipt, or work (``kind=work``: hours × ``rate`` or
    ``amount``, the own bill optional). The treasurer may enter one for another person (``member``)."""
    if member and member != ctx.user.get("member_id"):
        ctx.require("finance.write")
        who = ctx.members.get(member)
        if not who:
            raise HTTPException(404, _("Mitglied nicht gefunden"))
    else:
        who = ctx.member
        if not who:
            raise HTTPException(404, _("Zu diesem Login gibt es keinen Mitgliederdatensatz."))
    if kind not in E.KINDS:
        raise UserError(_("Unbekannte Art der Abrechnung"))
    has_file = receipt is not None and bool(receipt.filename)
    if not has_file and kind == E.EXPENSE:
        raise UserError(_("Die Quittung fehlt."))
    filename, data, prepared = "", b"", None
    if has_file:
        if receipt.size is not None and receipt.size > E.MAX_RECEIPT:
            raise UserError(_("Datei zu gross (max. 15 MB)"))
        filename, data = receipt.filename, receipt.file.read(E.MAX_RECEIPT + 1)
        prepared = E.prepare_receipt(filename, data)   # a photo is decoded before the write lock
    base = ctx.external("") if ctx.has("mail") else ""      # the treasurers' link, before the write
    what = "Arbeit" if kind == E.WORK else "Spesen"
    with ctx.write(f"{what} eingereicht ({who['id']})"):
        rec = E.submit(ctx.repo, who, date=date, amount=amount, text=text, filename=filename, data=data,
                       user=ctx.user["username"], prepared=prepared, kind=kind, hours=hours, rate=rate,
                       self_employed=self_employed)
    if ctx.has("mail"):   # after the commit: a notice about a claim that was rolled back would mislead
        mail.queue_claim_submitted(ctx.repo, treasurers(ctx), rec, who, f"{base}/finance/expenses/{rec['id']}")
    if kind == E.WORK:
        return {"id": rec["id"], "message": _("Abrechnung für Arbeit %(id)s eingereicht.", id=rec["id"])}
    return {"id": rec["id"], "message": _("Spesenabrechnung %(id)s eingereicht.", id=rec["id"])}


@router.get("", response_model=ClaimsView)
def overview(ctx: Ctx = Depends(require("finance.read"))):
    members = _members(ctx)
    items = E.claims(ctx.repo, ctx.ledger)
    payable = [c for c in items if c.payable]
    return {"claims": [_out(ctx, c, members) for c in items], "expense_accounts": _expense_accounts(ctx),
            "money_accounts": [S.account(a) for a in ctx.ledger.money_accounts()],
            "debtor_accounts": debtor_accounts(ctx), "payable_count": len(payable),
            "payable_sum": S.money(sum((c.amount for c in payable), Decimal("0"))),
            "payable_without_iban": [c.id for c in payable if not _iban_ok(members.get(c.member_id))],
            "statuses": {s: _(s) for s in E.STATUSES}, "pain001_problem": _pain_problem(ctx)}


@router.get("/pain001", **file("application/xml"))
def payment_file(iban: str = "", date: str = "", ctx: Ctx = Depends(require("finance.write"))):
    """pain.001 (SPS) for every approved, unpaid claim whose member has an IBAN. Books nothing:
    after the e-banking has paid, the treasurer books the payments (``POST /pay``)."""
    problem = _pain_problem(ctx)
    if problem:
        raise UserError(problem)
    debtor_iban = pain001.debtor_iban(iban)
    day = parse_date(date) or dt.date.today()
    if day < dt.date.today():
        raise UserError(_("Das Ausführungsdatum liegt in der Vergangenheit."))
    members = _members(ctx)
    transfers = []
    for c in sorted((c for c in E.claims(ctx.repo, ctx.ledger) if c.payable), key=lambda c: c.id):
        m = members.get(c.member_id)
        if not _iban_ok(m):
            continue
        try:   # every write path checks it; a hand-edited member file may still have "Schweiz"
            country = pain001.country_code(str(m.get("country") or ""))
        except ValueError:
            raise UserError(_("Spesen %(id)s: Das Land von %(member)s (%(member_id)s) ist kein zweistelliger Code "
                              "(z.B. CH). Bitte in den Mitgliederdaten korrigieren.",
                              id=c.id, member=full_name(m), member_id=c.member_id)) from None
        creditor = pain001.Party(full_name(m), E.normalize_iban(m["iban"]), m.get("street", ""), m.get("house_no", ""),
                                 m.get("postcode", ""), m.get("city", ""), country)
        transfers.append(pain001.Transfer(c.id, c.amount, creditor, E.booking_text(c)))
    if not transfers:
        raise UserError(_("Keine genehmigten Spesen mit IBAN zur Zahlung offen."))
    cfg = ctx.settings
    debtor = pain001.debtor(cfg, debtor_iban)
    xml = pain001.build(pain001.PaymentFile(debtor, day, cfg.get("currency", "CHF"), transfers))
    return Response(xml, media_type="application/xml",
                    headers={"Content-Disposition": f"attachment; filename=spesen-{day.isoformat()}.xml"})


@router.post("/pay", response_model=Paid)
def pay(body: Pay, ctx: Ctx = Depends(require("finance.write"))):
    """Book the payment of approved claims (after the e-banking or a cash payment)."""
    def load() -> list[E.Claim]:
        items = []
        for claim_id in dict.fromkeys(body.ids):
            try:
                items.append(E.get(ctx.repo, ctx.ledger, claim_id))
            except UserError:
                raise HTTPException(404, _("Spesenabrechnung %(id)s nicht gefunden", id=claim_id[:20])) from None
        return items

    items = load()
    with ctx.write(f"Spesen ausbezahlt: {', '.join(c.id for c in items)[:200]}"):
        items = load()   # again inside the lock: a second request must not pay the same claim twice
        ids = E.pay(ctx.ledger, items, date=body.date, money_account=body.money, user=ctx.user["username"],
                    member_id=ctx.user.get("member_id"))
    total = fmt_money(sum((c.amount for c in items), Decimal("0")), ctx.settings.get("currency", "CHF"))
    return {"ids": ids, "message": _("%(n)s Auszahlungen gebucht (%(total)s).", n=len(ids), total=total)}


@router.get("/{claim_id}", response_model=ClaimView)
def detail(claim_id: str, ctx: Ctx = Depends(user_dep)):
    c = _visible(ctx, claim_id)
    members = {c.member_id: ctx.members.get(c.member_id)} if c.member_id else {}
    others = E.claims(ctx.repo, ctx.ledger, c.member_id) if c.work and ctx.can("finance.read") else None
    return {"claim": _out(ctx, c, {k: v for k, v in members.items() if v}, others),
            "expense_accounts": _expense_accounts(ctx) if ctx.can("finance.write") else [],
            "projects": P.active(ctx.settings) if ctx.can("finance.write") else [],
            "closed_through": S.date(parse_date(ctx.settings.get("closed_through")))}


@router.get("/{claim_id}/receipt", **file("application/octet-stream"))
def receipt(claim_id: str, download: bool = False, ctx: Ctx = Depends(user_dep)):
    c = _visible(ctx, claim_id)
    path = ctx.repo.file(c.receipt) if c.receipt else None
    if not path or ctx.repo.file("documents") not in path.parents or not path.is_file():
        raise HTTPException(404)
    inline = not download and path.suffix.lower() in INLINE
    return FileResponse(path, filename=path.name, content_disposition_type="inline" if inline else "attachment")


@router.post("/{claim_id}/approve", status_code=201, response_model=IdMessage)
def approve(claim_id: str, body: Approve, ctx: Ctx = Depends(require("finance.write"))):
    c = _visible(ctx, claim_id)
    with ctx.write(f"Spesen {c.id} genehmigt"):
        c = E.get(ctx.repo, ctx.ledger, c.id)   # again inside the lock: approved only once
        own = bool(c.member_id) and c.member_id == ctx.user.get("member_id")
        txn_id = E.approve(ctx.repo, ctx.ledger, c, ctx.members.get(c.member_id), account=body.account,
                           date=body.date, user=ctx.user["username"], own=own, project=body.project)
    return {"id": txn_id, "message": _("Spesen %(id)s genehmigt und als Beleg %(txn)s gebucht.", id=c.id, txn=txn_id)}


@router.post("/{claim_id}/reject", response_model=MessageOut)
def reject(claim_id: str, body: Reject, ctx: Ctx = Depends(require("finance.write"))):
    c = _visible(ctx, claim_id)
    with ctx.write(f"Spesen {c.id} abgelehnt"):
        c = E.get(ctx.repo, ctx.ledger, c.id)
        E.reject(ctx.repo, c, reason=body.reason, user=ctx.user["username"])
    return {"message": _("Spesen %(id)s abgelehnt.", id=c.id)}


@router.post("/{claim_id}/withdraw", response_model=MessageOut)
def withdraw(claim_id: str, ctx: Ctx = Depends(user_dep)):
    """The member takes back their own claim while it is not decided. Nobody else can."""
    c = _visible(ctx, claim_id)
    if c.member_id != ctx.user.get("member_id"):
        raise HTTPException(403)
    with ctx.write(f"Spesen {c.id} zurückgezogen"):
        c = E.get(ctx.repo, ctx.ledger, c.id)   # again inside the lock: not after an approval
        E.withdraw(ctx.repo, c, user=ctx.user["username"])
    return {"message": _("Spesen %(id)s zurückgezogen.", id=c.id)}
