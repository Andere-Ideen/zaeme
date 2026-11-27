"""Employment and pay: employments, entries, pay runs, payslips, payouts, the year's figures.

Who sees what: salaries are sensitive, so the details (lines, deductions, AHV numbers, hours) need
``employment.read`` (treasurer, auditors, administrator), every change ``employment.write``
(treasurer, administrator); the board as a whole has neither. ``finance.read`` sees the bookings in
the journal (name, total, accounts), never the breakdown: the bookings carry no ``document``. An
employee with a login sees their own payslips and Lohnausweis figures (``/mine``, a payslip and its
PDF when it is theirs). No route here is open to an API token.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from ...api import serialize as S
from ...api.deps import Ctx, module, require, user_dep
from ...api.schemas import Account, Date, IdMessage, MessageOut, Money, Out, Person, Project, file
from ...core import events, pain001
from ...core import projects as P
from ...core.errors import UserError
from ...core.i18n import _
from ...core.members import full_name
from ...core.util import csv_cell, fmt_money, parse_date
from . import archive as A
from . import core as C
from . import documents
from . import rates as R

router = APIRouter(prefix="/api/employment", tags=["employment"], dependencies=[Depends(module("employment"))])


# ---------------------------------------------------------------- request bodies
class PersonIn(BaseModel):
    first_name: str = ""
    last_name: str = ""
    street: str = ""
    house_no: str = ""
    postcode: str = ""
    city: str = ""
    country: str = "CH"
    birthdate: str = ""
    email: str = ""
    language: str = ""
    iban: str = ""


class EmploymentIn(BaseModel):
    person: str = ""                     # M… or P…; or new_person
    new_person: PersonIn | None = None
    function: str = ""
    start: str = ""
    end: str = ""
    pay_type: str = ""
    rate: str = ""
    holiday_pct: str = ""
    hours_per_week: str = ""
    expected_units: str = ""
    ahv_number: str = ""
    reference_age_from: str = ""
    waives_allowance: bool = False
    withholding: bool = False
    iban: str = ""
    bvg_employee: str = ""
    bvg_employer: str = ""
    project: str = ""
    transport_free: bool = False
    canteen: bool = False
    informed_on: str = ""
    notes: str = ""


class ContributionsIn(BaseModel):
    on: str


class EntryIn(BaseModel):
    date: str
    units: str
    text: str = ""


class RunIn(BaseModel):
    period: str                          # "2027-03"
    date: str = ""                       # the day of the payment (default: the month's last day)
    employments: list[str] | None = None


class LineIn(BaseModel):
    type: str
    text: str = ""
    units: str = ""
    rate: str = ""
    amount: str = ""
    field: str = ""
    locked: bool = False


class DraftIn(BaseModel):
    period_from: str
    period_to: str
    date: str
    lines: list[LineIn]
    catch_up_employer: bool = False


class BookIn(BaseModel):
    ids: list[str]


class CorrectIn(BaseModel):
    reason: str


class PayIn(BaseModel):
    numbers: list[str]
    money: str
    date: str = ""


class SocialIn(BaseModel):
    target: str
    amount: str
    date: str = ""
    money: str
    text: str = ""


class RatesIn(BaseModel):
    values: dict[str, str]


class EmpSettingsIn(BaseModel):
    procedure: str = "ordinary"
    employer_kind: str = "other"
    compensation_office: str = ""
    office_member_number: str = ""
    canton: str = ""
    family_fund: str = ""
    accident_insurer: str = ""
    pension_fund: str = ""
    signer: str = ""
    expense_regulation: str = ""
    wage_account: str = ""
    nbu_employer: bool = False


# ---------------------------------------------------------------- response models
class EmpWarning(Out):
    key: str
    level: str          # error | warn | info
    text: str


class Deadline(Out):
    date: Date
    text: str


class EmpPerson(Out):
    id: str
    name: str
    member: bool
    first_name: str
    last_name: str
    street: str
    house_no: str
    postcode: str
    city: str
    country: str
    birthdate: str
    email: str
    language: str
    iban: str


class EmploymentRow(Out):
    id: str
    person: str
    person_name: str
    member: bool
    function: str
    start: Date | None
    end: Date | None
    pay_type: str
    pay_type_label: str
    rate: Money
    running: bool


class EmploymentOut(Out):
    id: str
    person: str
    function: str
    start: Date | None
    end: Date | None
    pay_type: str
    rate: Money
    holiday_pct: str
    hours_per_week: str
    expected_units: str
    ahv_number: str
    reference_age_from: Date | None
    waives_allowance: bool
    withholding: bool
    contributions_requested_on: Date | None
    iban: str
    bvg_employee: Money
    bvg_employer: Money
    project: str | None
    transport_free: bool
    canteen: bool
    informed_on: Date | None
    notes: str
    created: str


class PayslipRow(Out):
    number: str
    employment: str
    person: str
    person_name: str
    function: str
    period_from: Date
    period_to: Date
    date: Date
    gross: Money
    payout: Money
    status: str
    status_label: str
    corrects: str | None
    replaces: str | None


class Entry(Out):
    id: str
    date: Date
    units: str
    text: str


class DraftRow(Out):
    id: str
    employment: str
    person_name: str
    period_from: Date
    period_to: Date
    date: Date
    gross: Money
    payout: Money
    warnings: list[EmpWarning]
    blocked: bool


class EmploymentView(Out):
    employment: EmploymentOut
    person: EmpPerson
    payslips: list[PayslipRow]
    drafts: list[DraftRow]
    entries: list[Entry]
    entries_year: int
    warnings: list[EmpWarning]
    expected_yearly: Money | None
    reference_age: Date | None        # suggested from the birthdate (65); corrected by reference_age_from
    pay_types: dict[str, str]
    projects: list[Project]


class EmploymentsView(Out):
    year: int
    employments: list[EmploymentRow]
    people: list[EmpPerson]
    members: list[Person]             # for a new employment (employment.write with members.read)
    warnings: list[EmpWarning]
    deadlines: list[Deadline]
    drafts: int
    payable_count: int
    payable_sum: Money
    pay_types: dict[str, str]
    projects: list[Project]


class Created(Out):
    id: str
    person: str
    message: str


class Updated(Out):
    message: str
    changed: list[str]
    inform: bool                      # a field of the Art. 330b information changed


class EntriesView(Out):
    year: int
    entries: list[Entry]


class PayslipLine(Out):
    type: str
    type_label: str
    text: str
    units: str | None
    rate: Money | None
    amount: Money
    field: str
    locked: bool


class PayslipResult(Out):
    gross: Money
    expenses: Money
    ahv_wage: Money
    catch_up: Money
    alv_wage: Money
    uvg_wage: Money
    allowance: Money
    small_wage: bool
    young: bool
    pensioner: bool
    employee: dict[str, Money]
    employer: dict[str, Money]
    employee_total: Money
    employer_total: Money
    net: Money
    payout: Money


class LineType(Out):
    key: str
    label: str
    field: str
    fields: list[str]
    wage: bool


class DraftOut(Out):
    id: str
    employment: str
    person: str
    person_name: str
    function: str
    period_from: Date
    period_to: Date
    date: Date
    lines: list[PayslipLine]
    result: PayslipResult
    rates: dict[str, str]
    warnings: list[EmpWarning]
    blocked: bool
    year_to_date: dict[str, Money]
    replaces: str | None
    corrects: str | None
    catch_up_employer: bool


class DraftView(Out):
    draft: DraftOut
    line_types: list[LineType]


class DraftsView(Out):
    drafts: list[DraftRow]


class RunSkipped(Out):
    employment: str
    name: str
    reason: str


class RunOut(Out):
    drafts: list[DraftRow]
    skipped: list[RunSkipped]
    message: str


class PayslipsBooked(Out):
    numbers: list[str]
    message: str


class PayslipOut(Out):
    number: str
    employment: str
    person: str
    person_name: str
    function: str
    period_from: Date
    period_to: Date
    date: Date
    status: str
    status_label: str
    lines: list[PayslipLine]
    result: PayslipResult
    rates: dict[str, str]
    warnings: list[EmpWarning]
    year_to_date: dict[str, Money]
    replaces: str | None
    corrects: str | None
    txn_id: str | None
    payment_id: str | None
    archived: bool
    own: bool


class PayslipView(Out):
    payslip: PayslipOut
    money_accounts: list[Account]
    can_write: bool


class DebtorIban(Out):
    iban: str
    account: str | None


class PayslipsView(Out):
    year: int | None
    payslips: list[PayslipRow]
    money_accounts: list[Account]
    debtor_accounts: list[DebtorIban]
    payable_count: int
    payable_sum: Money
    payable_without_iban: list[str]
    pain001_problem: str | None
    statuses: dict[str, str]


class Paid(Out):
    ids: list[str]
    message: str


class YearRow(Out):
    person: str
    name: str
    ahv_number: str
    birthdate: str
    period_from: Date | None
    period_to: Date | None
    payslips: int
    gross: Money
    ahv_wage: Money
    alv_wage: Money
    uvg_wage: Money
    employee: Money                  # AHV/IV/EO, ALV, NBU and BVG of the employee
    employer: Money
    withholding: Money
    expenses: Money
    payout: Money
    small: bool


class CertificateRef(Out):
    employment: str
    person_name: str
    function: str


class YearView(Out):
    year: int
    people: list[YearRow]
    total: YearRow
    declared: list[YearRow]
    small: list[YearRow]
    declaration_submitted: str | None      # when it was marked as submitted (event)
    certificates: list[CertificateRef]
    years: list[int]
    office: str


class CertificateOut(Out):
    employment: str
    person: str
    person_name: str
    year: int
    payslips: list[str]
    ahv_number: str
    birthdate: str
    period_from: Date | None
    period_to: Date | None
    transport_free: bool
    canteen: bool
    address: list[str]
    signer: str
    fields: dict[str, Money]
    remarks: list[str]
    copy_canton: bool


class RateRow(Out):
    key: str
    label: str
    unit: str
    value: str
    source: str
    own: bool                         # set by the Kasse / insurer: no default


class RatesOut(Out):
    year: int
    based_on: str
    stored: bool
    copied: bool
    values: list[RateRow]


class EmpSettings(Out):
    procedure: str
    employer_kind: str
    compensation_office: str
    office_member_number: str
    canton: str
    family_fund: str
    accident_insurer: str
    pension_fund: str
    signer: str
    expense_regulation: str
    wage_account: str
    nbu_employer: bool


class SettingsView(Out):
    settings: EmpSettings
    wage_account: str                 # the account wages go to now
    expense_accounts: list[Account]
    employer_kinds: dict[str, str]
    procedures: dict[str, str]


class PeopleView(Out):
    people: list[EmpPerson]


class MyEmployment(Out):
    id: str
    function: str
    start: Date | None
    end: Date | None
    certificate_years: list[int]


class Mine(Out):
    employments: list[MyEmployment]
    payslips: list[PayslipRow]


class EmpDashboard(Out):
    warnings: list[EmpWarning]        # for employment.read
    drafts: int
    payable: int
    newest: PayslipRow | None         # the employee's newest payslip


# ---------------------------------------------------------------- helpers
def _warnings(keys) -> list[dict]:
    return [C.warning(k) for k in dict.fromkeys(keys) if k in C.WARNINGS]


def _person_out(repo, members, pid: str) -> dict:
    p = C.person(repo, members, pid) or {}
    return {"id": pid, "name": full_name(p) or pid, "member": C.is_member(pid),
            **{k: str(p.get(k) or "") for k in C.PERSON_FIELDS}}


def _row(ctx: Ctx, e: dict, names: dict[str, str]) -> dict:
    today = dt.date.today()
    pay = e.get("pay") or {}
    return {"id": e["id"], "person": e["person"], "person_name": names.get(e["person"], e["person"]),
            "member": C.is_member(e["person"]), "function": e.get("function", ""), "start": e.get("start"),
            "end": e.get("end"), "pay_type": pay.get("type", ""), "pay_type_label": _(C.PAY_TYPES.get(pay.get("type"), "")) if pay.get("type") else "",
            "rate": S.money(C.D(pay.get("rate"))), "running": C.active(e, today, today)}


def _employment_out(e: dict) -> dict:
    pay, bvg, f11 = e.get("pay") or {}, e.get("bvg") or {}, e.get("form11") or {}
    return {"id": e["id"], "person": e["person"], "function": e.get("function", ""), "start": e.get("start"),
            "end": e.get("end"), "pay_type": pay.get("type", ""), "rate": S.money(C.D(pay.get("rate"))),
            "holiday_pct": str(pay.get("holiday_pct") or ""), "hours_per_week": str(e.get("hours_per_week") or ""),
            "expected_units": str(e.get("expected_units") or ""), "ahv_number": e.get("ahv_number") or "",
            "reference_age_from": e.get("reference_age_from"), "waives_allowance": bool(e.get("waives_allowance")),
            "withholding": bool(e.get("withholding")),
            "contributions_requested_on": (e.get("contributions_requested") or {}).get("on"),
            "iban": e.get("iban") or "", "bvg_employee": S.money(C.D(bvg.get("employee"))),
            "bvg_employer": S.money(C.D(bvg.get("employer"))), "project": e.get("project"),
            "transport_free": bool(f11.get("transport_free")), "canteen": bool(f11.get("canteen")),
            "informed_on": e.get("informed_on"), "notes": e.get("notes") or "", "created": e.get("created", "")}


def _fields(body: dict) -> dict:
    """The request's flat fields as the record's (only those sent)."""
    out = {k: body[k] for k in ("function", "start", "end", "hours_per_week", "expected_units", "ahv_number",
                                "reference_age_from", "waives_allowance", "withholding", "iban", "project",
                                "informed_on", "notes") if k in body}
    if {"pay_type", "rate", "holiday_pct"} & set(body):
        out["pay"] = {"type": body.get("pay_type"), "rate": body.get("rate"), "holiday_pct": body.get("holiday_pct")}
    if {"bvg_employee", "bvg_employer"} & set(body):
        out["bvg"] = {"employee": body.get("bvg_employee"), "employer": body.get("bvg_employer")}
    if {"transport_free", "canteen"} & set(body):
        out["form11"] = {"transport_free": body.get("transport_free"), "canteen": body.get("canteen")}
    return out


def _names(ctx: Ctx, pids) -> dict[str, str]:
    return {pid: C.person_name(ctx.repo, ctx.members, pid) for pid in set(pids)}


def _payslip_row(ps: C.Payslip, names: dict[str, str], functions: dict[str, str]) -> dict:
    r, rec = ps.record.get("result") or {}, ps.record
    return {"number": ps.number, "employment": rec["employment"], "person": rec["person"],
            "person_name": names.get(rec["person"], rec["person"]), "function": functions.get(rec["employment"], ""),
            "period_from": rec["period"]["from"], "period_to": rec["period"]["to"], "date": rec["date"],
            "gross": S.money(C.D(r.get("gross"))), "payout": S.money(C.D(r.get("payout"))), "status": ps.status,
            "status_label": _(ps.status), "corrects": rec.get("corrects"), "replaces": rec.get("replaces")}


def _functions(ctx: Ctx) -> dict[str, str]:
    return {e["id"]: e.get("function", "") for e in C.employments(ctx.repo)}


def _lines(lines: list[dict]) -> list[dict]:
    return [{"type": ln["type"], "type_label": _(C.LINE_TYPES[ln["type"]][0]) if ln["type"] in C.LINE_TYPES else ln["type"],
             "text": ln.get("text", ""), "units": ln.get("units"),
             "rate": S.money(C.D(ln["rate"])) if ln.get("rate") not in (None, "") else None,
             "amount": S.money(C.D(ln.get("amount"))), "field": str(ln.get("field") or ""), "locked": bool(ln.get("locked"))}
            for ln in lines]


def _result(r: dict) -> dict:
    return {**{k: S.money(C.D(r.get(k))) for k in ("gross", "expenses", "ahv_wage", "catch_up", "alv_wage", "uvg_wage",
                                                   "allowance", "employee_total", "employer_total", "net", "payout")},
            **{k: bool(r.get(k)) for k in ("small_wage", "young", "pensioner")},
            "employee": {k: S.money(C.D(v)) for k, v in (r.get("employee") or {}).items()},
            "employer": {k: S.money(C.D(v)) for k, v in (r.get("employer") or {}).items()}}


def _draft_row(ctx: Ctx, d: dict, names: dict[str, str]) -> dict:
    try:
        ev = C.evaluate(ctx.repo, ctx.ledger, ctx.members, d)
        res, keys = ev["result"], ev["warnings"]
    except UserError as exc:   # a draft whose employment is gone, or broken rates: shown, not booked
        res, keys = {}, []
        return {"id": d["id"], "employment": d.get("employment", ""), "person_name": names.get(d.get("person", ""), ""),
                "period_from": d["period"]["from"], "period_to": d["period"]["to"], "date": d["date"],
                "gross": "0.00", "payout": "0.00", "warnings": [{"key": "error", "level": "error", "text": str(exc)}],
                "blocked": True}
    return {"id": d["id"], "employment": d["employment"], "person_name": names.get(d["person"], d["person"]),
            "period_from": d["period"]["from"], "period_to": d["period"]["to"], "date": d["date"],
            "gross": S.money(C.D(res.get("gross"))), "payout": S.money(C.D(res.get("payout"))),
            "warnings": _warnings(keys), "blocked": any(k in C.BLOCKING for k in keys)}


def _draft_out(ctx: Ctx, d: dict) -> dict:
    ev = C.evaluate(ctx.repo, ctx.ledger, ctx.members, d)
    e = ev["employment"]
    return {"id": d["id"], "employment": e["id"], "person": e["person"],
            "person_name": C.person_name(ctx.repo, ctx.members, e["person"]), "function": e.get("function", ""),
            "period_from": d["period"]["from"], "period_to": d["period"]["to"], "date": d["date"],
            "lines": _lines(d.get("lines") or []), "result": _result(ev["result"]), "rates": ev["rates"].snapshot(),
            "warnings": _warnings(ev["warnings"]), "blocked": any(k in C.BLOCKING for k in ev["warnings"]),
            "year_to_date": ev["year_to_date"], "replaces": d.get("replaces"), "corrects": d.get("corrects"),
            "catch_up_employer": bool(d.get("catch_up_employer"))}


def _line_types() -> list[dict]:
    return [{"key": k, "label": _(label), "field": f, "fields": list(C.FIELDS_FOR[k]), "wage": wage}
            for k, (label, f, wage) in C.LINE_TYPES.items()]


def _own(ctx: Ctx, pid: str) -> bool:
    return bool(ctx.user and ctx.user.get("member_id")) and ctx.user.get("member_id") == pid


def _visible_payslip(ctx: Ctx, number: str) -> C.Payslip:
    """A payslip the user may see: their own, or any with employment.read. Else 404."""
    try:
        ps = C.payslip(ctx.repo, ctx.ledger, number)
    except UserError:
        raise HTTPException(404) from None
    if not ctx.can("employment.read") and not _own(ctx, ps.record["person"]):
        raise HTTPException(404)
    return ps


def _employment_or_404(ctx: Ctx, employment_id: str) -> dict:
    try:
        return C.employment(ctx.repo, employment_id)
    except UserError:
        raise HTTPException(404, _("Anstellung %(id)s nicht gefunden", id=employment_id[:20])) from None


def _payable_sum(items) -> str:
    return S.money(sum((ps.payout for ps in items), Decimal(0)))


# ---------------------------------------------------------------- overview, own data, dashboard
@router.get("", response_model=EmploymentsView)
def overview(year: int = 0, ctx: Ctx = Depends(require("employment.read"))):
    year = year or dt.date.today().year
    items = C.employments(ctx.repo)
    names = _names(ctx, [e["person"] for e in items])
    booked = C.payslips(ctx.repo, ctx.ledger)
    payable = [ps for ps in booked if ps.payable]
    members = [{"id": m["id"], "name": full_name(m)} for m in ctx.members.all()
               if m.get("status") not in ("left", "deceased")] if ctx.can("employment.write") and ctx.can("members.read") else []
    return {"year": year, "employments": [_row(ctx, e, names) for e in items],
            "people": [_person_out(ctx.repo, ctx.members, p["id"]) for p in C.people(ctx.repo)], "members": members,
            "warnings": _warnings(C.overview_warnings(ctx.repo, ctx.members, year)),
            "deadlines": C.deadlines(dt.date.today()), "drafts": len(C.drafts(ctx.repo)),
            "payable_count": len(payable), "payable_sum": _payable_sum(payable),
            "pay_types": {k: _(v) for k, v in C.PAY_TYPES.items()}, "projects": P.active(ctx.settings)}


@router.get("/mine", response_model=Mine)
def mine(ctx: Ctx = Depends(user_dep)):
    """The logged-in member's own employments and payslips (booked ones)."""
    mid = ctx.user.get("member_id") or ""
    if not mid:
        return {"employments": [], "payslips": []}
    items = C.employments(ctx.repo, mid)
    booked = [ps for ps in C.payslips(ctx.repo, ctx.ledger, person_id=mid) if ps.status != C.DRAFT]
    functions = {e["id"]: e.get("function", "") for e in items}
    names = {mid: full_name(ctx.member) or mid}
    years: dict[str, set[int]] = {}
    for ps in booked:
        if ps.status in (C.BOOKED, C.PAID):
            years.setdefault(ps.record["employment"], set()).add(ps.year)
    return {"employments": [{"id": e["id"], "function": e.get("function", ""), "start": e.get("start"),
                             "end": e.get("end"), "certificate_years": sorted(years.get(e["id"], ()), reverse=True)}
                            for e in items],
            "payslips": [_payslip_row(ps, names, functions) for ps in booked]}


