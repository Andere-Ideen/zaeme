"""Employment and pay (Anstellungen & Löhne): a small payroll for associations that pay a few people.

The data (YAML record files, read and written with
``DataRepo.read_data`` / ``write_data``)::

    settings.yaml                              employment: (``Settings`` below)
    employment/people/P0001.yaml               an external employee (not a member)
    employment/E0001.yaml                      one employment of one person (a member M… or a P…)
    employment/entries/2027/E0001.yaml         hours and events of a calendar year
    employment/drafts/<random id>.yaml         a payslip not booked yet: no number
    employment/payslips/2027/L2027-0001.yaml   a booked payslip (the voucher): lines, rates used, result
    employment/rates/2027.yaml                 rates and limits of the year (``rates.py``)
    documents/2027/employment/L2027-0001.pdf   the payslip as issued (worker job ``employment-archive``)

Payroll runs per **calendar year** (social insurance and tax do): a payslip belongs to the year
of its date, the day the wage is paid. The computation (``compute``) is a pure function of the
lines, the person's situation and the year's rates, in ``Decimal`` only; every contribution is
rounded to 5 Rappen. Its rules (the sources of the rates are in ``rates.py``):

* AHV/IV/EO and ALV from 1 January after the 17th birthday; from the month after the reference
  age no ALV, and the allowance (CHF 1'400 a month, at most 16'800 a year) counted year to date,
  unless the employee waives it.
* Small wages (Art. 34d AHVV): outside the culture list (choirs, orchestras, theatre …), a wage of
  at most CHF 2'500 a year at this association pays no contributions, unless the employee asks for
  them or more is expected. The payslip that takes the year above it makes the whole year liable
  and catches up the contributions of the earlier ones. Never together with the allowance.
* ALV up to its ceiling (pro rata per month), FAK and the Kasse's administration costs from the
  employer, BU and NBU (NBU from 8 hours a week) on the gross up to the UVG maximum, BVG as fixed
  amounts from the pension fund, and 5% withholding tax in the simplified procedure (BGSA).

The ledger is the source of truth for a payslip's status (``entwurf`` / ``gebucht`` / ``bezahlt`` /
``storniert``): booking it books ``kind: employment-wage`` (wage and social insurance against what
is owed to the person, ``Liabilities:2000-…:<person>``), paying it ``kind: employment-payment``,
both with ``payslip`` and ``employment`` meta (and ``member`` or ``person``) and never ``document``
meta: the finance voucher route would hand every ``finance.read`` login the breakdown. A booked
payslip is never edited: it is corrected by reversal and a new draft (not paid yet) or by a
correction payslip (paid). Nothing is ever deleted before the retention period (Art. 958f OR).
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
import secrets
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, Field
from stdnum.ch import ssn

from ...core import events, i18n, pain001, projects
from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.ledger import Ledger, LedgerError
from ...core.members import add_months, full_name, valid_email
from ...core.repo import DataRepo
from ...core.util import parse_date, to_money
from . import rates as R

DIR = "employment"
PEOPLE = "employment/people"
DRAFTS = "employment/drafts"
PAYSLIPS = "employment/payslips"
ENTRIES = "employment/entries"
EMPLOYMENT_ID = re.compile(r"E\d{4,6}")
PERSON_ID = re.compile(r"P\d{4,6}")
MEMBER_ID = re.compile(r"M\d{4,6}")
DRAFT_ID = re.compile(r"[0-9a-f]{8,16}")
NUMBER = re.compile(r"L(\d{4})-(\d{4,6})")
ZERO = Decimal("0.00")
CENT = Decimal("0.01")
FIVE = Decimal("0.05")
TEXT_MAX = 200
NOTE_MAX = 2000
MAX_AMOUNT = Decimal("1000000.00")
LINES_MAX = 60
RETENTION_YEARS = 10      # Art. 958f OR: vouchers, 10 years after the end of the calendar year

PAY_TYPES = {"hourly": N_("pro Stunde"), "monthly": N_("pro Monat"), "per_event": N_("pro Einsatz"),
             "allowance": N_("Pauschale pro Jahr")}
EMPLOYER_KINDS = {"culture": N_("Kultur (Chor, Orchester, Theater, Tanz, Museum …)"), "sport": N_("Sport"),
                  "other": N_("anderer Verein")}
PROCEDURES = {"ordinary": N_("ordentliches Verfahren"), "simplified": N_("vereinfachtes Verfahren (BGSA)")}
# line type -> (label, default field of the Lohnausweis, counts as wage)
LINE_TYPES = {
    "wage": (N_("Lohn"), "1", True),
    "holiday": (N_("Ferienentschädigung"), "1", True),
    "board_fee": (N_("Sitzungsgeld, Vorstandshonorar"), "6", True),
    "irregular": (N_("Unregelmässige Leistung"), "3", True),
    "other": (N_("Andere Leistung"), "7", True),
    "expense": (N_("Spesen"), "13.1.1", False),
    "withholding": (N_("Quellensteuer"), "12", False),
}
WAGE_TYPES = {k for k, (__, ___, wage) in LINE_TYPES.items() if wage}
FIELDS_FOR = {"wage": ("1",), "holiday": ("1",), "board_fee": ("6", "7"), "irregular": ("3",), "other": ("7", "1"),
              "expense": ("13.1.1", "13.1.2", "13.2.1", "13.2.2", "13.2.3"), "withholding": ("12",)}

# payslip status keys (German, translated for display; also the CSS classes s-…)
DRAFT, BOOKED, PAID, CANCELLED = "entwurf", "gebucht", "bezahlt", "storniert"
STATUSES = [N_("entwurf"), N_("gebucht"), N_("bezahlt"), N_("storniert")]
WAGE, PAYMENT, SOCIAL = "employment-wage", "employment-payment", "employment-social"

# warnings: key -> (level, text); stable keys, translated for display
WARNINGS = {
    "small_wage": ("info", N_("Geringfügiger Lohn (Art. 34d AHVV): keine Beiträge, ausser du verlangst sie.")),
    "small_wage_crossed": ("error", N_("Der Lohn dieses Jahres liegt jetzt über der Grenze für geringfügige Löhne: "
                                       "das ganze Jahr ist beitragspflichtig, die Beiträge der früheren Abrechnungen "
                                       "werden nachbezahlt. Ob der Anteil der Person für frühere Monate noch abgezogen "
                                       "werden darf, entscheidet die Ausgleichskasse.")),
    "small_wage_back": ("warn", N_("Der Lohn dieses Jahres liegt wieder bei oder unter der Grenze für geringfügige "
                                   "Löhne, nachdem schon Beiträge abgerechnet wurden. Die Abrechnung bleibt "
                                   "beitragspflichtig und meldet höchstens den Lohn des Jahres. Ob die Befreiung "
                                   "(Art. 34d AHVV) wieder gilt und Beiträge zurückkommen, entscheidet die "
                                   "Ausgleichskasse.")),
    "previous_year": ("info", N_("Die Periode liegt im Vorjahr: die Abrechnung zählt zum Jahr der Auszahlung "
                                 "(Lohnmeldung, Lohnausweis), und der Freibetrag ab Referenzalter gilt nur für die "
                                 "Monate dieses Jahres. Ob sie zum Vorjahr gehört, etwa als Korrektur eines dort "
                                 "gemeldeten Lohns, klärt die Ausgleichskasse.")),
    "culture_no_exemption": ("info", N_("Kulturverein (Art. 34d Abs. 2 AHVV): Beiträge sind ab dem ersten Franken "
                                        "geschuldet, die Grenze für geringfügige Löhne gilt nicht.")),
    "simplified_limit_person": ("error", N_("Vereinfachtes Verfahren: der Lohn dieser Person liegt über der Grenze. "
                                            "Das vereinfachte Verfahren endet; bitte mit der Ausgleichskasse klären.")),
    "simplified_limit_total": ("error", N_("Vereinfachtes Verfahren: die Lohnsumme des Vereins liegt über der Grenze. "
                                           "Das vereinfachte Verfahren endet; bitte mit der Ausgleichskasse klären.")),
    "bvg_threshold": ("warn", N_("Der erwartete Jahreslohn liegt über der BVG-Eintrittsschwelle: die Person muss bei "
                                 "einer Pensionskasse versichert werden (Beträge der Kasse unter «BVG» eintragen).")),
    "sport_uvg_limit": ("warn", N_("Sportverein: der Lohn liegt über der UVG-Grenze für Sportler/innen und "
                                   "Trainer/innen; damit sind alle obligatorisch gegen Unfall versichert.")),
    "no_accident_insurer": ("warn", N_("Kein Unfallversicherer in den Einstellungen: jede angestellte Person ist "
                                       "obligatorisch versichert (UVG). Ohne Police zahlt nach einem Unfall die "
                                       "Ersatzkasse UVG und verlangt eine Ersatzprämie.")),
    "uvg_all_small": ("info", N_("Bei geringfügigen Löhnen müssen keine UVG-Prämien erhoben werden; versichert ist "
                                 "die Person trotzdem (Merkblatt 2.04).")),
    "fak_claim": ("info", N_("Der Lohn erreicht die Schwelle für Familienzulagen: die Person hat vielleicht Anspruch "
                             "darauf (bei der Familienausgleichskasse anmelden).")),
    "withholding_ordinary": ("warn", N_("Quellensteuer: Tarif und Abrechnung beim Kanton; den Abzug als Zeile "
                                        "«Quellensteuer» erfassen. Der Verein haftet dafür.")),
    "no_ahv_number": ("warn", N_("Die AHV-Nummer fehlt (für die Lohnmeldung und den Lohnausweis).")),
    "no_birthdate": ("error", N_("Das Geburtsdatum fehlt: ohne es lassen sich die Altersregeln nicht anwenden. "
                                 "Die Abrechnung kann so nicht gebucht werden.")),
    "informed_late": ("warn", N_("Art. 330b OR: die schriftlichen Angaben zur Anstellung sind innert eines Monats "
                                 "nach Beginn fällig (Feld «Informiert am»).")),
    "rates_missing": ("warn", N_("Es fehlen Sätze der Ausgleichskasse oder des Unfallversicherers (Einstellungen "
                                 "→ Sätze des Jahres); sie sind mit 0 gerechnet.")),
    "rates_copied": ("warn", N_("Für dieses Jahr gibt es keine mitgelieferten Sätze: es gelten die des Vorjahres. "
                                "Prüfe die Werte mit den neuen Merkblättern.")),
    "no_iban": ("warn", N_("Für die Auszahlung fehlt die IBAN der Anstellung.")),
    "young": ("info", N_("Bis zum 31. Dezember nach dem 17. Geburtstag: keine AHV- und ALV-Beiträge; gegen Unfall "
                         "versichert ist die Person trotzdem.")),
    "pensioner": ("info", N_("Ab Referenzalter: keine ALV, und der Freibetrag gilt, ausser die Person verzichtet "
                             "darauf.")),
    "negative_payout": ("warn", N_("Die Auszahlung ist negativ: die Person schuldet dem Verein den Betrag "
                                   "(Rückzahlung als Zahlung erfassen).")),
}
BLOCKING = {"no_birthdate"}


class EmploymentError(UserError):
    pass


class Settings(BaseModel):
    """The ``employment:`` namespace of ``settings.yaml``."""

    procedure: Literal["ordinary", "simplified"] = "ordinary"
    employer_kind: Literal["culture", "sport", "other"] = "other"
    compensation_office: str = Field("", max_length=TEXT_MAX)
    office_member_number: str = Field("", max_length=60)
    canton: str = Field("", max_length=2)
    family_fund: str = Field("", max_length=TEXT_MAX)
    accident_insurer: str = Field("", max_length=TEXT_MAX)
    pension_fund: str = Field("", max_length=TEXT_MAX)
    signer: str = Field("", max_length=TEXT_MAX)                    # Lohnausweis field I
    expense_regulation: str = Field("", max_length=TEXT_MAX)        # Lohnausweis field 15
    wage_account: str = Field("", max_length=TEXT_MAX)              # "": the chart's 5000
    nbu_employer: bool = False                                      # the association pays the NBU premium


def settings(repo_or_ctx) -> Settings:
    raw = repo_or_ctx.settings.get("employment") or {}
    try:
        return Settings.model_validate(raw)
    except ValueError as exc:
        raise EmploymentError(_("Die Einstellungen des Moduls %(module)s sind ungültig: %(problem)s",
                                module=_("Anstellungen & Löhne"), problem=str(exc)[:300])) from None


# ---------------------------------------------------------------- small helpers

def r05(value: Decimal) -> Decimal:
    """Rounded to 5 Rappen (half up, symmetric for negative amounts)."""
    return ((Decimal(value) / FIVE).quantize(Decimal(1), rounding=ROUND_HALF_UP) * FIVE).quantize(CENT)


def percent(base: Decimal, rate: Decimal) -> Decimal:
    return r05(Decimal(base) * Decimal(rate) / 100)


def money(value) -> str:
    return f"{Decimal(value or 0).quantize(CENT):.2f}"


def D(value) -> Decimal:
    try:
        return Decimal(str(value if value not in (None, "") else "0")).quantize(CENT)
    except InvalidOperation:
        return ZERO


def _decimal(value, label: str, *, low=Decimal(0), high=Decimal(100000)) -> Decimal | None:
    text = str("" if value is None else value).strip().replace("'", "").replace(",", ".")
    if not text:
        return None
    try:
        d = Decimal(text)
    except InvalidOperation:
        raise EmploymentError(_("Ungültiger Wert für %(field)s: %(value)s", field=label, value=text[:20])) from None
    if not d.is_finite() or d < low or d > high:
        raise EmploymentError(_("Ungültiger Wert für %(field)s: %(value)s", field=label, value=text[:20]))
    return d


def month_start(day: dt.date) -> dt.date:
    return day.replace(day=1)


def month_end(day: dt.date) -> dt.date:
    return day.replace(day=calendar.monthrange(day.year, day.month)[1])


def months_between(start: dt.date, end: dt.date) -> int:
    """The calendar months a period touches (at least 1)."""
    return max(1, (end.year - start.year) * 12 + end.month - start.month + 1)


def reference_age(birth: dt.date) -> dt.date:
    """The day the person reaches the AHV reference age, 65 (the birthday; 28 February for 29 February).
    Women born 1960 or earlier reached it at 64 and the cohorts 1961-1963 between (AHV 21): the
    employment's ``reference_age_from`` corrects it."""
    try:
        return birth.replace(year=birth.year + 65)
    except ValueError:
        return birth.replace(year=birth.year + 65, day=28)


