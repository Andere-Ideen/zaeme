"""Donations: book a donation, list per donor and year, external donors, donation receipts as PDF.

Who sees what (as for members): the donations with names and amounts need ``finance.read`` (board,
treasurer, auditors); the external donors' addresses need ``members.read`` like the member list;
booking and changing donors need ``finance.write``. A member gets their own receipts (``/api/me``
lists the years); a plain member sees nobody else's donations.

Supporter status (``core.supporter``): the levels in the settings (``supporter_levels``, changed
with ``finance.write``); who has which level now is read with ``finance.read``, also by a read-only
API token (``GET /api/donations/supporters``), so another system of the association can give its
supporters what goes with the status.

Receipts are issued with ``finance.write`` (``POST /api/donations/receipts``, see ``archive.py``);
printing gives the receipt as issued, or a draft for a donor without one.
"""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from ...api import serialize as S
from ...api.deps import Ctx, module, require, user_dep
from ...api.schemas import Account, Commit, Date, IdMessage, MessageOut, Money, Out, Person, Project, file
from ...core import projects as P
from ...core.errors import UserError
from ...core.i18n import _
from ...core.members import full_name
from ...core.util import parse_date, to_money
from . import archive as A
from . import core as D
from . import receipt

router = APIRouter(prefix="/api/donations", tags=["donations"], dependencies=[Depends(module("donations"))])


class DonationIn(BaseModel):
    donor: str
    date: str = ""
    amount: str = ""
    money: str
    account: str = ""
    text: str = ""
    project: str = ""


class DonorIn(BaseModel):
    organisation: str = ""
    first_name: str = ""
    last_name: str = ""
    street: str = ""
    house_no: str = ""
    postcode: str = ""
    city: str = ""
    country: str = "CH"
    email: str = ""
    language: str = ""
    note: str = ""


class DonationRow(Out):
    id: str              # voucher number of the booking
    date: Date
    donor: str
    name: str
    amount: Money
    text: str
    account: str
    account_label: str
    project: str | None
    project_label: str | None
    reversed_by: str | None


class DonorTotal(Out):
    donor: str
    name: str
    member: bool         # a member, else an external donor
    count: int
    total: Money
    receipt: str | None  # number of the receipt issued for the year (None: not issued yet)
    outdated: bool       # the books changed since: issue a new one


class ReceiptRow(Out):
    """An issued donation receipt."""
    number: str
    donor: str
    name: str
    year: int
    date: Date
    count: int
    total: Money
    replaces: str | None
    replaced_by: str | None
    outdated: bool       # standing, but the donations of the year no longer match it
    voided: bool         # withdrawn: its donations were all reversed (the PDF stays archived)
    archived: bool       # the worker has stored the PDF


class ReceiptsIn(BaseModel):
    year: int
    donors: list[str] = []   # empty: every donor of the year reaching ``minimum``
    minimum: str = "0"
    date: str = ""           # the date on the letters (default today)


class ReceiptsIssued(Out):
    issued: list[str]
    voided: list[str]        # receipts withdrawn because their donations were all reversed
    batch: str | None        # for printing just these (``receipts.pdf?batch=``)
    message: str


class DonationOverview(Out):
    year: int
    years: list[int]
    rows: list[DonorTotal]          # per donor, by name
    donations: list[DonationRow]    # all donations of the year, newest first
    receipts: list[ReceiptRow]      # receipts issued for the year, newest first
    total: Money
    exemption: bool                 # the settings have a tax exemption text for the receipts
    # for the booking form (finance.write only, else empty)
    choices: list[Person]           # members and external donors
    money_accounts: list[Account]
    income_accounts: list[Account]
    income_account: str | None
    projects: list[Project]


class Donor(Out):
    id: str
    name: str
    organisation: str
    first_name: str
    last_name: str
    street: str
    house_no: str
    postcode: str
    city: str
    country: str
    email: str
    language: str
    note: str


class DonorRow(Donor):
    last_donation: Date | None


class DonorList(Out):
    rows: list[DonorRow]


class DonationYear(Out):
    year: int
    count: int
    total: Money
    receipt: str | None      # the receipt issued for the year
    outdated: bool