@router.get("/dashboard", response_model=EmpDashboard)
def dashboard(ctx: Ctx = Depends(user_dep)):
    out = {"warnings": [], "drafts": 0, "payable": 0, "newest": None}
    if ctx.can("employment.read"):
        out["warnings"] = _warnings(C.overview_warnings(ctx.repo, ctx.members, dt.date.today().year))
        out["drafts"] = len(C.drafts(ctx.repo))
        out["payable"] = sum(1 for ps in C.payslips(ctx.repo, ctx.ledger) if ps.payable)
    mid = ctx.user.get("member_id") or ""
    if mid:
        own = [ps for ps in C.payslips(ctx.repo, ctx.ledger, person_id=mid) if ps.status in (C.BOOKED, C.PAID)]
        if own:
            out["newest"] = _payslip_row(own[0], {mid: full_name(ctx.member)}, _functions(ctx))
    return out


# ---------------------------------------------------------------- people (external employees)
@router.get("/people", response_model=PeopleView)
def people(ctx: Ctx = Depends(require("employment.read"))):
    return {"people": [_person_out(ctx.repo, ctx.members, p["id"]) for p in C.people(ctx.repo)]}


@router.post("/people", status_code=201, response_model=IdMessage)
def person_create(body: PersonIn, ctx: Ctx = Depends(require("employment.write"))):
    with ctx.write("Person (Anstellung) erfasst"):
        rec = C.save_person(ctx.repo, body.model_dump())
    return {"id": rec["id"], "message": _("%(name)s erfasst.", name=full_name(rec))}