def pension_start(birth: dt.date | None, reference: dt.date | None = None) -> dt.date | None:
    """The first day of the month after reaching the reference age."""
    day = reference or (reference_age(birth) if birth else None)
    return month_end(day) + dt.timedelta(days=1) if day else None


def is_member(person_id: str) -> bool:
    return bool(MEMBER_ID.fullmatch(person_id or ""))


def ahv_number(value: str) -> str:
    """The AHV number as 756.1234.5678.97, or a user error."""
    raw = re.sub(r"[\s.]", "", value or "")
    if not raw:
        return ""
    if not ssn.is_valid(raw):
        raise EmploymentError(_("Ungültige AHV-Nummer (756.xxxx.xxxx.xx)"))
    return ssn.format(raw)


def warning(key: str) -> dict:
    level, text = WARNINGS[key]
    return {"key": key, "level": level, "text": _(text)}


# ---------------------------------------------------------------- people (external employees)

PERSON_FIELDS = ("first_name", "last_name", "street", "house_no", "postcode", "city", "country", "birthdate",
                 "email", "language", "iban")


def people(repo: DataRepo) -> list[dict]:
    out = [d for p in repo.data_files(PEOPLE, pattern="P*")
           if PERSON_ID.fullmatch(p.stem) and isinstance(d := repo.read_data(PEOPLE, p.name, numbers=False), dict)]
    return sorted(out, key=lambda d: (full_name(d).lower(), d.get("id", "")))


def person_file(repo: DataRepo, person_id: str) -> dict | None:
    if not PERSON_ID.fullmatch(person_id or ""):
        return None
    d = repo.read_data(PEOPLE, f"{person_id}.yaml", numbers=False)
    return d if isinstance(d, dict) else None


def person(repo: DataRepo, members, person_id: str) -> dict | None:
    """A member's file for ``M…``, the external person's for ``P…``."""
    return members.get(person_id) if is_member(person_id) else person_file(repo, person_id)


def _clean_person(data: dict) -> dict:
    out = {}
    for key in PERSON_FIELDS:
        if key not in data:
            continue
        value = data[key]
        if value is not None and not isinstance(value, str):
            raise EmploymentError(_("Ungültiger Wert im Feld %(field)s", field=key))
        value = (value or "").strip()
        if len(value) > TEXT_MAX:
            raise EmploymentError(_("Feld %(field)s ist zu lang", field=key))
        if key == "email" and value and not valid_email(value):
            raise EmploymentError(_("Ungültige E-Mail-Adresse"))
        if key == "country" and value:
            value = value.upper()
            if not re.fullmatch(r"[A-Z]{2}", value):
                raise EmploymentError(_("Land bitte als zweistelligen Code angeben (z.B. CH, DE, FR)"))
        if key == "birthdate" and value:
            day = parse_date(value)
            if not day or day > dt.date.today() or day.year < 1900:
                raise EmploymentError(_("Ungültiges Geburtsdatum"))
            value = day.isoformat()
        if key == "language":
            value = i18n.normalize(value) or ""
        if key == "iban" and value:
            value = pain001.format_iban(pain001.normalize_iban(value))
        out[key] = value
    return out


def save_person(repo: DataRepo, data: dict, person_id: str | None = None) -> dict:
    """Create (``person_id`` None) or change an external person (inside ``repo.write``)."""
    if person_id:
        rec = person_file(repo, person_id)
        if rec is None:
            raise EmploymentError(_("Person %(id)s nicht gefunden", id=person_id[:20]))
    else:
        nums = [int(p.stem[1:]) for p in repo.data_files(PEOPLE, pattern="P*") if PERSON_ID.fullmatch(p.stem)]
        rec = {"id": f"P{(max(nums) + 1) if nums else 1:04d}",
               "created": dt.datetime.now().isoformat(timespec="seconds")}
    rec.update(_clean_person(data))
    if not rec.get("last_name"):
        raise EmploymentError(_("Der Nachname fehlt."))
    repo.write_data(f"{PEOPLE}/{rec['id']}.yaml", rec)
    return rec


# ---------------------------------------------------------------- employments

def _employment_path(employment_id: str) -> str:
    if not EMPLOYMENT_ID.fullmatch(employment_id or ""):
        raise EmploymentError(_("Anstellung %(id)s nicht gefunden", id=str(employment_id)[:20]))
    return f"{DIR}/{employment_id}.yaml"


def employments(repo: DataRepo, person_id: str | None = None) -> list[dict]:
    out = [d for p in repo.data_files(DIR, pattern="E*")
           if EMPLOYMENT_ID.fullmatch(p.stem) and isinstance(d := repo.read_data(DIR, p.name, numbers=False), dict)]
    return [e for e in sorted(out, key=lambda e: e.get("id", "")) if person_id is None or e.get("person") == person_id]


def employment(repo: DataRepo, employment_id: str) -> dict:
    rec = repo.read_data(_employment_path(employment_id), numbers=False)
    if not isinstance(rec, dict):
        raise EmploymentError(_("Anstellung %(id)s nicht gefunden", id=employment_id))
    return rec


def active(e: dict, start: dt.date, end: dt.date) -> bool:
    """Is the employment running at some day between ``start`` and ``end``?"""
    begin, stop = parse_date(e.get("start")), parse_date(e.get("end"))
    return bool(begin) and begin <= end and (stop is None or stop >= start)