class SupporterLevelOut(Out):
    key: str
    label: str
    amount: Money                   # the minimum within the window
    months: int                     # the window: the last so many months
    project: str | None             # only donations on this project count
    project_label: str | None


class SupporterStatus(Out):
    level: str                      # key of the level
    label: str
    total: Money                    # what counted for it
    until: Date                     # the status ends then, unless the donor gives again


class SupporterRow(Out):
    donor: str                      # M… (a member) or D… (an external donor)
    name: str
    organisation: str
    email: str                      # "" without members.read (like the donors' addresses)
    member: bool
    status: SupporterStatus


class SupportersView(Out):
    levels: list[SupporterLevelOut]
    rows: list[SupporterRow]
    projects: list[Project]


class SupporterLevelIn(BaseModel):
    key: str
    label: str
    amount: str
    months: int = 12
    project: str = ""


class SupporterLevelsIn(BaseModel):
    levels: list[SupporterLevelIn]


class DonorView(Out):
    donor: Donor
    supporter: SupporterStatus | None   # the supporter level reached now
    member: bool                    # a member: the address is edited on the member page
    years: list[DonationYear]       # newest first
    donations: list[DonationRow]    # all years, newest first (reversed ones too)
    receipts: list[ReceiptRow]      # issued receipts, newest first
    delete_after: Date | None       # external donor: the data may be deleted after this day
    deletable: bool
    history: list[Commit]


class DonorSaved(Out):
    donor: Donor
    message: str


def donor_out(d: dict, donor_id: str = "") -> dict:
    did = d.get("id") or donor_id
    out = {k: str(d.get(k) or "") for k in D.FIELDS}
    out["country"] = out["country"] or "CH"
    if D.is_member(did):
        out["note"] = ""   # a member's board notes are not shown as donor notes
    return {"id": did, "name": D.donor_name(d), **out}


def row(ctx: Ctx, x: D.Donation, names: dict[str, str]) -> dict:
    return {"id": x.id, "date": S.date(x.date), "donor": x.donor, "name": names.get(x.donor) or x.payee or x.donor,
            "amount": S.money(x.amount), "text": x.text, "account": x.account, "account_label": ctx.ledger.label(x.account),
            "project": x.project, "project_label": P.label(ctx.settings, x.project), "reversed_by": x.reversed_by}


def names(ctx: Ctx) -> dict[str, str]:
    out = {m["id"]: full_name(m) for m in ctx.members.all()}
    out.update({d["id"]: D.donor_name(d) for d in D.records(ctx.repo)})
    return out


def receipts(ctx: Ctx, year: int | None = None, donor: str | None = None) -> list[A.Issued]:
    """Issued receipts (oldest first) with ``replaced_by`` and ``outdated``."""
    return A.mark(ctx.ledger, A.log(ctx.repo, year, donor))


def receipt_row(ctx: Ctx, r: A.Issued, names: dict[str, str]) -> dict:
    return {"number": r.number, "donor": r.donor, "name": names.get(r.donor) or r.donor, "year": r.year,
            "date": S.date(r.date), "count": len(r.donations), "total": S.money(r.total), "replaces": r.replaces,
            "replaced_by": r.replaced_by, "outdated": r.outdated, "voided": r.voided, "archived": bool(A.original(ctx.repo, r.number))}


def standing(rs: list[A.Issued], year: int, donor: str) -> dict:
    r = A.current(rs, year, donor)
    return {"receipt": r.number if r else None, "outdated": bool(r and r.outdated)}


def year_totals(xs: list[D.Donation], rs: list[A.Issued], donor: str) -> list[dict]:
    by: dict[int, list[D.Donation]] = {}
    for x in xs:
        by.setdefault(x.date.year, []).append(x)
    return [{"year": y, "count": len(v), "total": S.money(sum((x.amount for x in v), to_money(0))), **standing(rs, y, donor)}
            for y, v in sorted(by.items(), reverse=True)]


def for_member(ctx: Ctx, member_id: str) -> list[dict]:
    """The member's donations per year (own page, with a link to the receipt)."""
    return year_totals(D.donations(ctx.ledger, donor=member_id), receipts(ctx, donor=member_id), member_id)