@router.get("/people/{person_id}", response_model=EmpPerson)
def person_get(person_id: str, ctx: Ctx = Depends(require("employment.read"))):
    if not C.person_file(ctx.repo, person_id):
        raise HTTPException(404)
    return _person_out(ctx.repo, ctx.members, person_id)


@router.put("/people/{person_id}", response_model=MessageOut)
def person_update(person_id: str, body: PersonIn, ctx: Ctx = Depends(require("employment.write"))):
    if not C.person_file(ctx.repo, person_id):
        raise HTTPException(404)
    with ctx.write(f"Person {person_id} (Anstellung) geändert"):
        C.save_person(ctx.repo, body.model_dump(exclude_unset=True), person_id)
    return {"message": _("Gespeichert.")}


@router.delete("/people/{person_id}", response_model=MessageOut)
def person_delete(person_id: str, ctx: Ctx = Depends(require("employment.write"))):
    if not C.person_file(ctx.repo, person_id):
        raise HTTPException(404)
    with ctx.write(f"Lohndaten von {person_id} gelöscht (Aufbewahrungsfrist abgelaufen)"):
        C.delete_person(ctx.repo, person_id)
    return {"message": _("Die Daten der Person sind gelöscht; die Buchungen bleiben.")}


@router.get("/people/{person_id}/export", **file("application/json"))
def person_export(person_id: str, ctx: Ctx = Depends(require("employment.read"))):
    """Everything about an external person (Art. 25 DSG): they have no login, the treasurer hands it over."""
    if not C.person_file(ctx.repo, person_id):
        raise HTTPException(404)
    bookings = [{"id": t.id, "date": t.date.isoformat(), "text": t.narration,
                 "postings": [{"account": p.account, "amount": str(p.amount)} for p in t.postings]}
                for t in ctx.ledger.transactions() if t.meta.get("person") == person_id]
    payload = {"exported": dt.datetime.now().isoformat(timespec="seconds"), "association": ctx.settings.get("name"),
               **C.personal_data(ctx.repo, person_id), "bookings": bookings,
               "events": events.query(ctx.repo, person=person_id),
               "note": _("Auskunft nach Art. 25 DSG. Buchungen werden nach Art. 958f OR 10 Jahre aufbewahrt.")}
    return Response(json.dumps(payload, ensure_ascii=False, indent=2, default=str), media_type="application/json",
                    headers={"Content-Disposition": f"attachment; filename=lohndaten-{person_id}.json"})