EDITABLE = ("function", "start", "end", "pay", "hours_per_week", "expected_units", "ahv_number", "reference_age_from",
            "waives_allowance", "withholding", "iban", "bvg", "project", "form11", "informed_on", "notes")
# the fields the written information of Art. 330b OR covers: a change asks for a new letter
INFORM_FIELDS = {"function", "start", "end", "pay", "hours_per_week"}


def _clean_employment(repo: DataRepo, data: dict, current: dict) -> dict:
    out = {}
    if "function" in data:
        text = " ".join(str(data.get("function") or "").split())
        if not text:
            raise EmploymentError(_("Bitte die Funktion angeben (z.B. Dirigent/in)."))
        if len(text) > TEXT_MAX:
            raise EmploymentError(_("Text zu lang (max. %(n)s Zeichen)", n=TEXT_MAX))
        out["function"] = text
    for key in ("start", "end", "reference_age_from", "informed_on"):
        if key in data:
            raw = data.get(key)
            day = parse_date(raw) if raw else None
            if raw and not day:
                raise EmploymentError(_("Ungültiges Datum: %(value)s", value=str(raw)[:20]))
            out[key] = day.isoformat() if day else None
    if "pay" in data:
        pay = data.get("pay") or {}
        kind = pay.get("type")
        if kind not in PAY_TYPES:
            raise EmploymentError(_("Bitte die Lohnart wählen."))
        rate = to_money(pay.get("rate") or "0")
        if rate <= 0 or rate > MAX_AMOUNT:
            raise EmploymentError(_("Der Ansatz muss grösser als 0 sein."))
        holiday = _decimal(pay.get("holiday_pct"), _("Ferienentschädigung"), high=Decimal(25)) if kind == "hourly" else None
        out["pay"] = {"type": kind, "rate": money(rate), "holiday_pct": f"{holiday}" if holiday else None}
    if "hours_per_week" in data:
        hours = _decimal(data.get("hours_per_week"), _("Stunden pro Woche"), high=Decimal(80))
        out["hours_per_week"] = f"{hours}" if hours is not None else None
    if "expected_units" in data:
        units = _decimal(data.get("expected_units"), _("Erwartete Einheiten pro Jahr"), high=Decimal(10000))
        out["expected_units"] = f"{units}" if units is not None else None
    if "ahv_number" in data:
        out["ahv_number"] = ahv_number(str(data.get("ahv_number") or ""))
    for key in ("waives_allowance", "withholding"):
        if key in data:
            out[key] = bool(data.get(key))
    if "iban" in data:
        raw = str(data.get("iban") or "").strip()
        out["iban"] = pain001.format_iban(pain001.normalize_iban(raw)) if raw else ""
    if "bvg" in data:
        bvg = data.get("bvg") or {}
        ee, er = to_money(bvg.get("employee") or "0"), to_money(bvg.get("employer") or "0")
        if ee < 0 or er < 0 or ee > MAX_AMOUNT or er > MAX_AMOUNT:
            raise EmploymentError(_("Ungültiger Betrag"))
        out["bvg"] = {"employee": money(ee), "employer": money(er)} if ee or er else None
    if "project" in data:
        key = str(data.get("project") or "")
        projects.tags(repo.settings, key)   # checks the key
        out["project"] = key or None
    if "form11" in data:
        f11 = data.get("form11") or {}
        out["form11"] = {"transport_free": bool(f11.get("transport_free")), "canteen": bool(f11.get("canteen"))}
    if "notes" in data:
        notes = str(data.get("notes") or "").strip()
        if len(notes) > NOTE_MAX:
            raise EmploymentError(_("Text zu lang (max. %(n)s Zeichen)", n=NOTE_MAX))
        out["notes"] = notes
    merged = {**current, **out}
    start, end = parse_date(merged.get("start")), parse_date(merged.get("end"))
    if not start:
        raise EmploymentError(_("Bitte den Beginn der Anstellung angeben."))
    if end and end < start:
        raise EmploymentError(_("Das Ende liegt vor dem Beginn."))
    if not merged.get("pay"):
        raise EmploymentError(_("Bitte die Lohnart wählen."))
    return out


def create(repo: DataRepo, members, data: dict, *, user: str) -> dict:
    """A new employment (inside ``repo.write``). ``data["person"]``: ``M…`` or ``P…``."""
    pid = str(data.get("person") or "")
    if not person(repo, members, pid):
        raise EmploymentError(_("Person %(id)s nicht gefunden", id=pid[:20] or "–"))
    fields = _clean_employment(repo, {k: data[k] for k in EDITABLE if k in data}, {})
    if "function" not in fields:
        raise EmploymentError(_("Bitte die Funktion angeben (z.B. Dirigent/in)."))
    nums = [int(p.stem[1:]) for p in repo.data_files(DIR, pattern="E*") if EMPLOYMENT_ID.fullmatch(p.stem)]
    rec = {"id": f"E{(max(nums) + 1) if nums else 1:04d}", "person": pid, "function": "", "start": None, "end": None,
           "pay": None, "hours_per_week": None, "expected_units": None, "ahv_number": "", "reference_age_from": None,
           "waives_allowance": False, "withholding": False, "contributions_requested": None, "iban": "", "bvg": None,
           "project": None, "form11": {"transport_free": False, "canteen": False}, "informed_on": None, "notes": "",
           "created": dt.datetime.now().isoformat(timespec="seconds"), "created_by": user}
    rec.update(fields)
    if not rec["iban"]:
        p = person(repo, members, pid) or {}
        if p.get("iban") and pain001.iban_ok(str(p["iban"])):
            rec["iban"] = pain001.format_iban(pain001.normalize_iban(str(p["iban"])))
    repo.write_data(_employment_path(rec["id"]), rec)
    events.append(repo, "employment-started", user, employment=rec["id"], **_who(pid))
    return rec


def _who(pid: str) -> dict:
    return {"member": pid} if is_member(pid) else {"person": pid}


def update(repo: DataRepo, employment_id: str, data: dict, *, user: str) -> tuple[dict, list[str]]:
    """Change an employment; returns (record, changed field names). The person never changes."""
    rec = employment(repo, employment_id)
    fields = _clean_employment(repo, {k: data[k] for k in EDITABLE if k in data}, rec)
    changed = [k for k, v in fields.items() if rec.get(k) != v]
    if not changed:
        return rec, []
    if "waives_allowance" in changed and fields["waives_allowance"]:
        events.append(repo, "employment-allowance-waived", user, employment=employment_id, **_who(rec["person"]))
    rec.update(fields)
    repo.write_data(_employment_path(employment_id), rec)
    events.append(repo, "employment-changed", user, employment=employment_id, fields=sorted(changed),
                  **_who(rec["person"]))
    if "end" in changed and rec.get("end"):
        events.append(repo, "employment-ended", user, employment=employment_id, end=rec["end"], **_who(rec["person"]))
    return rec, changed


def request_contributions(repo: DataRepo, employment_id: str, on, *, user: str) -> dict:
    """The employee asks for contributions on a small wage (Merkblatt 2.04 Ziffer 3): from that day
    on no exemption. Cannot be undone; contributions once paid are not paid back."""
    rec = employment(repo, employment_id)
    day = parse_date(on)
    if not day:
        raise EmploymentError(_("Datum fehlt"))
    if rec.get("contributions_requested"):
        raise EmploymentError(_("Die Person hat die Beiträge schon am %(date)s verlangt.",
                                date=rec["contributions_requested"].get("on", "")))
    rec["contributions_requested"] = {"on": day.isoformat()}
    repo.write_data(_employment_path(employment_id), rec)
    events.append(repo, "employment-contributions-requested", user, employment=employment_id, on=day.isoformat(),
                  **_who(rec["person"]))
    return rec


def expected_yearly(e: dict, year: int) -> Decimal | None:
    """What the employment is expected to pay in a calendar year (for the small-wage and BVG rules)."""
    pay = e.get("pay") or {}
    rate = D(pay.get("rate"))
    units = e.get("expected_units")
    if units not in (None, ""):
        return (rate * Decimal(str(units))).quantize(CENT)
    if pay.get("type") == "allowance":
        return rate
    if pay.get("type") == "monthly":
        start, end = parse_date(e.get("start")), parse_date(e.get("end"))
        first = max(start, dt.date(year, 1, 1)) if start else dt.date(year, 1, 1)
        last = min(end, dt.date(year, 12, 31)) if end else dt.date(year, 12, 31)
        return (rate * months_between(first, last)).quantize(CENT) if first <= last else ZERO
    return None


# ---------------------------------------------------------------- entries (hours, events)

def _entries_path(year: int, employment_id: str) -> str:
    _employment_path(employment_id)
    return f"{ENTRIES}/{int(year)}/{employment_id}.yaml"


def entries(repo: DataRepo, employment_id: str, year: int) -> list[dict]:
    rec = repo.read_data(_entries_path(year, employment_id), numbers=False)
    items = (rec or {}).get("entries") if isinstance(rec, dict) else None
    return sorted([e for e in items or [] if isinstance(e, dict)], key=lambda e: (e.get("date", ""), e.get("id", "")))


def add_entry(repo: DataRepo, employment_id: str, *, date, units, text: str, user: str) -> dict:
    e = employment(repo, employment_id)
    day = parse_date(date)
    if not day:
        raise EmploymentError(_("Datum fehlt"))
    if not active(e, day, day):
        raise EmploymentError(_("An diesem Tag läuft die Anstellung nicht."))
    amount = _decimal(units, _("Stunden oder Einsätze"), high=Decimal(24 * 31))
    if not amount:
        raise EmploymentError(_("Bitte Stunden oder Einsätze angeben (grösser als 0)."))
    text = " ".join(str(text or "").split())
    if len(text) > TEXT_MAX:
        raise EmploymentError(_("Text zu lang (max. %(n)s Zeichen)", n=TEXT_MAX))
    items = entries(repo, employment_id, day.year)
    entry = {"id": secrets.token_hex(4), "date": day.isoformat(), "units": f"{amount}", "text": text, "by": user}
    repo.write_data(_entries_path(day.year, employment_id), {"employment": employment_id, "entries": items + [entry]})
    return entry


