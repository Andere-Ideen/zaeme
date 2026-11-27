"""Rates and limits of social insurance per calendar year, with their source.

Nothing else in the module is a number from the law: every rate and limit the computation uses
comes from here, through the year's file ``employment/rates/<year>.yaml``. That file starts as a
copy of the shipped defaults below (or of last year's file when there are none for the year, with
a warning to check the new leaflets); the treasurer fills in what depends on the
Ausgleichskasse and the accident insurer and may change any value (one commit). A booked payslip
keeps a snapshot of the values it used, so a later change never alters it.

The defaults were read on 25 November 2026; a value marked *derived* follows from the Federal
Council's amounts by the legal formula, *assumed* means the leaflet for that year was not out yet.
Sources:

* AHV/IV leaflets (``https://www.ahv-iv.ch/p/<number>.d``): 2.01 Lohnbeiträge (1.1.2026),
  2.04 geringfügige Löhne (1.1.2025), 2.07 vereinfachtes Abrechnungsverfahren (1.1.2026),
  6.05 UVG, 6.06 BVG, 6.08 Familienzulagen (1.1.2025).
* BSV: Entwicklung der Beitragssätze 2026; BVG-Masszahlen 2025/26; Beträge ab 1.1.2027
  (Federal Council, 2.10.2026).
* Wegleitung über den massgebenden Lohn (WML, Stand 1.1.2027), Rz 2061-2066, 2194, 3010-3018,
  4034-4045.
* ESTV/SSK: Wegleitung zum Lohnausweis (from 1.1.2026), Rz 2, 12, 15, 30, 52-53, 74-75;
  Spesenreglement-Vorlage 2026.
* Sport UVG limit: Art. 2 UVV and the Swiss Olympic leaflet 2026.
* kmu.admin.ch: Schulkontenrahmen KMU (the 4-digit accounts).
* SECO: Anleitung Anmeldung Arbeitsverhältnis und Lohnabrechnung; Swissdec ELM.
* Law: OR Art. 319, 320, 321c, 324a, 329a, 330b, 335b/c, 340, 958f; AHVG Art. 16, 153b ff.;
  AHVV Art. 34d, 143, 162; UVV Art. 2; ArGV 1 Art. 73.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.repo import DataRepo

DIR = "employment/rates"

# key -> (label, unit): "pct" a percentage, "chf" an amount per year
FIELDS: dict[str, tuple[str, str]] = {
    "ahv_employee": (N_("AHV/IV/EO Arbeitnehmer/in"), "pct"),
    "ahv_employer": (N_("AHV/IV/EO Arbeitgeber"), "pct"),
    "alv_employee": (N_("ALV Arbeitnehmer/in"), "pct"),
    "alv_employer": (N_("ALV Arbeitgeber"), "pct"),
    "alv_ceiling": (N_("ALV: Höchstlohn pro Jahr"), "chf"),
    "small_wage_limit": (N_("Geringfügiger Lohn: Grenze pro Arbeitgeber und Jahr"), "chf"),
    "pensioner_allowance": (N_("Freibetrag ab Referenzalter pro Jahr"), "chf"),
    "bgsa_person": (N_("Vereinfachtes Verfahren: Grenze pro Person"), "chf"),
    "bgsa_total": (N_("Vereinfachtes Verfahren: Grenze Lohnsumme"), "chf"),
    "bgsa_tax": (N_("Vereinfachtes Verfahren: Quellensteuer"), "pct"),
    "bvg_threshold": (N_("BVG: Eintrittsschwelle pro Jahr"), "chf"),
    "uvg_max": (N_("UVG: höchster versicherter Verdienst"), "chf"),
    "sport_uvg_limit": (N_("Sport: UVG-Grenze pro Person"), "chf"),
    "fak_threshold": (N_("Familienzulagen: Lohn für einen Anspruch pro Jahr"), "chf"),
    "fak": (N_("FAK-Beitrag (Arbeitgeber)"), "pct"),
    "admin": (N_("Verwaltungskosten der Ausgleichskasse (in % der AHV-Beiträge)"), "pct"),
    "bu": (N_("Berufsunfall BU (Arbeitgeber)"), "pct"),
    "nbu": (N_("Nichtberufsunfall NBU"), "pct"),
}
# what the Ausgleichskasse, the family compensation fund and the insurer decide: no default
OWN = ("fak", "admin", "bu", "nbu")

M201 = "Merkblatt 2.01, 1.1.2026"
M204 = "Art. 34d AHVV; Merkblatt 2.04, 1.1.2025"
M207 = "Merkblatt 2.07, 1.1.2026"
ALV = "BSV, Beitragssätze 2026"
BVG26 = "BSV, BVG-Masszahlen 2025/26"
B27 = "Bundesrat, Beträge ab 1.1.2027 (2.10.2026)"
UVG = "Merkblatt 6.05, 1.1.2025 (Wert 2025, unverändert gemeldet)"
SPORT = "Art. 2 UVV; Merkblatt Swiss Olympic 2026"
FAK = "Merkblatt 6.08, 1.1.2025"
KASSE = N_("Ausgleichskasse, Familienausgleichskasse oder Unfallversicherer")

# year -> key -> (value as text, source); "" for the values the association has to fill in
DEFAULTS: dict[int, dict[str, tuple[str, str]]] = {
    2026: {
        "ahv_employee": ("5.3", M201), "ahv_employer": ("5.3", M201),
        "alv_employee": ("1.1", ALV), "alv_employer": ("1.1", ALV), "alv_ceiling": ("148200", ALV),
        "small_wage_limit": ("2500", M204),
        "pensioner_allowance": ("16800", M201),
        "bgsa_person": ("22680", M207), "bgsa_total": ("60480", M207), "bgsa_tax": ("5", M207),
        "bvg_threshold": ("22680", BVG26),
        "uvg_max": ("148200", UVG),
        "sport_uvg_limit": ("10080", SPORT),
        "fak_threshold": ("7560", FAK),
        **{k: ("", KASSE) for k in OWN},
    },
    2027: {
        "ahv_employee": ("5.3", M201 + ", 2027 angenommen"), "ahv_employer": ("5.3", M201 + ", 2027 angenommen"),
        "alv_employee": ("1.1", ALV + ", 2027 angenommen"), "alv_employer": ("1.1", ALV + ", 2027 angenommen"),
        "alv_ceiling": ("148200", ALV + ", 2027 angenommen"),
        "small_wage_limit": ("2500", M204 + "; " + B27),
        "pensioner_allowance": ("16800", M201 + ", 2027 angenommen"),
        "bgsa_person": ("23040", B27 + " (= BVG-Eintrittsschwelle)"),
        "bgsa_total": ("61440", B27 + " (abgeleitet: 2 × 2'560 × 12)"),
        "bgsa_tax": ("5", M207),
        "bvg_threshold": ("23040", B27),
        "uvg_max": ("148200", UVG + ", 2027 nicht geprüft"),
        "sport_uvg_limit": ("10240", SPORT + " (abgeleitet: 2/3 × 1'280 × 12)"),
        "fak_threshold": ("7680", FAK + " (abgeleitet: 1'280 × 12 / 2)"),
        **{k: ("", KASSE) for k in OWN},
    },
}
MAX_VALUE = Decimal("10000000")


@dataclass
class Rates:
    year: int
    values: dict[str, Decimal | None]     # None: not filled in
    sources: dict[str, str]
    based_on: str                         # "defaults 2027", "2026": where the values came from
    stored: bool = False                  # the year's file exists
    copied: bool = False                  # no defaults for the year: last year's values, to be checked
    raw: dict = field(default_factory=dict)

    def get(self, key: str) -> Decimal:
        """The value, 0 when it is not filled in (the payslip then warns ``rates_missing``)."""
        return self.values.get(key) or Decimal(0)

    def missing(self, keys) -> list[str]:
        return [k for k in keys if self.values.get(k) is None]

    def snapshot(self) -> dict:
        return {k: (f"{v}" if v is not None else "") for k, v in self.values.items()}


def _number(value, key: str) -> Decimal | None:
    text = str("" if value is None else value).strip().replace("'", "").replace("’", "")
    if not text:
        return None
    try:
        d = Decimal(text.replace(",", "."))
    except InvalidOperation:
        raise UserError(_("Ungültiger Wert für %(field)s: %(value)s", field=_(FIELDS[key][0]), value=text[:20])) from None
    if not d.is_finite() or d < 0 or d > MAX_VALUE or (FIELDS[key][1] == "pct" and d > 100):
        raise UserError(_("Ungültiger Wert für %(field)s: %(value)s", field=_(FIELDS[key][0]), value=text[:20]))
    return d


def default_year(year: int) -> int | None:
    """The year of the shipped defaults to use: the year itself, else the latest one before it."""
    years = sorted(y for y in DEFAULTS if y <= year)
    return years[-1] if years else (min(DEFAULTS) if DEFAULTS else None)


def defaults(year: int) -> Rates:
    base = default_year(year)
    table = DEFAULTS[base]
    return Rates(year, {k: _number(v, k) for k, (v, __) in table.items()}, {k: s for k, (__, s) in table.items()},
                 f"defaults {base}", copied=base != year)


def _path(year: int) -> str:
    return f"{DIR}/{int(year)}.yaml"


def get(repo: DataRepo, year: int) -> Rates:
    """The rates of a calendar year: its file, else last year's file (copied, to be checked), else
    the shipped defaults (copied when they are of an earlier year)."""
    year = int(year)
    rec = repo.read_data(_path(year), numbers=False)
    if isinstance(rec, dict):
        values = rec.get("values") or {}
        out = Rates(year, {k: _number(values.get(k), k) for k in FIELDS}, dict(rec.get("sources") or {}),
                    str(rec.get("based_on") or ""), stored=True, copied=bool(rec.get("copied")), raw=rec)
        return out
    if year not in DEFAULTS:
        prev = repo.read_data(_path(year - 1), numbers=False)
        if isinstance(prev, dict):
            values = prev.get("values") or {}
            return Rates(year, {k: _number(values.get(k), k) for k in FIELDS}, dict(prev.get("sources") or {}),
                         str(year - 1), copied=True)
    return defaults(year)


def save(repo: DataRepo, year: int, values: dict | None = None, *, restore: bool = False) -> Rates:
    """Store the year's rates (inside ``repo.write``): the given values over what is there (or the
    defaults/last year's); ``restore``: back to the shipped defaults (the association's own rates
    are kept, they have no default)."""
    year = int(year)
    if year < 2000 or year > dt.date.today().year + 2:
        raise UserError(_("Ungültiges Jahr"))
    current = get(repo, year)
    base = defaults(year) if restore else current
    merged = {k: base.values.get(k) for k in FIELDS}
    sources = {k: base.sources.get(k, "") for k in FIELDS}
    if restore:
        for k in OWN:
            merged[k] = current.values.get(k)
            sources[k] = current.sources.get(k) or sources[k]
    for k, v in (values or {}).items():
        if k not in FIELDS:
            continue
        new = _number(v, k)
        if new != merged.get(k):
            merged[k] = new
            sources[k] = f"von Hand geändert am {dt.date.today():%d.%m.%Y}"   # data, like a commit message: German
    rec = {"year": year, "based_on": base.based_on, "copied": base.copied,
           "values": {k: (f"{v}" if v is not None else "") for k, v in merged.items()}, "sources": sources}
    repo.write_data(_path(year), rec, header=f"Sätze und Grenzen {year} (Modul employment)")
    return get(repo, year)