# ---------------------------------------------------------------- rates and settings
def _rates_out(rt: R.Rates) -> dict:
    return {"year": rt.year, "based_on": rt.based_on, "stored": rt.stored, "copied": rt.copied,
            "values": [{"key": k, "label": _(label), "unit": unit,
                        "value": f"{rt.values[k]}" if rt.values.get(k) is not None else "",
                        "source": _(rt.sources.get(k, "")) if rt.sources.get(k) else "", "own": k in R.OWN}
                       for k, (label, unit) in R.FIELDS.items()]}


@router.get("/rates/{year}", response_model=RatesOut)
def rates_get(year: int, ctx: Ctx = Depends(require("employment.read"))):
    return _rates_out(R.get(ctx.repo, year))


@router.put("/rates/{year}", response_model=RatesOut)
def rates_put(year: int, body: RatesIn, ctx: Ctx = Depends(require("employment.write"))):
    with ctx.write(f"Lohnsätze {year} geändert"):
        rt = R.save(ctx.repo, year, body.values)
    return _rates_out(rt)


@router.post("/rates/{year}/defaults", response_model=RatesOut)
def rates_defaults(year: int, ctx: Ctx = Depends(require("employment.write"))):
    with ctx.write(f"Lohnsätze {year}: Standardwerte"):
        rt = R.save(ctx.repo, year, restore=True)
    return _rates_out(rt)