def remove_entry(repo: DataRepo, employment_id: str, year: int, entry_id: str) -> None:
    items = entries(repo, employment_id, year)
    left = [e for e in items if e.get("id") != entry_id]
    if len(left) == len(items):
        raise EmploymentError(_("Eintrag nicht gefunden"))
    repo.write_data(_entries_path(year, employment_id), {"employment": employment_id, "entries": left})


# ---------------------------------------------------------------- payslip files

@dataclass
class Payslip:
    number: str
    record: dict
    status: str
    txn_id: str = ""
    payment_id: str = ""

    @property
    def year(self) -> int:
        return int(self.number[1:5])

    @property
    def payout(self) -> Decimal:
        return D((self.record.get("result") or {}).get("payout"))

    @property
    def payable(self) -> bool:
        return self.status == BOOKED and self.payout > 0


def _payslip_path(number: str) -> str:
    m = NUMBER.fullmatch(number or "")
    if not m:
        raise EmploymentError(_("Lohnabrechnung %(number)s nicht gefunden", number=str(number)[:20]))
    return f"{PAYSLIPS}/{m.group(1)}/{number}.yaml"


def _payslip_files(repo: DataRepo, year: int | None = None) -> list[dict]:
    base = repo.file(PAYSLIPS)
    years = [str(year)] if year else sorted(p.name for p in base.iterdir() if p.is_dir() and p.name.isdigit()) \
        if base.is_dir() else []
    out = []
    for y in years:
        for p in repo.data_files(PAYSLIPS, y, pattern="L*"):
            if NUMBER.fullmatch(p.stem) and isinstance(rec := repo.read_data(PAYSLIPS, y, p.name, numbers=False), dict):
                out.append(rec)
    return out


def _bookings(ledger: Ledger) -> dict[str, dict[str, list]]:
    out: dict[str, dict[str, list]] = {}
    for t in ledger.transactions():
        if t.kind in (WAGE, PAYMENT) and t.meta.get("payslip"):
            out.setdefault(str(t.meta["payslip"]), {WAGE: [], PAYMENT: []})[t.kind].append(t)
    return out


def _status(rec: dict, booked: dict | None) -> Payslip:
    booked = booked or {WAGE: [], PAYMENT: []}
    wage = next(iter(booked[WAGE]), None)
    payment = next((t for t in booked[PAYMENT] if not t.reversed_by), None)
    payout = D((rec.get("result") or {}).get("payout"))
    if wage is None:
        status = DRAFT       # a file without its booking (hand-made, or the booking was rolled back)
    elif wage.reversed_by:
        status = CANCELLED
    elif payment is not None or payout == 0:
        status = PAID
    else:
        status = BOOKED
    return Payslip(rec["number"], rec, status, wage.id if wage else "", payment.id if payment else "")


def payslips(repo: DataRepo, ledger: Ledger, *, year: int | None = None, person_id: str | None = None,
             employment_id: str | None = None) -> list[Payslip]:
    """Booked payslips with their status from the ledger, newest first."""
    booked = _bookings(ledger)
    out = [_status(r, booked.get(r.get("number", ""))) for r in _payslip_files(repo, year)
           if r.get("number") and (person_id is None or r.get("person") == person_id)
           and (employment_id is None or r.get("employment") == employment_id)]
    return sorted(out, key=lambda p: p.number, reverse=True)


def payslip(repo: DataRepo, ledger: Ledger, number: str) -> Payslip:
    rec = repo.read_data(_payslip_path(number), numbers=False)
    if not isinstance(rec, dict):
        raise EmploymentError(_("Lohnabrechnung %(number)s nicht gefunden", number=number))
    return _status(rec, _bookings(ledger).get(number))


def next_number(repo: DataRepo, year: int) -> str:
    prefix = f"L{year}-"
    nums = [int(p.stem[len(prefix):]) for p in repo.data_files(PAYSLIPS, str(year), pattern="L*")
            if NUMBER.fullmatch(p.stem) and p.stem.startswith(prefix)]
    return f"{prefix}{(max(nums) + 1) if nums else 1:04d}"


# ---------------------------------------------------------------- drafts

def _draft_path(draft_id: str) -> str:
    if not DRAFT_ID.fullmatch(draft_id or ""):
        raise EmploymentError(_("Entwurf nicht gefunden"))
    return f"{DRAFTS}/{draft_id}.yaml"


def drafts(repo: DataRepo, employment_id: str | None = None) -> list[dict]:
    out = [d for p in repo.data_files(DRAFTS) if DRAFT_ID.fullmatch(p.stem)
           and isinstance(d := repo.read_data(DRAFTS, p.name, numbers=False), dict)]
    return sorted([d for d in out if employment_id is None or d.get("employment") == employment_id],
                  key=lambda d: (d.get("date", ""), d.get("employment", ""), d.get("id", "")))


def draft(repo: DataRepo, draft_id: str) -> dict:
    rec = repo.read_data(_draft_path(draft_id), numbers=False)
    if not isinstance(rec, dict):
        raise EmploymentError(_("Entwurf nicht gefunden"))
    return rec


def clean_lines(lines: list, *, correction: bool = False) -> list[dict]:
    if not isinstance(lines, list) or len(lines) > LINES_MAX:
        raise EmploymentError(_("Zu viele Zeilen (max. %(n)s)", n=LINES_MAX))
    out = []
    for raw in lines:
        if not isinstance(raw, dict):
            raise EmploymentError(_("Ungültige Zeile"))
        kind = raw.get("type")
        if kind not in LINE_TYPES:
            raise EmploymentError(_("Ungültige Zeilenart: %(type)s", type=str(kind)[:20]))
        text = " ".join(str(raw.get("text") or "").split()) or _(LINE_TYPES[kind][0])
        if len(text) > TEXT_MAX:
            raise EmploymentError(_("Text zu lang (max. %(n)s Zeichen)", n=TEXT_MAX))
        units = _decimal(raw.get("units"), _("Anzahl"), low=Decimal(-10000), high=Decimal(10000))
        rate = _decimal(raw.get("rate"), _("Ansatz"), low=Decimal(0), high=MAX_AMOUNT)
        if raw.get("amount") in (None, "") and units is not None and rate is not None:
            amount = (units * rate).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            amount = to_money(raw.get("amount") or "0")
        if abs(amount) > MAX_AMOUNT:
            raise EmploymentError(_("Betrag zu gross"))
        if amount < 0 and not correction and kind not in WAGE_TYPES | {"expense"}:
            raise EmploymentError(_("Ungültiger Betrag"))
        field11 = str(raw.get("field") or LINE_TYPES[kind][1])
        if field11 not in FIELDS_FOR[kind]:
            field11 = LINE_TYPES[kind][1]
        line = {"type": kind, "text": text, "amount": money(amount), "field": field11}
        if units is not None:
            line["units"] = f"{units}"
        if rate is not None:
            line["rate"] = money(rate)
        if raw.get("locked"):
            line["locked"] = True
        out.append(line)
    return out


def _period(start, end, day) -> tuple[dt.date, dt.date, dt.date]:
    first, last, pay_day = parse_date(start), parse_date(end), parse_date(day)
    if not first or not last:
        raise EmploymentError(_("Bitte die Periode angeben (von, bis)."))
    if last < first:
        raise EmploymentError(_("Das Ende liegt vor dem Beginn."))
    if not pay_day:
        raise EmploymentError(_("Bitte das Datum der Auszahlung angeben."))
    if first.year < pay_day.year - 1 or last > dt.date(pay_day.year, 12, 31) or (last - first).days > 366:
        raise EmploymentError(_("Die Periode muss im Jahr der Auszahlung oder im Vorjahr liegen."))
    return first, last, pay_day


def new_draft(repo: DataRepo, e: dict, *, start, end, date, lines: list, user: str, replaces: str | None = None,
              corrects: str | None = None) -> dict:
    first, last, day = _period(start, end, date)
    rec = {"id": secrets.token_hex(6), "employment": e["id"], "person": e["person"],
           "period": {"from": first.isoformat(), "to": last.isoformat()}, "date": day.isoformat(),
           "lines": clean_lines(lines, correction=bool(corrects)), "catch_up_employer": False,
           "replaces": replaces, "corrects": corrects,
           "created": dt.datetime.now().isoformat(timespec="seconds"), "created_by": user}
    repo.write_data(_draft_path(rec["id"]), rec)
    return rec


def update_draft(repo: DataRepo, draft_id: str, data: dict) -> dict:
    rec = draft(repo, draft_id)
    period = data.get("period") or rec["period"]
    first, last, day = _period(period.get("from"), period.get("to"), data.get("date") or rec["date"])
    rec["period"] = {"from": first.isoformat(), "to": last.isoformat()}
    rec["date"] = day.isoformat()
    if "lines" in data:
        locked = [ln for ln in rec.get("lines") or [] if ln.get("locked")]   # a correction's negated lines stay
        rec["lines"] = locked + clean_lines([ln for ln in data["lines"] if not ln.get("locked")],
                                            correction=bool(rec.get("corrects")))
    if "catch_up_employer" in data:
        rec["catch_up_employer"] = bool(data["catch_up_employer"])
    repo.write_data(_draft_path(draft_id), rec)
    return rec


def discard_draft(repo: DataRepo, draft_id: str) -> None:
    draft(repo, draft_id)
    repo.remove_data(_draft_path(draft_id))


# ---------------------------------------------------------------- the computation (pure)

