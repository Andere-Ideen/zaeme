"""Members (Vereinsmitglieder) stored as one YAML file per member (``members/M0001.yaml``)."""

from __future__ import annotations

import calendar
import datetime as dt
import re
import unicodedata
from decimal import Decimal

from stdnum import iban as std_iban

from . import i18n
from .errors import UserError
from .i18n import N_, _
from .repo import DataRepo
from .util import parse_date

STATUSES = {
    "applicant": N_("Beitritt beantragt"),
    "active": N_("Mitglied"),
    "resigning": N_("Austritt erklärt"),
    "resigned": N_("Ausgetreten"),
    "excluded": N_("Ausgeschlossen"),
    "deceased": N_("Verstorben"),
    # not a member: someone who works for the association, lent it money or is paid back by it
    # (a login for expense claims and work bills); never counted, invoiced, invited or in a group
    "external": N_("Extern (kein Mitglied)"),
}
CURRENT = ("active", "resigning")
EXTERNAL = "external"

# (key, label, input type) – what a member may change about themselves
SELF_FIELDS = [
    ("first_name", N_("Vorname"), "text"),
    ("last_name", N_("Nachname"), "text"),
    ("street", N_("Strasse"), "text"),
    ("house_no", N_("Nr."), "text"),
    ("postcode", N_("PLZ"), "text"),
    ("city", N_("Ort"), "text"),
    ("country", N_("Land"), "text"),
    ("email", N_("E-Mail"), "email"),
    ("phone", N_("Telefon"), "tel"),
    ("iban", N_("IBAN für Spesen-Rückzahlungen"), "text"),
    ("birthdate", N_("Geburtsdatum"), "date"),
    ("language", N_("Sprache für Briefe und E-Mails"), "language"),
    ("no_group_mail", N_("Keine Rundschreiben per E-Mail"), "flag"),
]
# fields only the board may change (membership relationship)
BOARD_FIELDS = [
    ("category", N_("Kategorie"), "category"),
    ("status", N_("Status"), "status"),
    ("joined", N_("Eintritt"), "date"),
    ("left", N_("Austritt"), "date"),
    ("function", N_("Funktion (z.B. Präsident/in)"), "text"),
    ("no_reminders", N_("Keine Mahnungen"), "flag"),
    ("notes", N_("Interne Notizen (Vorstand)"), "textarea"),
]
REQUIRED = ("first_name", "last_name")
DATE_FIELDS = {"birthdate", "joined", "left", "resignation_declared"}
FLAG_FIELDS = {"no_reminders", "no_group_mail"}


CUSTOM = "custom"           # custom field values: ``{"custom": {"instrument": "Trompete"}}``
CUSTOM_PREFIX = "custom."   # … and their names in forms, the CSV export and the CSV import
NUMBER = re.compile(r"[+-]?\d{1,30}(?:\.\d{1,30})?")


class MemberError(UserError):
    pass


def custom_fields(settings: dict, scope: str = "board") -> list[dict]:
    """The custom member fields defined in the settings. ``scope``: "board" (all), "self" (those the
    member sees) or "edit" (those the member may change)."""
    defs = [f for f in settings.get("member_fields") or [] if isinstance(f, dict) and f.get("key")]
    if scope == "self":
        return [f for f in defs if f.get("member_visible") or f.get("member_editable")]
    if scope == "edit":
        return [f for f in defs if f.get("member_editable")]
    return defs


def field_key(label: str, taken=()) -> str:
    """A key for a new custom field from its label: "T-Shirt-Grösse" → "t_shirt_groesse"."""
    text = label.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    key = re.sub(r"[^a-z0-9]+", "_", text).strip("_")[:30] or "feld"
    if not key[0].isalpha():
        key = "f_" + key
    out, n = key, 2
    while out in taken:
        out, n = f"{key}_{n}", n + 1
    return out