@router.get("/settings", response_model=SettingsView)
def settings_get(ctx: Ctx = Depends(require("employment.read"))):
    cfg = C.settings(ctx)
    try:
        wage = C.wage_account(ctx.ledger, cfg)
    except UserError:
        wage = ""
    return {"settings": cfg.model_dump(), "wage_account": wage,
            "expense_accounts": [S.account(a) for a in ctx.ledger.accounts(["Expenses"], include_children=True)],
            "employer_kinds": {k: _(v) for k, v in C.EMPLOYER_KINDS.items()},
            "procedures": {k: _(v) for k, v in C.PROCEDURES.items()}}


@router.put("/settings", response_model=MessageOut)
def settings_put(body: EmpSettingsIn, ctx: Ctx = Depends(require("employment.write"))):
    data = body.model_dump()
    data["canton"] = data["canton"].strip().upper()
    if data["wage_account"]:
        acc = ctx.ledger.account(data["wage_account"])
        if not acc or acc.root != "Expenses" or acc.closed:
            raise UserError(_("Bitte ein Aufwandkonto wählen."))
    try:
        parsed = C.Settings.model_validate(data)
    except ValueError as exc:
        raise UserError(_("Die Einstellungen des Moduls %(module)s sind ungültig: %(problem)s",
                          module=_("Anstellungen & Löhne"), problem=str(exc)[:300])) from None
    with ctx.write("Einstellungen geändert: employment"):
        ctx.repo.save_settings({**ctx.repo.settings, "employment": parsed.model_dump(mode="json")})
    return {"message": _("Einstellungen gespeichert.")}


# ---------------------------------------------------------------- drafts, runs, booking
@router.get("/drafts", response_model=DraftsView)
def drafts_list(ctx: Ctx = Depends(require("employment.read"))):
    items = C.drafts(ctx.repo)
    names = _names(ctx, [d.get("person", "") for d in items])
    return {"drafts": [_draft_row(ctx, d, names) for d in items]}


@router.post("/runs", status_code=201, response_model=RunOut)
def run(body: RunIn, ctx: Ctx = Depends(require("employment.write"))):
    """Drafts for a month for every running employment (or the ones given)."""
    with ctx.write(f"Lohnlauf {body.period[:7]}"):
        made, skipped = C.run(ctx.repo, ctx.ledger, period=body.period, date=body.date, user=ctx.user["username"],
                              only=body.employments)
    pids = {d["person"] for d in made} | {C.employment(ctx.repo, s["employment"])["person"] for s in skipped}
    names = _names(ctx, pids)
    person_of = {e["id"]: e["person"] for e in C.employments(ctx.repo)}
    return {"drafts": [_draft_row(ctx, d, names) for d in made],
            "skipped": [{**s, "name": names.get(person_of.get(s["employment"], ""), "")} for s in skipped],
            "message": _("%(n)s Entwürfe erstellt.", n=len(made))}


@router.get("/drafts/{draft_id}", response_model=DraftView)
def draft_get(draft_id: str, ctx: Ctx = Depends(require("employment.read"))):
    try:
        d = C.draft(ctx.repo, draft_id)
    except UserError:
        raise HTTPException(404) from None
    return {"draft": _draft_out(ctx, d), "line_types": _line_types()}


@router.put("/drafts/{draft_id}", response_model=DraftView)
def draft_put(draft_id: str, body: DraftIn, ctx: Ctx = Depends(require("employment.write"))):
    try:
        C.draft(ctx.repo, draft_id)
    except UserError:
        raise HTTPException(404) from None
    with ctx.write(f"Lohnabrechnung (Entwurf) geändert {draft_id}"):
        d = C.update_draft(ctx.repo, draft_id, {"period": {"from": body.period_from, "to": body.period_to},
                                                 "date": body.date, "lines": [ln.model_dump() for ln in body.lines],
                                                 "catch_up_employer": body.catch_up_employer})
    return {"draft": _draft_out(ctx, d), "line_types": _line_types()}


@router.delete("/drafts/{draft_id}", response_model=MessageOut)
def draft_delete(draft_id: str, ctx: Ctx = Depends(require("employment.write"))):
    try:
        C.draft(ctx.repo, draft_id)
    except UserError:
        raise HTTPException(404) from None
    with ctx.write(f"Lohnabrechnung (Entwurf) verworfen {draft_id}"):
        C.discard_draft(ctx.repo, draft_id)
    return {"message": _("Entwurf verworfen.")}


@router.get("/drafts/{draft_id}/pdf", **file("application/pdf"))
def draft_pdf(draft_id: str, ctx: Ctx = Depends(require("employment.read"))):
    try:
        d = C.draft(ctx.repo, draft_id)
    except UserError:
        raise HTTPException(404) from None
    ev = C.evaluate(ctx.repo, ctx.ledger, ctx.members, d)
    data = documents.payslip(ctx.settings, {**d, "year_to_date": ev["year_to_date"]},
                             C.person(ctx.repo, ctx.members, d["person"]), rates=ev["rates"].snapshot(),
                             result=ev["result"], warnings=ev["warnings"], employment=ev["employment"])
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": "inline; filename=lohnabrechnung-entwurf.pdf"})


@router.post("/drafts/book", response_model=PayslipsBooked)
def book(body: BookIn, ctx: Ctx = Depends(require("employment.write"))):
    for draft_id in body.ids:
        try:
            C.draft(ctx.repo, draft_id)
        except UserError:
            raise HTTPException(404, _("Entwurf nicht gefunden")) from None
    with ctx.write("Lohnabrechnungen gebucht") as repo:
        numbers = C.book(ctx.repo, ctx.ledger, ctx.members, body.ids, user=ctx.user["username"])
        repo.pending_message = f"Lohnabrechnungen gebucht: {', '.join(numbers)[:200]} [{ctx.user['username']}]"
    A.queue(ctx.repo, numbers)   # after the commit: the worker archives the PDFs
    return {"numbers": numbers, "message": _("%(n)s Lohnabrechnungen gebucht: %(numbers)s", n=len(numbers),
                                             numbers=", ".join(numbers))}