@dataclass
class Situation:
    """Everything about the person and the year the computation needs besides the lines."""

    date: dt.date                       # the day the wage is paid: its calendar year is the payslip's
    start: dt.date                      # period
    end: dt.date
    birthdate: dt.date | None = None
    pension_start: dt.date | None = None
    waives_allowance: bool = False
    hours_per_week: Decimal = ZERO
    kind: str = "other"                 # employer kind: culture | sport | other
    procedure: str = "ordinary"
    nbu_employer: bool = False
    requested_on: dt.date | None = None
    expected: Decimal | None = None     # expected yearly pay of the person at the association
    bvg: tuple[Decimal, Decimal] | None = None   # per month: (employee, employer)
    pensioner_months: int = 0           # months of the year so far employed past reference age
    previous: list[dict] = field(default_factory=list)   # results of the person's booked payslips this year
    total_before: Decimal = ZERO        # the association's gross this year before this payslip
    catch_up_employer: bool = False     # the association carries the employee's share of a catch-up

    @property
    def year(self) -> int:
        return self.date.year


def compute(lines: list[dict], s: Situation, rates: R.Rates) -> dict:
    """The payslip's figures (money as strings) and the rules that applied."""
    gross = sum((D(ln["amount"]) for ln in lines if ln["type"] in WAGE_TYPES), ZERO)
    expenses = sum((D(ln["amount"]) for ln in lines if ln["type"] == "expense"), ZERO)
    manual_tax = sum((D(ln["amount"]) for ln in lines if ln["type"] == "withholding"), ZERO)
    prev = s.previous
    psum = lambda key, pred=lambda p: True: sum((D(p.get(key)) for p in prev if pred(p)), ZERO)  # noqa: E731
    young = bool(s.birthdate) and s.year <= s.birthdate.year + 17
    pensioner = bool(s.pension_start) and month_start(s.end) >= s.pension_start
    limit = rates.get("small_wage_limit")
    base = ZERO if young else gross
    ahv_wage = catch_up = allowance = ZERO
    small = back = False
    if young:
        pass
    elif pensioner:
        allowance_ytd = ZERO if s.waives_allowance else \
            min(rates.get("pensioner_allowance"), (rates.get("pensioner_allowance") / 12).quantize(CENT) * s.pensioner_months)
        liable_ytd = max(ZERO, psum("gross", lambda p: p.get("pensioner")) + gross - allowance_ytd)
        diff = liable_ytd - psum("ahv_wage", lambda p: p.get("pensioner"))
        # a payslip never gives back contributions because the allowance grew (the Kasse settles the
        # year); a correction down gives back what is no longer liable, at most its own amount
        ahv_wage = max(ZERO, diff) if gross >= 0 else max(gross, min(ZERO, diff))
        allowance = gross - ahv_wage
    else:
        ytd = psum("base", lambda p: not p.get("pensioner")) + base
        liable_before = psum("ahv_wage", lambda p: not p.get("pensioner")) + psum("catch_up")
        requested = s.requested_on is not None and s.requested_on <= s.date
        may_exempt = s.kind != "culture" and not requested and not (s.expected is not None and s.expected > limit)
        if may_exempt and ytd <= limit and liable_before <= 0:
            small = True
        else:
            # a correction down gives back at most what was liable before: the AHV wage of the
            # year never goes above its gross nor below 0
            ahv_wage = max(base, -liable_before)
            # liable before and at or below the limit again: stays liable, the Kasse decides
            back = may_exempt and ytd <= limit
            if ytd > limit and s.kind != "culture":
                catch_up = max(ZERO, psum("base", lambda p: p.get("small_wage")) - psum("catch_up"))
    crossed = catch_up > 0
    liable = ahv_wage + catch_up
    # ALV: not for the young and pensioners, up to the ceiling pro rata per month of the year (a
    # period in the year before counts the months up to the payment)
    alv_wage = alv_catch = ZERO
    if not young and not pensioner:
        months_ytd = s.end.month if s.end.year == s.year else s.date.month
        ceiling = (rates.get("alv_ceiling") * months_ytd / 12).quantize(CENT)
        before = psum("alv_wage")
        if liable >= 0:
            alv_wage = min(liable, max(ZERO, ceiling - before))
        else:   # a correction down gives back only what goes below the ceiling reached by its date
            if s.date.month > months_ytd:
                ceiling = (rates.get("alv_ceiling") * s.date.month / 12).quantize(CENT)
            after = psum("ahv_wage", lambda p: not p.get("pensioner")) + psum("catch_up") + liable
            alv_wage = max(liable, min(ZERO, min(after, ceiling) - before))
        alv_catch = max(ZERO, alv_wage - ahv_wage) if catch_up else ZERO
    # UVG premiums on the gross up to the maximum; none on a small wage (the insurance still applies)
    uvg_wage = ZERO
    if not small:
        before = psum("uvg_wage")
        if gross >= 0:
            uvg_wage = min(gross, max(ZERO, rates.get("uvg_max") - before))
        else:   # a correction down gives back only what goes below the maximum
            after = psum("gross", lambda p: not p.get("small_wage")) + gross
            uvg_wage = max(gross, min(ZERO, min(after, rates.get("uvg_max")) - before))

    def split(wage: Decimal, catch: Decimal, key: str) -> tuple[Decimal, Decimal]:
        """(employee, employer) of a contribution; the employee's share of a catch-up moves to the
        employer when the association carries it."""
        total_ee = percent(wage, rates.get(f"{key}_employee"))
        total_er = percent(wage, rates.get(f"{key}_employer"))
        if s.catch_up_employer and catch > 0:
            current_ee = percent(wage - catch, rates.get(f"{key}_employee"))
            return current_ee, total_er + (total_ee - current_ee)
        return total_ee, total_er

    ahv_ee, ahv_er = split(liable, catch_up, "ahv")
    alv_ee, alv_er = split(alv_wage, alv_catch, "alv")
    fak = percent(liable, rates.get("fak"))
    admin = percent(ahv_ee + ahv_er, rates.get("admin"))
    bu = percent(uvg_wage, rates.get("bu"))
    nbu = percent(uvg_wage, rates.get("nbu")) if s.hours_per_week >= 8 else ZERO
    months = months_between(s.start, s.end)
    bvg_ee, bvg_er = ((s.bvg[0] * months).quantize(CENT), (s.bvg[1] * months).quantize(CENT)) if s.bvg else (ZERO, ZERO)
    # BGSA: 5% of the AHV wage declared, a catch-up included (the tax is the employee's, also
    # when the association carries the employee's share of the contributions)
    tax = percent(liable, rates.get("bgsa_tax")) if s.procedure == "simplified" else ZERO
    tax += manual_tax
    employee = {"ahv": ahv_ee, "alv": alv_ee, "nbu": ZERO if s.nbu_employer else nbu, "bvg": bvg_ee, "withholding": tax}
    employer = {"ahv": ahv_er, "alv": alv_er, "fak": fak, "admin": admin, "bu": bu,
                "nbu": nbu if s.nbu_employer else ZERO, "bvg": bvg_er}
    deductions = employee["ahv"] + employee["alv"] + employee["nbu"] + employee["bvg"]
    net = gross - deductions
    payout = net - tax + expenses
    used = ["ahv_employee", "ahv_employer"] if liable else []
    used += ["fak", "admin"] if liable else []
    used += ["bu"] + (["nbu"] if s.hours_per_week >= 8 else []) if uvg_wage else []
    return {
        "gross": money(gross), "expenses": money(expenses), "base": money(base), "ahv_wage": money(ahv_wage),
        "catch_up": money(catch_up), "alv_wage": money(alv_wage), "uvg_wage": money(uvg_wage),
        "allowance": money(allowance), "small_wage": small, "crossed": crossed, "back": back, "young": young,
        "pensioner": pensioner,
        "employee": {k: money(v) for k, v in employee.items()},
        "employer": {k: money(v) for k, v in employer.items()},
        "employee_total": money(deductions), "employer_total": money(sum(employer.values(), ZERO)),
        "net": money(net), "payout": money(payout),
        "rates_missing": rates.missing(k for k in used if k in R.OWN),
    }


# ---------------------------------------------------------------- the situation from the data

def _bvg(e: dict) -> tuple[Decimal, Decimal] | None:
    b = e.get("bvg") or None
    return (D(b.get("employee")), D(b.get("employer"))) if b else None


def situation(repo: DataRepo, ledger: Ledger, members, e: dict, rec: dict, *, cfg: Settings | None = None,
              exclude: str | None = None) -> Situation:
    """The situation of a draft (or of a booked payslip being recomputed: ``exclude`` its number)."""
    cfg = cfg or settings(repo)
    first, last, day = parse_date(rec["period"]["from"]), parse_date(rec["period"]["to"]), parse_date(rec["date"])
    p = person(repo, members, e["person"]) or {}
    birth = parse_date(p.get("birthdate"))
    start = pension_start(birth, parse_date(e.get("reference_age_from")))
    mine = employments(repo, e["person"])
    year = day.year
    booked = [ps for ps in payslips(repo, ledger, year=year) if ps.status != CANCELLED and ps.number != exclude]
    previous = [ps.record.get("result") or {} for ps in sorted(booked, key=lambda ps: ps.number)
                if ps.record.get("person") == e["person"]]
    pensioner_months = 0
    if start:
        # the months of the payment's year so far: up to the period's end, or for a period in the
        # year before (December paid in January) up to the payment, never months still to come
        for month in range(1, (last.month if last.year == year else day.month) + 1):
            m0 = dt.date(year, month, 1)
            if m0 >= start and any(active(x, m0, month_end(m0)) for x in mine):
                pensioner_months += 1
    # what the person's employments running this year are expected to pay (an ended one counts no more)
    expected = [x for x in (expected_yearly(x, year) for x in mine
                            if active(x, dt.date(year, 1, 1), dt.date(year, 12, 31))) if x is not None]
    requested = [parse_date((x.get("contributions_requested") or {}).get("on")) for x in mine]
    requested = [d for d in requested if d]
    bvg = _bvg(e)
    if bvg and rec.get("corrects"):
        # a correction of a paid payslip: the fund's amounts for its months were booked with it; a
        # change of the insured wage comes from the fund's statement. (0, 0), not None: still insured
        bvg = (ZERO, ZERO)
    return Situation(
        date=day, start=first, end=last, birthdate=birth, pension_start=start,
        waives_allowance=bool(e.get("waives_allowance")), hours_per_week=D(e.get("hours_per_week")),
        kind=cfg.employer_kind, procedure=cfg.procedure, nbu_employer=cfg.nbu_employer,
        requested_on=min(requested) if requested else None, expected=sum(expected, ZERO) if expected else None,
        bvg=bvg, pensioner_months=pensioner_months, previous=previous,
        total_before=sum((D((ps.record.get("result") or {}).get("gross")) for ps in booked), ZERO),
        catch_up_employer=bool(rec.get("catch_up_employer")))