def custom_value(field: dict, value, current: str = "") -> str:
    """Check and normalise one custom field value ("" = no value)."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise MemberError(_("Ungültiger Wert im Feld %(field)s", field=field["label"]))
    value = value.strip()
    if not value:
        return ""
    # a value stored before the type or the options changed may stay as it is (saving the form
    # sends it back unchanged)
    if value == current:
        return value
    if len(value) > 500:
        raise MemberError(_("Feld %(field)s ist zu lang", field=field["label"]))
    typ = field.get("type", "text")
    if typ == "number":
        plain = re.sub(r"[\s'’]", "", value).replace(",", ".")
        if not NUMBER.fullmatch(plain):   # no exponents: "1e999999" would become a million digits
            raise MemberError(_("Im Feld %(field)s bitte eine Zahl eingeben", field=field["label"]))
        return str(Decimal(plain))
    if typ == "date":
        return parse_date(value).isoformat()
    if typ == "choice" and value not in (field.get("options") or []):
        raise MemberError(_("Ungültige Auswahl im Feld %(field)s", field=field["label"]))
    return value


def valid_email(value: str) -> bool:
    return len(value) <= 200 and bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value))


def full_name(m: dict | None) -> str:
    if not m:
        return ""
    return f"{m.get('first_name', '')} {m.get('last_name', '')}".strip()


def add_months(day: dt.date, months: int) -> dt.date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    return dt.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def resignation_effective(declared: dt.date, notice_months: int = 6,
                          period_end_month: int = 12) -> dt.date:
    """Effective date of a resignation under Art. 70 Abs. 2 ZGB.

    Resignation is always possible with ``notice_months`` notice to the end of
    the calendar year (or administrative period ending in ``period_end_month``).
    With ``notice_months == 0`` (statutes allow leaving at any time) it is
    effective immediately.
    """
    if notice_months <= 0:
        return declared
    year = declared.year
    while True:
        end = dt.date(year, period_end_month, calendar.monthrange(year, period_end_month)[1])
        latest = add_months(end + dt.timedelta(days=1), -notice_months) - dt.timedelta(days=1)
        if declared <= latest:
            return end
        year += 1


class Members:
    def __init__(self, repo: DataRepo):
        self.repo = repo
        self.dir = repo.path / "members"

    def all(self) -> list[dict]:
        out = []
        for p in self.repo.data_files("members", pattern="M*"):
            m = self.repo.read_data("members", p.name, numbers=False)
            if isinstance(m, dict) and m:
                out.append(m)
        return sorted(out, key=lambda m: (m.get("last_name", "").lower(), m.get("first_name", "").lower()))

    def get(self, member_id: str) -> dict | None:
        if not member_id or not re.fullmatch(r"M\d{4,6}", member_id):
            return None
        # a member file has no numbers: "house_no: 12" or "postcode: 3000" typed by hand is text
        m = self.repo.read_data("members", f"{member_id}.yaml", numbers=False)
        return m if isinstance(m, dict) else None

    def some(self, member_ids) -> dict[str, dict]:
        """The members with these IDs (one file each, not the whole directory); unknown ones are left out."""
        out = {}
        for mid in dict.fromkeys(member_ids):
            m = self.get(mid) if isinstance(mid, str) else None
            if m:
                out[mid] = m
        return out

    def by_email(self, email: str, exclude: str | None = None) -> dict | None:
        """The member with this e-mail address (other than ``exclude``), if any."""
        email = (email or "").strip().lower()
        return next((m for m in self.all() if email and m.get("email", "").lower() == email
                     and m.get("id") != exclude), None)

    def next_id(self) -> str:
        nums = [int(p.stem[1:]) for p in self.repo.data_files("members", pattern="M*") if p.stem[1:].isdigit()]
        return f"M{(max(nums) + 1) if nums else 1:04d}"

    def current(self, on: dt.date | None = None) -> list[dict]:
        on = on or dt.date.today()
        out = []
        for m in self.all():
            status = m.get("status")
            joined, left = parse_date(m.get("joined")), parse_date(m.get("left"))
            if status in ("applicant", EXTERNAL) or (status not in CURRENT and not left):
                continue
            if joined and joined > on or left and left < on:
                continue
            out.append(m)
        return out

    def externals(self, on: dt.date | None = None) -> list[dict]:
        """External people (status ``external``) whose work with the association has not ended."""
        on = on or dt.date.today()
        return [m for m in self.all() if m.get("status") == EXTERNAL
                and not ((left := parse_date(m.get("left"))) and left < on)]

    def _clean(self, data: dict, allowed: set[str]) -> dict:
        cats = self.repo.settings.get("categories", {})
        out = {}
        for key, value in data.items():
            if key not in allowed:
                continue
            if key not in FLAG_FIELDS and value is not None and not isinstance(value, str):
                raise MemberError(_("Ungültiger Wert im Feld %(field)s", field=key))
            value = (value or "").strip() if isinstance(value, str) else value
            if key == "language":
                value = i18n.normalize(value) or ""
            if key in FLAG_FIELDS:
                value = value in (True, "1", "true", "on", "yes")
            if key in DATE_FIELDS and value:
                value = parse_date(value).isoformat()
            if key == "email" and value and not valid_email(value):
                raise MemberError(_("Ungültige E-Mail-Adresse"))
            if key == "country" and value:
                value = value.upper()
                if not re.fullmatch(r"[A-Z]{2}", value):
                    raise MemberError(_("Land bitte als zweistelligen Code angeben (z.B. CH, DE, FR)"))
            if key == "iban" and value:
                value = re.sub(r"\s+", "", value).upper()
                if not std_iban.is_valid(value):
                    raise MemberError(_("Ungültige IBAN"))
            if key == "category" and value and value not in cats:
                raise MemberError(_("Unbekannte Mitgliederkategorie"))
            if key == "status" and value not in STATUSES:
                raise MemberError(_("Unbekannter Status"))
            if isinstance(value, str) and len(value) > 2000:
                raise MemberError(_("Feld %(field)s ist zu lang", field=key))
            out[key] = value
        return out

    @staticmethod
    def _set_custom(m: dict, data: dict, defs: list[dict]) -> list[str]:
        """Take the custom fields in ``defs`` from ``data`` (``custom.<key>``) into ``m``; returns the
        changed ones. Fields not in ``data`` and values of fields no longer defined stay."""
        values = dict(m.get(CUSTOM) or {})
        changed = []
        for f in defs:
            name = CUSTOM_PREFIX + f["key"]
            if name not in data:
                continue
            old = str(values.get(f["key"], ""))
            new = custom_value(f, data[name], old)
            if new != old:
                changed.append(name)
            if new:
                values[f["key"]] = new
            else:
                values.pop(f["key"], None)
        if values:
            m[CUSTOM] = values
        else:
            m.pop(CUSTOM, None)
        return changed

    def create(self, data: dict) -> dict:
        allowed = {k for k, __, ___ in SELF_FIELDS + BOARD_FIELDS}
        m = {"id": self.next_id(), "status": "active", "country": "CH",
             "joined": dt.date.today().isoformat(), "category": next(iter(self.repo.settings["categories"]), "")}
        m.update(self._clean(data, allowed))
        if m.get("status") == EXTERNAL and "category" not in data:
            m["category"] = ""      # no membership, so no fee category
        self._set_custom(m, data, custom_fields(self.repo.settings))
        for key in REQUIRED:
            if not m.get(key):
                raise MemberError(_("Vor- und Nachname sind Pflichtfelder"))
        if m.get("email") and self.by_email(m["email"]):
            raise MemberError(_("Diese E-Mail-Adresse wird bereits von einem anderen Mitglied verwendet"))
        m["created"] = dt.datetime.now().isoformat(timespec="seconds")
        self.repo.write_data(f"members/{m['id']}.yaml", m)
        return m

    def update(self, member_id: str, data: dict, board: bool = False) -> tuple[dict, list[str]]:
        m = self.get(member_id)
        if not m:
            raise MemberError(_("Mitglied nicht gefunden"))
        fields = SELF_FIELDS + (BOARD_FIELDS if board else [])
        changes = self._clean(data, {k for k, __, ___ in fields})
        if "email" in changes and changes["email"]:
            if self.by_email(changes["email"], exclude=member_id):
                raise MemberError(_("Diese E-Mail-Adresse wird bereits verwendet"))
        changed = [k for k, v in changes.items() if (m.get(k) or "") != (v or "")]
        m.update(changes)
        changed += self._set_custom(m, data, custom_fields(self.repo.settings, "board" if board else "edit"))
        for key in REQUIRED:
            if not m.get(key):
                raise MemberError(_("Vor- und Nachname sind Pflichtfelder"))
        if changed:
            m["updated"] = dt.datetime.now().isoformat(timespec="seconds")
            self.repo.write_data(f"members/{member_id}.yaml", m)
        return m, changed

    def declare_resignation(self, member_id: str, declared: dt.date | None = None) -> dict:
        m = self.get(member_id)
        if not m:
            raise MemberError(_("Mitglied nicht gefunden"))
        if m.get("status") != "active":
            raise MemberError(_("Der Austritt wurde bereits erklärt oder die Mitgliedschaft ist beendet"))
        declared = declared or dt.date.today()
        cfg = self.repo.settings
        start_month = int(cfg.get("fiscal_year_start_month", 1))
        end_month = 12 if start_month == 1 else start_month - 1
        effective = resignation_effective(declared, int(cfg.get("resignation_notice_months", 6)), end_month)
        m.update(status="resigning", resignation_declared=declared.isoformat(), left=effective.isoformat())
        self.repo.write_data(f"members/{member_id}.yaml", m)
        return m

    def finalize_resignations(self, today: dt.date | None = None) -> list[str]:
        """Set status 'resigned' for members whose leaving date has passed."""
        today = today or dt.date.today()
        done = []
        for m in self.all():
            left = parse_date(m.get("left"))
            if m.get("status") == "resigning" and left and left < today:
                m["status"] = "resigned"
                self.repo.write_data(f"members/{m['id']}.yaml", m)
                done.append(m["id"])
        return done

    def purgeable(self, today: dt.date | None = None) -> list[dict]:
        """Former members whose data may be deleted (retention period over)."""
        today = today or dt.date.today()
        years = int(self.repo.settings.get("member_retention_years", 5))
        return [m for m in self.all() if self._purgeable(m, years, today)]

    def is_purgeable(self, member: dict | None, today: dt.date | None = None) -> bool:
        """Is this one former member's retention period over (as ``purgeable()``, without reading the others)?"""
        years = int(self.repo.settings.get("member_retention_years", 5))
        return bool(member) and self._purgeable(member, years, today or dt.date.today())

    @staticmethod
    def _purgeable(m: dict, years: int, today: dt.date) -> bool:
        left = parse_date(m.get("left"))
        return bool(m.get("status") in ("resigned", "excluded", "deceased", EXTERNAL) and left
                    and add_months(left, 12 * years) < today)

    def delete(self, member_id: str) -> None:
        if not self.get(member_id):
            raise MemberError(_("Mitglied nicht gefunden"))
        self.repo.remove_data(f"members/{member_id}.yaml")