# ---------------------------------------------------------------- payslips
@router.get("/payslips", response_model=PayslipsView)
def payslips_list(year: int = 0, status: str = "", ctx: Ctx = Depends(require("employment.read"))):
    items = C.payslips(ctx.repo, ctx.ledger, year=year or None)
    payable = [ps for ps in items if ps.payable] if not year else \
        [ps for ps in C.payslips(ctx.repo, ctx.ledger) if ps.payable]
    shown = [ps for ps in items if not status or ps.status == status]
    names = _names(ctx, [ps.record["person"] for ps in items + payable])
    employments = {e["id"]: e for e in C.employments(ctx.repo)}
    functions = {k: e.get("function", "") for k, e in employments.items()}
    return {"year": year or None, "payslips": [_payslip_row(ps, names, functions) for ps in shown],
            "money_accounts": [S.account(a) for a in ctx.ledger.money_accounts()],
            "debtor_accounts": pain001.debtor_accounts(ctx.settings), "payable_count": len(payable),
            "payable_sum": _payable_sum(payable),
            "payable_without_iban": [ps.number for ps in payable
                                     if not pain001.iban_ok(str((employments.get(ps.record["employment"]) or {}).get("iban") or ""))],
            "pain001_problem": pain001.problem(ctx.settings), "statuses": {s: _(s) for s in C.STATUSES}}


@router.post("/payslips/pay", response_model=Paid)
def pay(body: PayIn, ctx: Ctx = Depends(require("employment.write"))):
    """Book the payout of booked payslips (after the e-banking, or paid in cash)."""
    def load() -> list[C.Payslip]:
        out = []
        for number in dict.fromkeys(body.numbers):
            try:
                out.append(C.payslip(ctx.repo, ctx.ledger, number))
            except UserError:
                raise HTTPException(404, _("Lohnabrechnung %(number)s nicht gefunden", number=number[:20])) from None
        return out

    items = load()
    with ctx.write(f"Löhne ausbezahlt: {', '.join(ps.number for ps in items)[:200]}"):
        items = load()   # again inside the lock: never paid twice
        ids = C.pay(ctx.ledger, items, date=body.date, money_account=body.money, user=ctx.user["username"])
    total = fmt_money(sum((ps.payout for ps in items), Decimal(0)), ctx.settings.get("currency", "CHF"))
    return {"ids": ids, "message": _("%(n)s Auszahlungen gebucht (%(total)s).", n=len(ids), total=total)}


@router.get("/payouts", **file("application/xml"))
def payouts(iban: str = "", date: str = "", ctx: Ctx = Depends(require("employment.write"))):
    """pain.001 (SPS) for every booked, unpaid payslip with an IBAN; the payslip number is the
    end-to-end reference. Books nothing: book the payouts afterwards, or let the bank import do it."""
    problem = pain001.problem(ctx.settings)
    if problem:
        raise UserError(problem)
    debtor_iban = pain001.debtor_iban(iban)
    day = parse_date(date) or dt.date.today()
    if day < dt.date.today():
        raise UserError(_("Das Ausführungsdatum liegt in der Vergangenheit."))
    employments = {e["id"]: e for e in C.employments(ctx.repo)}
    transfers = []
    for ps in sorted((ps for ps in C.payslips(ctx.repo, ctx.ledger) if ps.payable), key=lambda p: p.number):
        e = employments.get(ps.record["employment"]) or {}
        if not pain001.iban_ok(str(e.get("iban") or "")):
            continue
        p = C.person(ctx.repo, ctx.members, ps.record["person"]) or {}
        try:
            country = pain001.country_code(str(p.get("country") or ""))
        except ValueError:
            raise UserError(_("Lohnabrechnung %(number)s: Das Land von %(name)s ist kein zweistelliger Code (z.B. CH).",
                              number=ps.number, name=full_name(p))) from None
        creditor = pain001.Party(full_name(p), pain001.normalize_iban(e["iban"]), p.get("street", ""),
                                 p.get("house_no", ""), p.get("postcode", ""), p.get("city", ""), country)
        period = ps.record["period"]
        transfers.append(pain001.Transfer(ps.number, ps.payout, creditor, _("Lohn %(number)s %(from)s–%(to)s",
                                          number=ps.number, **{"from": C._fmt(period["from"]), "to": C._fmt(period["to"])})))
    if not transfers:
        raise UserError(_("Keine gebuchten Lohnabrechnungen mit IBAN zur Zahlung offen."))
    cfg = ctx.settings
    xml = pain001.build(pain001.PaymentFile(pain001.debtor(cfg, debtor_iban), day, cfg.get("currency", "CHF"), transfers))
    return Response(xml, media_type="application/xml",
                    headers={"Content-Disposition": f"attachment; filename=loehne-{day.isoformat()}.xml"})


@router.post("/social-payments", status_code=201, response_model=IdMessage)
def social_payment(body: SocialIn, ctx: Ctx = Depends(require("employment.write"))):
    """A bill of the Ausgleichskasse, the accident insurer, the pension fund or the tax office paid."""
    with ctx.write(f"Sozialversicherung bezahlt ({body.target[:20]})"):
        txn = C.social_payment(ctx.ledger, target=body.target, amount=body.amount, date=body.date or dt.date.today(),
                               money_account=body.money, user=ctx.user["username"], text=body.text)
    return {"id": txn, "message": _("Zahlung als Beleg %(txn)s gebucht.", txn=txn)}


@router.get("/payslips/{number}", response_model=PayslipView)
def payslip_get(number: str, ctx: Ctx = Depends(user_dep)):
    ps = _visible_payslip(ctx, number)
    rec = ps.record
    e = C.employment(ctx.repo, rec["employment"]) if ctx.repo.has_data(f"{C.DIR}/{rec['employment']}.yaml") else {}
    out = {"number": ps.number, "employment": rec["employment"], "person": rec["person"],
           "person_name": C.person_name(ctx.repo, ctx.members, rec["person"]), "function": e.get("function", ""),
           "period_from": rec["period"]["from"], "period_to": rec["period"]["to"], "date": rec["date"],
           "status": ps.status, "status_label": _(ps.status), "lines": _lines(rec.get("lines") or []),
           "result": _result(rec.get("result") or {}), "rates": {k: str(v or "") for k, v in (rec.get("rates_used") or {}).items()},
           "warnings": _warnings(rec.get("warnings") or []),
           "year_to_date": {k: S.money(C.D(v)) for k, v in (rec.get("year_to_date") or {}).items()},
           "replaces": rec.get("replaces"), "corrects": rec.get("corrects"), "txn_id": ps.txn_id or None,
           "payment_id": ps.payment_id or None, "archived": bool(A.original(ctx.repo, ps.number)),
           "own": _own(ctx, rec["person"])}
    write = ctx.can("employment.write")
    return {"payslip": out, "money_accounts": [S.account(a) for a in ctx.ledger.money_accounts()] if write else [],
            "can_write": write}