def warnings_for(e: dict, rec: dict, result: dict, s: Situation, rates: R.Rates, cfg: Settings) -> list[str]:
    """The warning keys of a payslip (``WARNINGS``)."""
    out = []
    gross = D(result["gross"])
    if not s.birthdate:
        out.append("no_birthdate")
    if result.get("young"):
        out.append("young")
    if result.get("pensioner"):
        out.append("pensioner")
    if result.get("small_wage"):
        out.append("small_wage")
    if result.get("crossed"):
        out.append("small_wage_crossed")
    if result.get("back"):
        out.append("small_wage_back")
    if s.end.year < s.year and ((result.get("pensioner") and not s.waives_allowance) or rec.get("corrects")):
        out.append("previous_year")
    if s.kind == "culture" and not s.previous:
        out.append("culture_no_exemption")
    ytd_gross = sum((D(p.get("gross")) for p in s.previous), ZERO) + gross
    if s.procedure == "simplified":
        if ytd_gross > rates.get("bgsa_person"):
            out.append("simplified_limit_person")
        if s.total_before + gross > rates.get("bgsa_total"):
            out.append("simplified_limit_total")
    threshold = rates.get("bvg_threshold")
    begin, stop = parse_date(e.get("start")), parse_date(e.get("end"))
    short = bool(begin and stop and (stop - begin).days <= 92)
    under_year = bool(begin and stop and (stop - begin).days < 365)
    months = months_between(s.start, s.end)
    once_a_year = (e.get("pay") or {}).get("type") == "allowance"
    # the yearly wage (expected, or already paid) above the threshold; for an employment of less
    # than a year, or one without an expectation, also a month above a twelfth of it (a yearly
    # allowance is not a monthly wage)
    if not s.bvg and threshold and not short and (
            (s.expected is not None and s.expected > threshold) or ytd_gross > threshold
            or ((under_year or s.expected is None) and not once_a_year and gross / months > threshold / 12)):
        out.append("bvg_threshold")
    if s.kind == "sport" and rates.get("sport_uvg_limit") and ytd_gross > rates.get("sport_uvg_limit"):
        out.append("sport_uvg_limit")
    if not cfg.accident_insurer:
        out.append("uvg_all_small" if result.get("small_wage") else "no_accident_insurer")
    fak = rates.get("fak_threshold")
    if fak and (ytd_gross >= fak or (not once_a_year and gross / months >= fak / 12)):
        out.append("fak_claim")
    if e.get("withholding") and s.procedure == "ordinary":
        out.append("withholding_ordinary")
    if not e.get("ahv_number"):
        out.append("no_ahv_number")
    informed = parse_date(e.get("informed_on"))
    if begin and not short and s.date > add_months(begin, 1) and (not informed or informed > add_months(begin, 1)):
        out.append("informed_late")
    if result.get("rates_missing"):
        out.append("rates_missing")
    if rates.copied:
        out.append("rates_copied")
    if D(result["payout"]) > 0 and not pain001.iban_ok(str(e.get("iban") or "")):
        out.append("no_iban")
    if D(result["payout"]) < 0:
        out.append("negative_payout")
    return out


def evaluate(repo: DataRepo, ledger: Ledger, members, rec: dict, *, cfg: Settings | None = None) -> dict:
    """A draft's computation with its warnings and the rates of its year:
    ``{"employment", "situation", "rates", "result", "warnings", "year_to_date"}``."""
    cfg = cfg or settings(repo)
    e = employment(repo, rec["employment"])
    s = situation(repo, ledger, members, e, rec, cfg=cfg)
    year_rates = R.get(repo, s.year)
    result = compute(rec.get("lines") or [], s, year_rates)
    keys = warnings_for(e, rec, result, s, year_rates, cfg)
    ytd = {"gross": money(sum((D(p.get("gross")) for p in s.previous), ZERO) + D(result["gross"])),
           "ahv_wage": money(sum((D(p.get("ahv_wage")) + D(p.get("catch_up")) for p in s.previous), ZERO)
                             + D(result["ahv_wage"]) + D(result["catch_up"]))}
    return {"employment": e, "situation": s, "rates": year_rates, "result": result, "warnings": keys,
            "year_to_date": ytd}


# ---------------------------------------------------------------- accounts

# role -> (root, number, label): opened on first use, in the association's language
ACCOUNTS = {
    "social_expense": ("Expenses", "5700", N_("Sozialversicherungsaufwand")),
    "staff_other": ("Expenses", "5800", N_("Übriger Personalaufwand")),
    "social_payable": ("Liabilities", "2270", N_("Verbindlichkeiten Sozialversicherungen")),
    "accident_payable": ("Liabilities", "2271", N_("Unfallversicherung")),
    "pension_payable": ("Liabilities", "2272", N_("Pensionskasse")),
    "withholding_payable": ("Liabilities", "2279", N_("Quellensteuer")),
}
SOCIAL_TARGETS = {"ahv": "social_payable", "uvg": "accident_payable", "bvg": "pension_payable",
                  "withholding": "withholding_payable"}


def wage_account(ledger: Ledger, cfg: Settings) -> str:
    acc = ledger.account(cfg.wage_account) if cfg.wage_account else None
    if acc and acc.root == "Expenses" and not acc.closed:
        return acc.name
    try:
        return ledger.account_by_role("wages").name
    except LedgerError:
        pass
    try:
        return ledger.by_number("5000")
    except LedgerError:
        raise EmploymentError(_("Bitte in den Einstellungen das Lohnkonto wählen.")) from None


def account(ledger: Ledger, role: str) -> str:
    """The account with this role, else the one with its number, else a new one (inside ``repo.write``,
    before a ``ledger.batch()``)."""
    try:
        return ledger.account_by_role(role).name
    except LedgerError:
        pass
    root, number, label = ACCOUNTS[role]
    try:
        return ledger.by_number(number)
    except LedgerError:
        pass
    with i18n.using(ledger.repo.settings.get("language") or i18n.DEFAULT):
        name = ledger.add_account(root, number, _(label), role)
    ledger.load(fresh=True)
    return name


def open_accounts(ledger: Ledger) -> dict[str, str]:
    return {role: account(ledger, role) for role in ACCOUNTS}


# ---------------------------------------------------------------- booking, correcting, paying

def person_name(repo: DataRepo, members, pid: str) -> str:
    return full_name(person(repo, members, pid)) or pid


def book(repo: DataRepo, ledger: Ledger, members, draft_ids: list[str], *, user: str) -> list[str]:
    """Book drafts (inside ``repo.write``): each gets the next number of its year, its file and one
    booking ``employment-wage``; the draft file goes. Returns the numbers."""
    if not draft_ids:
        raise EmploymentError(_("Keine Entwürfe ausgewählt."))
    cfg = settings(repo)
    todo = sorted((draft(repo, d) for d in dict.fromkeys(draft_ids)), key=lambda d: (d["date"], d["employment"], d["id"]))
    accounts = open_accounts(ledger)
    wages = wage_account(ledger, cfg)
    numbers = []
    for rec in todo:   # one after the other: each sees the ones booked before it (year to date)
        ev = evaluate(repo, ledger, members, rec, cfg=cfg)
        blocking = [k for k in ev["warnings"] if k in BLOCKING]
        if blocking:
            raise EmploymentError(_(WARNINGS[blocking[0]][1]))
        e, res, year_rates = ev["employment"], ev["result"], ev["rates"]
        day = parse_date(rec["date"])
        ledger.check_open_period(day)
        if not year_rates.stored:
            R.save(repo, day.year)
            year_rates = R.get(repo, day.year)
        number = next_number(repo, day.year)
        pid = e["person"]
        name = person_name(repo, members, pid)
        payable = ledger.payable_account(pid, name)
        ledger.load(fresh=True)
        ee, er = res["employee"], res["employer"]
        social = D(ee["ahv"]) + D(er["ahv"]) + D(ee["alv"]) + D(er["alv"]) + D(er["fak"]) + D(er["admin"])
        postings = [
            (wages, D(res["gross"])), (accounts["staff_other"], D(res["expenses"])),
            (accounts["social_expense"], D(res["employer_total"])),
            (accounts["social_payable"], -social),
            (accounts["accident_payable"], -(D(ee["nbu"]) + D(er["nbu"]) + D(er["bu"]))),
            (accounts["pension_payable"], -(D(ee["bvg"]) + D(er["bvg"]))),
            (accounts["withholding_payable"], -D(ee["withholding"])),
            (payable, -D(res["payout"])),
        ]
        period = rec["period"]
        text = _("Lohn %(number)s %(from)s–%(to)s", number=number, **{"from": _fmt(period["from"]), "to": _fmt(period["to"])})
        if rec.get("replaces") or rec.get("corrects"):
            text += " (" + _("Korrektur von %(number)s", number=rec.get("replaces") or rec.get("corrects")) + ")"
        txn = ledger.book(day, text, postings, payee=name,
                          meta={"kind": WAGE, "payslip": number, "employment": e["id"], **_who(pid), "user": user},
                          tags=projects.tags(repo.settings, e.get("project") or "") if e.get("project") else [])
        repo.write_data(_payslip_path(number), {
            "number": number, "employment": e["id"], "person": pid, "period": period, "date": rec["date"],
            "lines": rec.get("lines") or [], "rates": day.year, "rates_used": year_rates.snapshot(),
            "result": res, "year_to_date": ev["year_to_date"], "warnings": ev["warnings"],
            "catch_up_employer": bool(rec.get("catch_up_employer")), "replaces": rec.get("replaces"),
            "corrects": rec.get("corrects"), "created_by": rec.get("created_by", user), "booked_by": user,
            "booked": dt.datetime.now().isoformat(timespec="seconds"), "txn": txn})
        repo.remove_data(_draft_path(rec["id"]))
        events.append(repo, "employment-payslip-booked", user, payslip=number, employment=e["id"], **_who(pid))
        numbers.append(number)
    return numbers