def status_out(s: D.Supporter) -> dict:
    return {"level": s.level["key"], "label": s.level["label"], "total": S.money(s.total), "until": S.date(s.until)}


def levels_out(ctx: Ctx) -> list[dict]:
    return [{"key": x["key"], "label": x["label"], "amount": S.money(x["amount"]), "months": x["months"],
             "project": x["project"] or None, "project_label": P.label(ctx.settings, x["project"] or None)}
            for x in D.levels(ctx.settings)]


def _year(year: int | None) -> int:
    y = year or dt.date.today().year
    if not 1900 <= y <= 2999:
        raise HTTPException(404)
    return y


@router.get("", response_model=DonationOverview)
def overview(year: int | None = None, ctx: Ctx = Depends(require("finance.read"))):
    L, y = ctx.ledger, _year(year)
    who = names(ctx)
    xs = D.donations(L, y)
    totals: dict[str, list[D.Donation]] = {}
    for x in xs:
        totals.setdefault(x.donor, []).append(x)
    rs = receipts(ctx, y)
    rows = [{"donor": d, "name": who.get(d) or v[-1].payee or d, "member": D.is_member(d), "count": len(v),
             "total": S.money(sum((x.amount for x in v), to_money(0))), **standing(rs, y, d)} for d, v in totals.items()]
    write = ctx.can("finance.write")
    choices = ([{"id": m["id"], "name": full_name(m)} for m in ctx.members.all() if m.get("status") != "applicant"]
               + [{"id": d["id"], "name": D.donor_name(d)} for d in D.records(ctx.repo)]) if write else []
    return {"year": y, "years": D.years(L), "rows": sorted(rows, key=lambda r: (r["name"].lower(), r["donor"])),
            "donations": [row(ctx, x, who) for x in reversed(xs)],
            "receipts": [receipt_row(ctx, r, who) for r in reversed(rs)],
            "total": S.money(sum((x.amount for x in xs), to_money(0))), "exemption": bool(D.exemption(ctx.settings)),
            "choices": sorted(choices, key=lambda p: (p["name"].lower(), p["id"])),
            "money_accounts": [S.account(a) for a in L.money_accounts()] if write else [],
            "income_accounts": [S.account(a) for a in L.accounts(["Income"], include_children=True)] if write else [],
            "income_account": D.income_account(L) if write else None,
            "projects": P.active(ctx.settings) if write else []}


@router.post("", status_code=201, response_model=IdMessage)
def donation_book(body: DonationIn, ctx: Ctx = Depends(require("finance.write"))):
    donor_id = body.donor.strip()
    record = D.resolve(ctx.repo, ctx.members, donor_id)
    if not record:
        raise D.DonationError(_("Bitte eine Spenderin oder einen Spender wählen."))
    name = D.donor_name(record)
    with ctx.write(f"Spende von {donor_id} gebucht"):
        txn_id = D.book(ctx.ledger, ctx.settings, donor_id, name, date=body.date or dt.date.today(), amount=body.amount,
                        money_account=body.money, account=body.account, text=body.text, project=body.project,
                        user=ctx.user["username"])
    return {"id": txn_id, "message": _("Spende von %(name)s als Beleg %(id)s gebucht.", name=name, id=txn_id)}


@router.get("/supporters", response_model=SupportersView)
def supporters(ctx: Ctx = Depends(require("finance.read"))):
    """Who has which supporter level now, the highest first (also for a read-only API token)."""
    rows = []
    for s in D.supporters(ctx.ledger, ctx.settings):
        d = D.resolve(ctx.repo, ctx.members, s.donor) or {}
        rows.append({"donor": s.donor, "name": D.donor_name(d) or s.donor, "organisation": str(d.get("organisation") or ""),
                     "email": str(d.get("email") or "") if ctx.can("members.read") else "",   # addresses: members.read
                     "member": D.is_member(s.donor), "status": status_out(s)})
    return {"levels": levels_out(ctx), "rows": rows, "projects": P.defined(ctx.settings)}