@router.get("/payslips/{number}/pdf", **file("application/pdf"))
def payslip_pdf(number: str, ctx: Ctx = Depends(user_dep)):
    ps = _visible_payslip(ctx, number)
    archived = A.original(ctx.repo, ps.number)
    if archived:
        return FileResponse(archived, filename=archived.name, content_disposition_type="inline")
    return Response(A.render(ctx.repo, ctx.members, ps.record), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={ps.number}.pdf"})


@router.post("/payslips/{number}/correct", status_code=201, response_model=IdMessage)
def payslip_correct(number: str, body: CorrectIn, ctx: Ctx = Depends(require("employment.write"))):
    _visible_payslip(ctx, number)
    with ctx.write(f"Lohnabrechnung {number} korrigiert"):
        ps = C.payslip(ctx.repo, ctx.ledger, number)   # again inside the lock
        d = C.correct(ctx.repo, ctx.ledger, ps, reason=body.reason, user=ctx.user["username"])
    return {"id": d["id"], "message": _("Korrekturentwurf zu %(number)s erstellt.", number=number)}


# ---------------------------------------------------------------- the year
def _year_row(r: dict) -> dict:
    g = lambda k: r.get(k, Decimal(0))  # noqa: E731
    return {"person": r.get("person", ""), "name": r.get("name", ""), "ahv_number": r.get("ahv_number", ""),
            "birthdate": r.get("birthdate", ""), "period_from": S.date(r.get("from")), "period_to": S.date(r.get("to")),
            "payslips": int(r.get("payslips", 0)), "gross": S.money(g("gross")), "ahv_wage": S.money(g("ahv_total")),
            "alv_wage": S.money(g("alv_wage")), "uvg_wage": S.money(g("uvg_wage")),
            "employee": S.money(g("ee_ahv") + g("ee_alv") + g("ee_nbu") + g("ee_bvg")),
            "employer": S.money(sum((v for k, v in r.items() if k.startswith("er_") and isinstance(v, Decimal)), Decimal(0))),
            "withholding": S.money(g("ee_withholding")), "expenses": S.money(g("expenses")), "payout": S.money(g("payout")),
            "small": bool(r.get("small"))}


def _years(ctx: Ctx) -> list[int]:
    found = {ps.year for ps in C.payslips(ctx.repo, ctx.ledger)} | {dt.date.today().year}
    return sorted(found, reverse=True)


@router.get("/year/{year}", response_model=YearView)
def year_view(year: int, ctx: Ctx = Depends(require("employment.read"))):
    summ = C.summary(ctx.repo, ctx.ledger, ctx.members, year)
    declared, small = C.declaration(summ)
    by_person = {r["person"]: r for r in summ["people"]}
    submitted = [e for e in events.query(ctx.repo, "employment-declaration") if e.get("year") == year]
    certs = []
    paid_for = {ps.record["employment"] for ps in C.year_payslips(ctx.repo, ctx.ledger, year)}
    for e in C.employments(ctx.repo):
        if e["id"] in paid_for:
            certs.append({"employment": e["id"], "person_name": C.person_name(ctx.repo, ctx.members, e["person"]),
                          "function": e.get("function", "")})
    return {"year": year, "people": [_year_row(r) for r in summ["people"]],
            "total": _year_row({**summ["total"], "name": _("Total"), "payslips": sum(r["payslips"] for r in summ["people"])}),
            "declared": [_year_row(by_person[r["person"]]) for r in declared],
            "small": [_year_row(by_person[r["person"]]) for r in small],
            "declaration_submitted": submitted[-1].get("ts") if submitted else None, "certificates": certs,
            "years": _years(ctx), "office": C.settings(ctx).compensation_office}


@router.get("/year/{year}/declaration/csv", **file("text/csv"))
def declaration_csv(year: int, ctx: Ctx = Depends(require("employment.read"))):
    declared, small = C.declaration(C.summary(ctx.repo, ctx.ledger, ctx.members, year))
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow([_("AHV-Nr."), _("Name"), _("Geburtsdatum"), _("von"), _("bis"), _("AHV-Lohn"), _("ALV-Lohn"),
                _("Quellensteuer"), _("gemeldet")])
    for rows, flag in ((declared, _("ja")), (small, _("nein (geringfügig)"))):
        for r in rows:
            w.writerow([csv_cell(x) for x in (r["ahv_number"], r["name"], r["birthdate"], S.date(r["from"]) or "",
                                              S.date(r["to"]) or "", S.money(r["ahv_wage"]), S.money(r["alv_wage"]),
                                              S.money(r["withholding"]), flag)])
    return Response(out.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=lohnmeldung-{year}.csv"})


@router.get("/year/{year}/declaration/pdf", **file("application/pdf"))
def declaration_pdf(year: int, ctx: Ctx = Depends(require("employment.read"))):
    declared, small = C.declaration(C.summary(ctx.repo, ctx.ledger, ctx.members, year))
    data = documents.declaration(ctx.settings, year, declared, small, C.settings(ctx).compensation_office)
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f"inline; filename=lohnmeldung-{year}.pdf"})


@router.post("/year/{year}/declaration", response_model=MessageOut)
def declaration_submitted(year: int, ctx: Ctx = Depends(require("employment.write"))):
    """Mark the wage declaration of a year as submitted to the Ausgleichskasse (event)."""
    with ctx.write(f"Lohnmeldung {year} eingereicht"):
        events.append(ctx.repo, "employment-declaration", ctx.user["username"], year=year)
    return {"message": _("Lohnmeldung %(year)s als eingereicht vermerkt.", year=year)}