def _fmt(iso: str) -> str:
    day = parse_date(iso)
    return f"{day:%d.%m.%Y}" if day else iso


def correct(repo: DataRepo, ledger: Ledger, ps: Payslip, *, reason: str, user: str) -> dict:
    """Not paid yet: reverse the booking and make a new draft that ``replaces`` it. Paid: a correction
    draft that ``corrects`` it (the old lines negated, locked, plus a copy to change)."""
    reason = " ".join((reason or "").split())[:REASON_MAX]
    if not reason:
        raise EmploymentError(_("Bitte einen Grund angeben."))
    e = employment(repo, ps.record["employment"])
    rec, lines = ps.record, [dict(ln) for ln in ps.record.get("lines") or []]
    for ln in lines:
        ln.pop("locked", None)
    if ps.status == BOOKED:
        ledger.reverse(ps.txn_id, reason=reason, user=user)
        return new_draft(repo, e, start=rec["period"]["from"], end=rec["period"]["to"], date=rec["date"],
                         lines=[ln for ln in lines if D(ln["amount"])], user=user, replaces=ps.number)
    if ps.status != PAID:
        raise EmploymentError(_("Die Lohnabrechnung %(number)s kann nicht korrigiert werden (%(status)s).",
                                number=ps.number, status=_(ps.status)))
    negated = [{**ln, "amount": money(-D(ln["amount"])), "locked": True,
                "text": _("Storno: %(text)s", text=ln["text"])[:TEXT_MAX]} for ln in lines]
    day = max(dt.date.today(), parse_date(rec["date"]))
    return new_draft(repo, e, start=rec["period"]["from"], end=rec["period"]["to"], date=day.isoformat(),
                     lines=negated + lines, user=user, corrects=ps.number)


REASON_MAX = 500


def pay(ledger: Ledger, items: list[Payslip], *, date, money_account: str, user: str, meta: dict | None = None) -> list[str]:
    """Book the payout of booked payslips (one booking each). A negative payout books what the person
    paid back."""
    if not items:
        raise EmploymentError(_("Keine Lohnabrechnungen ausgewählt."))
    if money_account not in {a.name for a in ledger.money_accounts()}:
        raise LedgerError(_("Bitte ein Geldkonto wählen."))
    day = parse_date(date) or dt.date.today()
    for ps in items:
        if ps.status != BOOKED:
            raise EmploymentError(_("Die Lohnabrechnung %(number)s ist nicht zur Zahlung offen (%(status)s).",
                                    number=ps.number, status=_(ps.status)))
    ids = []
    with ledger.batch():
        for ps in items:
            pid = ps.record["person"]
            payable = ledger.payable_account(pid, create=False)
            ids.append(ledger.book(day, _("Auszahlung Lohn %(number)s", number=ps.number),
                                   [(payable, ps.payout), (money_account, -ps.payout)],
                                   meta={**(meta or {}), "kind": PAYMENT, "payslip": ps.number,
                                         "employment": ps.record["employment"], **_who(pid), "user": user}))
    return ids


def social_payment(ledger: Ledger, *, target: str, amount, date, money_account: str, user: str, text: str = "") -> str:
    """A bill of the Ausgleichskasse, the insurer, the pension fund or the tax office paid
    (``employment-social``): the liability goes down, the money account too."""
    if target not in SOCIAL_TARGETS:
        raise EmploymentError(_("Bitte wählen, wofür bezahlt wird."))
    value = to_money(amount)
    if value <= 0 or value > MAX_AMOUNT:
        raise EmploymentError(_("Betrag muss grösser als 0 sein"))
    if money_account not in {a.name for a in ledger.money_accounts()}:
        raise LedgerError(_("Bitte ein Geldkonto wählen."))
    liability = account(ledger, SOCIAL_TARGETS[target])
    label = {"ahv": _("Ausgleichskasse"), "uvg": _("Unfallversicherung"), "bvg": _("Pensionskasse"),
             "withholding": _("Quellensteuer")}[target]
    text = " ".join((text or "").split())[:TEXT_MAX]
    return ledger.book(date, text or _("Zahlung %(what)s", what=label), [(liability, value), (money_account, -value)],
                       meta={"kind": SOCIAL, "target": target, "user": user})


# ---------------------------------------------------------------- runs

def default_lines(e: dict, items: list[dict], first: dt.date, last: dt.date) -> list[dict]:
    """The lines of a run for one employment: from its entries (hourly, per event), the monthly
    wage, or the yearly allowance in the month it ends or in December."""
    pay = e.get("pay") or {}
    rate = D(pay.get("rate"))
    label = f"{first:%m.%Y}" if first.month == last.month and first.year == last.year else f"{first:%d.%m.}–{last:%d.%m.%Y}"
    kind = pay.get("type")
    if kind == "monthly":
        return [{"type": "wage", "text": _("%(function)s, %(period)s", function=e["function"], period=label),
                 "units": "1", "rate": money(rate)}]
    if kind == "allowance":
        stop = parse_date(e.get("end"))
        if last.month == 12 or (stop and first <= stop <= last):
            return [{"type": "wage", "text": _("Pauschale %(function)s %(year)s", function=e["function"], year=last.year),
                     "units": "1", "rate": money(rate)}]
        return []
    units = sum((Decimal(str(x.get("units") or 0)) for x in items
                 if first <= (parse_date(x.get("date")) or dt.date.min) <= last), Decimal(0))
    if not units:
        return []
    if kind == "hourly":
        out = [{"type": "wage", "text": _("Stunden %(period)s", period=label), "units": f"{units}", "rate": money(rate)}]
        pct = e["pay"].get("holiday_pct")
        if pct:
            out.append({"type": "holiday", "text": _("Ferienentschädigung %(pct)s", pct=f"{pct}%"),
                        "amount": money((units * rate * Decimal(str(pct)) / 100).quantize(CENT, rounding=ROUND_HALF_UP))})
        return out
    return [{"type": "wage", "text": _("Einsätze %(period)s", period=label), "units": f"{units}", "rate": money(rate)}]


def run(repo: DataRepo, ledger: Ledger, *, period: str, date, user: str,
        only: list[str] | None = None) -> tuple[list[dict], list[dict]]:
    """Drafts for a month (``"2027-03"``) for every employment running then (or those in ``only``);
    returns (drafts, skipped: ``{"employment", "reason"}``)."""
    m = re.fullmatch(r"(\d{4})-(\d{2})", period or "")
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise EmploymentError(_("Bitte den Monat wählen."))
    first, last = dt.date(int(m.group(1)), int(m.group(2)), 1), month_end(dt.date(int(m.group(1)), int(m.group(2)), 1))
    day = parse_date(date) or last
    existing = {(d["employment"], d["period"]["from"][:7]) for d in drafts(repo)}
    existing |= {(p.record["employment"], p.record["period"]["from"][:7])
                 for y in {first.year, day.year} for p in payslips(repo, ledger, year=y)
                 if p.status != CANCELLED and not p.record.get("corrects")}
    made, skipped = [], []
    with i18n.using(repo.settings.get("language") or i18n.DEFAULT):   # the payslip's texts: the association's language
        for e in employments(repo):
            if only is not None and e["id"] not in only:
                continue
            if not active(e, first, last):
                continue
            if (e["id"], period) in existing:
                skipped.append({"employment": e["id"], "reason": _("Für diesen Monat gibt es schon eine Abrechnung.")})
                continue
            start = max(first, parse_date(e["start"]))
            end = min(last, parse_date(e.get("end")) or last)
            lines = default_lines(e, entries(repo, e["id"], first.year), start, end)
            if not lines:
                skipped.append({"employment": e["id"], "reason": _("Keine Stunden oder Einsätze in diesem Monat.")})
                continue
            made.append(new_draft(repo, e, start=start, end=end, date=day, lines=lines, user=user))
    return made, skipped


# ---------------------------------------------------------------- year: summary, declaration, Lohnausweis

def year_payslips(repo: DataRepo, ledger: Ledger, year: int) -> list[Payslip]:
    return [p for p in payslips(repo, ledger, year=year) if p.status in (BOOKED, PAID)]


def _add(target: dict, key: str, value) -> None:
    target[key] = target.get(key, ZERO) + D(value)


def _in_year(ps: Payslip, year: int) -> tuple[dt.date, dt.date]:
    """A payslip's period within its year (from <= to): a period in the year before (December paid
    in January) counts from 1 January to the day of payment."""
    first, last = parse_date(ps.record["period"]["from"]), parse_date(ps.record["period"]["to"])
    jan1 = dt.date(year, 1, 1)
    if last < jan1:
        last = max(parse_date(ps.record["date"]) or jan1, jan1)
    return max(first, jan1), last