@router.put("/supporters/levels", response_model=SupportersView)
def supporter_levels(body: SupporterLevelsIn, ctx: Ctx = Depends(require("finance.write"))):
    known = {p["key"] for p in P.defined(ctx.settings)}
    for x in body.levels:
        if x.project and x.project not in known:
            raise UserError(_("Unbekanntes Projekt %(key)s", key=x.project))
    with ctx.write("Unterstützerstufen geändert"):
        cfg = dict(ctx.repo.settings)
        cfg["supporter_levels"] = [x.model_dump() for x in body.levels]
        ctx.repo.save_settings(cfg)
    return supporters(ctx)


@router.get("/donors", response_model=DonorList)
def donor_list(ctx: Ctx = Depends(require("members.read"))):
    last: dict[str, dt.date] = {}
    for x in D.donations(ctx.ledger):
        last[x.donor] = max(last.get(x.donor, x.date), x.date)
    return {"rows": [{**donor_out(d), "last_donation": S.date(last.get(d["id"]))} for d in D.records(ctx.repo)]}


@router.post("/donors", status_code=201, response_model=DonorSaved)
def donor_create(body: DonorIn, ctx: Ctx = Depends(require("finance.write"))):
    with ctx.write("Spender/in erfasst"):
        d = D.create(ctx.repo, body.model_dump())
    return {"donor": donor_out(d), "message": _("%(name)s als Spender/in erfasst.", name=D.donor_name(d))}


def donor_or_404(ctx: Ctx, donor_id: str) -> dict:
    d = D.resolve(ctx.repo, ctx.members, donor_id)
    if not d:
        raise HTTPException(404)
    return d


@router.get("/donors/{donor_id}", response_model=DonorView)
def donor_view(donor_id: str, ctx: Ctx = Depends(require("members.read"))):
    d = donor_or_404(ctx, donor_id)
    member = D.is_member(donor_id)
    xs = D.donations(ctx.ledger, donor=donor_id, reversed_too=True)
    after = None if member else D.delete_after(ctx.ledger, ctx.settings, donor_id)
    path = f"members/{donor_id}.yaml" if member else f"{D.DIR}/{donor_id}.yaml"
    rs = receipts(ctx, donor=donor_id)
    who = {donor_id: D.donor_name(d)}
    found = D.supporter(ctx.settings, [x for x in xs if not x.reversed_by], donor_id)
    return {"donor": donor_out(d, donor_id), "supporter": status_out(found) if found else None, "member": member,
            "years": year_totals([x for x in xs if not x.reversed_by], rs, donor_id),
            "donations": [row(ctx, x, who) for x in reversed(xs)],
            "receipts": [receipt_row(ctx, r, who) for r in reversed(rs)],
            "delete_after": S.date(after), "deletable": not member and (after is None or after < dt.date.today()),
            "history": ctx.repo.history(20, path) if not member else []}


def external_or_404(ctx: Ctx, donor_id: str) -> dict:
    d = D.get(ctx.repo, donor_id)
    if not d:
        raise HTTPException(404)
    return d


@router.put("/donors/{donor_id}", response_model=DonorSaved)
def donor_update(donor_id: str, body: DonorIn, ctx: Ctx = Depends(require("finance.write"))):
    external_or_404(ctx, donor_id)
    with ctx.write(f"Spender/in {donor_id} geändert"):
        # read again under the lock: a delete just before must not be undone by this save
        d, changed = D.update(ctx.repo, external_or_404(ctx, donor_id), body.model_dump())
    return {"donor": donor_out(d), "message": _("Gespeichert.") if changed else _("Keine Änderungen.")}


@router.delete("/donors/{donor_id}", response_model=MessageOut)
def donor_delete(donor_id: str, ctx: Ctx = Depends(require("finance.write"))):
    external_or_404(ctx, donor_id)
    with ctx.write(f"Spender/in {donor_id} gelöscht (Aufbewahrungsfrist abgelaufen)"):
        d = external_or_404(ctx, donor_id)   # again under the lock: deleted twice is a 404, not a 500
        D.delete(ctx.repo, ctx.ledger, ctx.settings, d)
    return {"message": _("Die Angaben zu %(name)s sind gelöscht; die Buchungen bleiben.", name=D.donor_name(d))}


def _pdf(data: bytes, filename: str) -> Response:
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{filename}"', "Cache-Control": "no-store"})