# ---------------------------------------------------------------- one employment
@router.post("", status_code=201, response_model=Created)
def create(body: EmploymentIn, ctx: Ctx = Depends(require("employment.write"))):
    data = body.model_dump()
    with ctx.write("Anstellung erfasst") as repo:
        pid = data["person"]
        if body.new_person is not None:
            pid = C.save_person(ctx.repo, body.new_person.model_dump())["id"]
        elif not C.is_member(pid) and not C.person_file(ctx.repo, pid):
            raise HTTPException(404, _("Person %(id)s nicht gefunden", id=pid[:20] or "–"))
        rec = C.create(ctx.repo, ctx.members, {"person": pid, **_fields(data)}, user=ctx.user["username"])
        repo.pending_message = f"Anstellung {rec['id']} erfasst ({pid}) [{ctx.user['username']}]"
    return {"id": rec["id"], "person": pid, "message": _("Anstellung %(id)s erfasst.", id=rec["id"])}


@router.get("/{employment_id}", response_model=EmploymentView)
def detail(employment_id: str, year: int = 0, ctx: Ctx = Depends(require("employment.read"))):
    e = _employment_or_404(ctx, employment_id)
    year = year or dt.date.today().year
    names = _names(ctx, [e["person"]])
    p = C.person(ctx.repo, ctx.members, e["person"]) or {}
    birth = parse_date(p.get("birthdate"))
    keys = []
    if not birth:
        keys.append("no_birthdate")
    if not e.get("ahv_number"):
        keys.append("no_ahv_number")
    if not pain001.iban_ok(str(e.get("iban") or "")):
        keys.append("no_iban")
    expected = C.expected_yearly(e, year)
    return {"employment": _employment_out(e), "person": _person_out(ctx.repo, ctx.members, e["person"]),
            "payslips": [_payslip_row(ps, names, {e["id"]: e.get("function", "")})
                         for ps in C.payslips(ctx.repo, ctx.ledger, employment_id=e["id"])],
            "drafts": [_draft_row(ctx, d, names) for d in C.drafts(ctx.repo, e["id"])],
            "entries": [{"id": x["id"], "date": x["date"], "units": str(x.get("units", "")), "text": x.get("text", "")}
                        for x in C.entries(ctx.repo, e["id"], year)],
            "entries_year": year, "warnings": _warnings(keys),
            "expected_yearly": S.money(expected) if expected is not None else None,
            "reference_age": S.date(C.reference_age(birth)) if birth else None,
            "pay_types": {k: _(v) for k, v in C.PAY_TYPES.items()}, "projects": P.active(ctx.settings)}


@router.put("/{employment_id}", response_model=Updated)
def update(employment_id: str, body: EmploymentIn, ctx: Ctx = Depends(require("employment.write"))):
    _employment_or_404(ctx, employment_id)
    data = body.model_dump(exclude_unset=True)
    data.pop("person", None)
    data.pop("new_person", None)
    with ctx.write(f"Anstellung {employment_id} geändert"):
        __, changed = C.update(ctx.repo, employment_id, _fields(data), user=ctx.user["username"])
    return {"message": _("Gespeichert (%(fields)s).", fields=", ".join(changed)) if changed else _("Keine Änderungen."),
            "changed": changed, "inform": bool(set(changed) & C.INFORM_FIELDS)}


@router.post("/{employment_id}/contributions-request", response_model=MessageOut)
def contributions_request(employment_id: str, body: ContributionsIn, ctx: Ctx = Depends(require("employment.write"))):
    _employment_or_404(ctx, employment_id)
    with ctx.write(f"Anstellung {employment_id}: Beiträge verlangt"):
        C.request_contributions(ctx.repo, employment_id, body.on, user=ctx.user["username"])
    return {"message": _("Vermerkt: ab %(date)s werden Beiträge abgerechnet.", date=C._fmt(body.on))}


@router.get("/{employment_id}/entries", response_model=EntriesView)
def entries_list(employment_id: str, year: int = 0, ctx: Ctx = Depends(require("employment.read"))):
    e = _employment_or_404(ctx, employment_id)
    year = year or dt.date.today().year
    return {"year": year, "entries": [{"id": x["id"], "date": x["date"], "units": str(x.get("units", "")),
                                       "text": x.get("text", "")} for x in C.entries(ctx.repo, e["id"], year)]}


@router.post("/{employment_id}/entries", status_code=201, response_model=MessageOut)
def entry_add(employment_id: str, body: EntryIn, ctx: Ctx = Depends(require("employment.write"))):
    _employment_or_404(ctx, employment_id)
    with ctx.write(f"Anstellung {employment_id}: Eintrag erfasst"):
        C.add_entry(ctx.repo, employment_id, date=body.date, units=body.units, text=body.text, user=ctx.user["username"])
    return {"message": _("Eintrag erfasst.")}


@router.delete("/{employment_id}/entries/{year}/{entry_id}", response_model=MessageOut)
def entry_remove(employment_id: str, year: int, entry_id: str, ctx: Ctx = Depends(require("employment.write"))):
    _employment_or_404(ctx, employment_id)
    with ctx.write(f"Anstellung {employment_id}: Eintrag entfernt"):
        C.remove_entry(ctx.repo, employment_id, year, entry_id)
    return {"message": _("Eintrag entfernt.")}


def _certificate_visible(ctx: Ctx, employment_id: str) -> dict:
    try:
        e = C.employment(ctx.repo, employment_id)
    except UserError:
        raise HTTPException(404) from None
    if not ctx.can("employment.read") and not _own(ctx, e["person"]):
        raise HTTPException(404)
    return e


@router.get("/{employment_id}/certificate/{year}", response_model=CertificateOut)
def certificate(employment_id: str, year: int, ctx: Ctx = Depends(user_dep)):
    e = _certificate_visible(ctx, employment_id)
    data = C.certificate(ctx.repo, ctx.ledger, ctx.members, e, year)
    h = data["H"]
    return {"employment": e["id"], "person": e["person"], "person_name": h["name"], "year": year,
            "payslips": data["payslips"], "ahv_number": data["C"]["ahv_number"], "birthdate": data["C"]["birthdate"],
            "period_from": data["E"]["from"], "period_to": data["E"]["to"], "transport_free": data["F"],
            "canteen": data["G"], "address": [x for x in (h["name"], h["street"], h["city"]) if x], "signer": data["I"],
            "fields": data["fields"], "remarks": data["remarks"], "copy_canton": data["copy_canton"]}


@router.get("/{employment_id}/certificate/{year}/pdf", **file("application/pdf"))
def certificate_pdf(employment_id: str, year: int, ctx: Ctx = Depends(user_dep)):
    e = _certificate_visible(ctx, employment_id)
    data = C.certificate(ctx.repo, ctx.ledger, ctx.members, e, year)
    pdf_bytes = documents.certificate(ctx.settings, data, C.person(ctx.repo, ctx.members, e["person"]))
    return Response(pdf_bytes, media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename=lohnausweis-{year}-{e['id']}.pdf"})