def summary(repo: DataRepo, ledger: Ledger, members, year: int) -> dict:
    """Per person and in total: gross, AHV/ALV/UVG wages, contributions, withholding tax, expenses."""
    rows: dict[str, dict] = {}
    for ps in sorted(year_payslips(repo, ledger, year), key=lambda p: p.number):
        r, pid = ps.record.get("result") or {}, ps.record["person"]
        row = rows.setdefault(pid, {"person": pid, "payslips": 0, "employments": set(), "from": None, "to": None,
                                    "small": True, "young": False, "pensioner": False})
        row["payslips"] += 1
        row["employments"].add(ps.record["employment"])
        f, t = _in_year(ps, year)
        row["from"] = min(filter(None, [row["from"], f]))
        row["to"] = max(filter(None, [row["to"], t]))
        for key in ("gross", "expenses", "ahv_wage", "catch_up", "alv_wage", "uvg_wage", "allowance", "net", "payout"):
            _add(row, key, r.get(key))
        for key, value in (r.get("employee") or {}).items():
            _add(row, f"ee_{key}", value)
        for key, value in (r.get("employer") or {}).items():
            _add(row, f"er_{key}", value)
        row["small"] = row["small"] and bool(r.get("small_wage"))
        row["young"] = row["young"] or bool(r.get("young"))
        row["pensioner"] = row["pensioner"] or bool(r.get("pensioner"))
    out = []
    for pid, row in rows.items():
        p = person(repo, members, pid) or {}
        row["ahv_total"] = row.get("ahv_wage", ZERO) + row.get("catch_up", ZERO)
        row["name"] = full_name(p) or pid
        row["birthdate"] = p.get("birthdate") or ""
        row["ahv_number"] = next((e.get("ahv_number") for e in employments(repo, pid) if e.get("ahv_number")), "")
        row["employments"] = sorted(row["employments"])
        out.append(row)
    out.sort(key=lambda r: r["name"].lower())
    keys = {k for r in out for k, v in r.items() if isinstance(v, Decimal)}
    total = {k: sum((r.get(k, ZERO) for r in out), ZERO) for k in keys}
    return {"year": year, "people": out, "total": total}


def declaration(summary_: dict) -> tuple[list[dict], list[dict]]:
    """The AHV wage declaration: (declared, small wages not declared). Per person the AHV number,
    name, birthdate, months employed, AHV wage (with catch-ups) and ALV wage."""
    declared, small = [], []
    for r in summary_["people"]:
        row = {"person": r["person"], "ahv_number": r["ahv_number"], "name": r["name"], "birthdate": r["birthdate"],
               "from": r["from"], "to": r["to"], "ahv_wage": r["ahv_total"], "alv_wage": r.get("alv_wage", ZERO),
               "gross": r.get("gross", ZERO), "withholding": r.get("ee_withholding", ZERO)}
        (small if r["small"] and not r["ahv_total"] else declared).append(row)
    return declared, small


FORM11_FIELDS = ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10.1", "10.2", "11", "12", "13.1.1", "13.1.2",
                 "13.2.1", "13.2.2", "13.2.3", "14", "15")


def certificate(repo: DataRepo, ledger: Ledger, members, e: dict, year: int) -> dict:
    """The figures of the Lohnausweis (Form 11) of one employment and year, in the field order of the
    Wegleitung: A–I and 1–15."""
    items = [ps for ps in year_payslips(repo, ledger, year) if ps.record["employment"] == e["id"]]
    cfg = settings(repo)
    f: dict[str, Decimal] = {k: ZERO for k in FORM11_FIELDS if k not in ("14", "15")}
    period_from = period_to = None
    for ps in items:
        r = ps.record.get("result") or {}
        for ln in ps.record.get("lines") or []:
            if ln["type"] in WAGE_TYPES or ln["type"] == "expense":
                key = ln.get("field") or LINE_TYPES[ln["type"]][1]
                if key in f:
                    f[key] += D(ln["amount"])
        ee = r.get("employee") or {}
        f["9"] += D(ee.get("ahv")) + D(ee.get("alv")) + D(ee.get("nbu"))
        f["10.1"] += D(ee.get("bvg"))
        f["12"] += D(ee.get("withholding"))
        first, last = _in_year(ps, year)
        period_from = min(filter(None, [period_from, first]))
        period_to = max(filter(None, [period_to, last]))
    f["8"] = f["1"] + f["2"] + f["3"] + f["4"] + f["5"] + f["6"] + f["7"]
    f["11"] = f["8"] - f["9"] - f["10.1"] - f["10.2"]
    begin, stop = parse_date(e.get("start")), parse_date(e.get("end"))
    if begin:
        period_from = max(begin, dt.date(year, 1, 1)) if not period_from else period_from
        period_to = min(stop or dt.date(year, 12, 31), dt.date(year, 12, 31)) if not period_to else period_to
    others = [x for x in employments(repo, e["person"]) if x["id"] != e["id"]
              and active(x, dt.date(year, 1, 1), dt.date(year, 12, 31))]
    remarks = []
    if others:
        remarks.append(_("Einer von %(n)s Lohnausweisen.", n=len(others) + 1))
    if cfg.expense_regulation:
        remarks.append(cfg.expense_regulation)
    p = person(repo, members, e["person"]) or {}
    return {"employment": e["id"], "person": e["person"], "year": year, "payslips": [ps.number for ps in items],
            "C": {"ahv_number": e.get("ahv_number") or "", "birthdate": p.get("birthdate") or ""},
            "D": year, "E": {"from": period_from.isoformat() if period_from else None,
                             "to": period_to.isoformat() if period_to else None},
            "F": bool((e.get("form11") or {}).get("transport_free")), "G": bool((e.get("form11") or {}).get("canteen")),
            "H": {"name": full_name(p), "street": " ".join(x for x in (p.get("street"), p.get("house_no")) if x),
                  "city": " ".join(x for x in (p.get("postcode"), p.get("city")) if x)},
            "I": cfg.signer, "fields": {k: money(v) for k, v in f.items()}, "remarks": remarks,
            "copy_canton": cfg.canton in ("BS", "BE", "FR", "JU", "NE", "SO", "VD", "VS")}


# ---------------------------------------------------------------- warnings and deadlines for the overview

def overview_warnings(repo: DataRepo, members, year: int) -> list[str]:
    cfg = settings(repo)
    out = []
    current = [e for e in employments(repo) if active(e, dt.date(year, 1, 1), dt.date(year, 12, 31))]
    if not current:
        return out
    if cfg.employer_kind == "culture":
        out.append("culture_no_exemption")
    if not cfg.accident_insurer:
        out.append("no_accident_insurer")
    year_rates = R.get(repo, year)
    if year_rates.missing(R.OWN):
        out.append("rates_missing")
    if year_rates.copied:
        out.append("rates_copied")
    for e in current:
        if not parse_date((person(repo, members, e["person"]) or {}).get("birthdate")):
            out.append("no_birthdate")
        if not e.get("ahv_number"):
            out.append("no_ahv_number")
    return list(dict.fromkeys(out))


def deadlines(today: dt.date) -> list[dict]:
    """The next fixed deadlines: wage declaration and Lohnausweise by 30 January (of the year after)."""
    year = today.year if today <= dt.date(today.year, 1, 31) else today.year + 1
    return [{"date": dt.date(year, 1, 30).isoformat(), "text": _("Lohnmeldung %(year)s an die Ausgleichskasse", year=year - 1)},
            {"date": dt.date(year, 1, 31).isoformat(), "text": _("Lohnausweise %(year)s an die Angestellten", year=year - 1)}]


# ---------------------------------------------------------------- privacy and retention

def keep_until(repo: DataRepo, person_id: str) -> dt.date | None:
    """10 years after the end of the year of the person's last payslip (Art. 958f OR)."""
    years = [int(r["number"][1:5]) for r in _payslip_files(repo) if r.get("person") == person_id]
    return dt.date(max(years) + RETENTION_YEARS, 12, 31) if years else None


def personal_data(repo: DataRepo, person_id: str | None) -> dict:
    """Everything of the person (Art. 25 DSG), whether the module is on or off."""
    if not person_id:
        return {"employments": [], "payslips": [], "entries": [], "drafts": []}
    mine = employments(repo, person_id)
    ids = {e["id"] for e in mine}
    entry_years = sorted(p.name for p in repo.file(ENTRIES).iterdir()) if repo.file(ENTRIES).is_dir() else []
    return {"employments": mine,
            "payslips": [r for r in _payslip_files(repo) if r.get("person") == person_id],
            "entries": [{"employment": i, "year": int(y), "entries": entries(repo, i, int(y))}
                        for y in entry_years if y.isdigit() for i in sorted(ids) if entries(repo, i, int(y))],
            "drafts": [d for d in drafts(repo) if d.get("person") == person_id],
            "person": person_file(repo, person_id) if PERSON_ID.fullmatch(person_id) else None}


def forget(repo: DataRepo, person_id: str) -> None:
    """Remove the person's employment data after the retention period (the bookings stay)."""
    data = personal_data(repo, person_id)
    for e in data["employments"]:
        repo.remove_data(_employment_path(e["id"]))
        for item in data["entries"]:
            if item["employment"] == e["id"]:
                repo.remove_data(_entries_path(item["year"], e["id"]))
    for d in data["drafts"]:
        repo.remove_data(_draft_path(d["id"]))
    for r in data["payslips"]:
        repo.remove_data(_payslip_path(r["number"]))
        pdf_path = repo.file(f"documents/{r['number'][1:5]}/employment/{r['number']}.pdf")
        pdf_path.unlink(missing_ok=True)
    if PERSON_ID.fullmatch(person_id):
        repo.remove_data(f"{PEOPLE}/{person_id}.yaml")


def delete_person(repo: DataRepo, person_id: str) -> None:
    """An external person's data, once nothing has to be kept any more."""
    if not person_file(repo, person_id):
        raise EmploymentError(_("Person %(id)s nicht gefunden", id=person_id[:20]))
    until = keep_until(repo, person_id)
    if until and until >= dt.date.today():
        raise EmploymentError(_("Lohndaten werden bis %(year)s aufbewahrt", year=until.year))
    today = dt.date.today()
    if any(active(e, today, dt.date.max) for e in employments(repo, person_id)):
        raise EmploymentError(_("Die Person hat eine laufende Anstellung."))
    forget(repo, person_id)