@router.post("/receipts", response_model=ReceiptsIssued)
def receipts_issue(body: ReceiptsIn, ctx: Ctx = Depends(require("finance.write"))):
    """Issue the receipts of a year: for every donor (or the ones given) without a receipt, or
    whose receipt no longer matches the books (a new number that replaces it); a receipt whose
    donations were all reversed is withdrawn. The worker archives the PDFs."""
    y = _year(body.year)
    day, floor = parse_date(body.date), to_money(body.minimum or 0)
    donors = [x.strip() for x in body.donors if x.strip()] or None
    with ctx.write(f"Spendenbestätigungen {y} ausgestellt"):
        new = A.issue(ctx.repo, ctx.ledger, ctx.members, y, donor_ids=donors, minimum=floor, day=day,
                      user=ctx.user["username"])
        voided = A.withdraw(ctx.repo, ctx.ledger, y, donor_ids=donors, user=ctx.user["username"])
    A.queue(ctx.repo, [r.number for r in new])
    replaced = sum(1 for r in new if r.replaces)
    # outdated ones the run left (a total below the minimum): say so, do not claim all match
    left = sum(1 for r in receipts(ctx, y) if r.outdated and (donors is None or r.donor in donors))
    parts = []
    if replaced:
        parts.append(_("Spendenbestätigungen ausgestellt: %(n)s, davon %(replaced)s anstelle einer veralteten.",
                       n=len(new), replaced=replaced))
    elif new:
        parts.append(_("Spendenbestätigungen ausgestellt: %(n)s.", n=len(new)))
    if voided:
        parts.append(_("Widerrufen, weil die Spenden storniert sind: %(n)s.", n=len(voided)))
    if left:
        parts.append(_("Veraltet und unter dem Mindestbetrag, nicht neu ausgestellt: %(n)s.", n=left))
    if not parts:
        parts.append(_("Keine neuen Bestätigungen: die ausgestellten stimmen mit der Buchhaltung überein."))
    return {"issued": [r.number for r in new], "voided": [r.number for r in voided],
            "batch": new[0].batch if new else None, "message": " ".join(parts)}


@router.get("/receipt.pdf", **file("application/pdf"))
def receipt_one(donor: str, year: int | None = None, number: str = "", ctx: Ctx = Depends(user_dep)):
    """One donor's receipt for a year: for the board and the auditors, or a member's own. The
    receipt standing for the year (or the one with ``number``, also a replaced or withdrawn one)
    as archived; a draft without number while none stands."""
    if not (ctx.can("finance.read") or (donor and donor == ctx.user.get("member_id"))):
        raise HTTPException(403)
    y = _year(year)
    if number:
        r = A.find(ctx.repo, number)
        if not r or r.donor != donor:
            raise HTTPException(404)
    else:
        r = A.current(A.log(ctx.repo, y, donor), y, donor)
    if r:
        return _pdf(A.pdf_of(ctx.repo, ctx.ledger, ctx.members, r), f"spendenbestaetigung-{r.number}.pdf")
    items = D.by_donor(ctx.repo, ctx.members, ctx.ledger, y, donor_ids=[donor])
    if not items:
        raise HTTPException(404, _("Keine Spenden in diesem Jahr."))
    return _pdf(receipt.render(ctx.settings, items), f"spendenbestaetigung-{y}-{donor}-entwurf.pdf")


@router.get("/receipts.pdf", **file("application/pdf"))
def receipts_batch(year: int | None = None, minimum: str = "0", batch: str = "",
                   ctx: Ctx = Depends(require("finance.read"))):
    """The receipts issued for a year in one PDF for printing (with a cover page), sorted by
    postcode and name: the ones standing and still matching the books (not the outdated: issue
    them again first), or those of one issue run (``batch``, as issued); ``minimum`` leaves out the
    receipts with a smaller total."""
    y, floor = _year(year), to_money(minimum or 0)
    rs = [r for r in receipts(ctx, y) if (r.batch == batch if batch else r.standing and not r.outdated)
          and r.total >= floor]
    return _pdf(A.render(ctx.repo, ctx.ledger, ctx.members, rs, cover=True), f"spendenbestaetigungen-{y}.pdf")
