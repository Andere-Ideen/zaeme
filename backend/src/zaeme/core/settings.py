"""The association's settings (``settings.yaml`` in the data repository).

These are versioned with the data and edited by the board in the app. They are different from
the instance configuration (``zaeme.config``: data directory, secrets, SMTP …), which belongs to
whoever runs the server.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, ValidationInfo, field_validator, model_serializer, model_validator

from .errors import UserError
from .i18n import LANGUAGES, _
from .util import CURRENCY, to_money

CATEGORY_KEY = re.compile(r"[^\W_][\w-]{0,39}")  # no dots or slashes: used in group paths
FIELD_KEY = re.compile(r"[a-z][a-z0-9_]{0,39}")    # custom member field: the key in the member file
FIELD_TYPES = ("text", "number", "date", "choice")
MAJORITIES = ("present", "cast", "two_thirds")   # general assembly (module "assembly")
STATUTES_DOCUMENT = "/api/documents/statutes"    # statutes link to the current statutes (module "documents")
MAX_FIELDS = 30
PROJECT_KEY = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")   # project: the beancount tag is #projekt-<key>
MAX_PROJECTS = 200


class Category(BaseModel):
    model_config = ConfigDict(extra="allow")
    label: str
    fee: str = "0.00"
    household: bool = False   # the fee is per household, not per member (module "households")

    @field_validator("fee", mode="before")
    @classmethod
    def _money(cls, v: Any) -> str:
        return str(to_money(v if v not in (None, "") else 0))

    @model_serializer(mode="wrap")
    def _dump(self, handler) -> dict:
        out = handler(self)
        if not out.get("household"):   # settings.yaml only names the household categories
            out.pop("household", None)
        return out


class MemberField(BaseModel):
    """A custom member field (instrument, licence number, T-shirt size …), stored per member under
    ``custom.<key>``. Removing the definition keeps the stored values."""

    model_config = ConfigDict(extra="allow")
    key: str
    label: str
    type: str = "text"
    options: list[str] = Field(default_factory=list)   # only for "choice"
    member_visible: bool = False    # the member sees the value in self service
    member_editable: bool = False   # … and may change it (implies visible)

    @field_validator("key")
    @classmethod
    def _key(cls, v: str) -> str:
        v = (v or "").strip()
        if not FIELD_KEY.fullmatch(v):
            raise UserError(_("Ungültiger Feld-Schlüssel %(key)s (Kleinbuchstaben, Ziffern und _)", key=v))
        return v

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = (v or "").strip()
        if not v or len(v) > 80:
            raise UserError(_("Jedes Zusatzfeld braucht eine Bezeichnung (höchstens 80 Zeichen)"))
        return v

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        if v not in FIELD_TYPES:
            raise UserError(_("Unbekannter Feldtyp %(type)s", type=v))
        return v

    @field_validator("options", mode="before")
    @classmethod
    def _options(cls, v: Any) -> list[str]:
        out: list[str] = []
        for o in v or []:
            o = str(o).strip()
            if o and o not in out:
                out.append(o[:80])
        return out[:50]

    @model_validator(mode="after")
    def _consistent(self) -> "MemberField":
        if self.type == "choice" and not self.options:
            raise UserError(_("Das Auswahlfeld %(label)s braucht mindestens eine Auswahl", label=self.label))
        if self.type != "choice":
            self.options = []
        if self.member_editable:
            self.member_visible = True
        return self


class Project(BaseModel):
    """A cost centre / project (an event, a section, a fund). Bookings carry it as the beancount tag
    ``#projekt-<key>``; a project that is no longer active stays in the reports but is not offered
    for new bookings."""

    model_config = ConfigDict(extra="allow")
    key: str
    label: str
    active: bool = True

    @field_validator("key")
    @classmethod
    def _key(cls, v: str) -> str:
        v = (v or "").strip()
        if not PROJECT_KEY.fullmatch(v):
            raise UserError(_("Ungültiger Projekt-Schlüssel %(key)s (Kleinbuchstaben, Ziffern und -)", key=v))
        return v

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = (v or "").strip()
        if not v or len(v) > 80:
            raise UserError(_("Jedes Projekt braucht eine Bezeichnung (höchstens 80 Zeichen)"))
        return v


class SupporterLevel(BaseModel):
    """A supporter status of the donations module: who gave at least ``amount`` within the last
    ``months`` (only donations on ``project``, when one is set) has it (``donations.core.supporter``)."""

    model_config = ConfigDict(extra="allow")
    key: str
    label: str
    amount: str
    months: int = Field(12, ge=1, le=120)
    project: str = ""

    @field_validator("key")
    @classmethod
    def _key(cls, v: str) -> str:
        v = (v or "").strip()
        if not PROJECT_KEY.fullmatch(v):
            raise UserError(_("Ungültiger Schlüssel %(key)s (Kleinbuchstaben, Ziffern und -)", key=v))
        return v

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = (v or "").strip()
        if not v or len(v) > 80:
            raise UserError(_("Jede Stufe braucht eine Bezeichnung (höchstens 80 Zeichen)"))
        return v

    @field_validator("amount", mode="before")
    @classmethod
    def _amount(cls, v) -> str:
        from .util import to_money
        try:
            value = to_money(str(v) if v is not None else "")
        except (UserError, ArithmeticError, ValueError):
            value = None
        if value is None or value <= 0:
            raise UserError(_("Der Mindestbetrag einer Stufe muss grösser als 0 sein."))
        return f"{value:.2f}"


MAX_LEVELS = 20


class AssociationSettings(BaseModel):
    """Validated settings. Unknown keys are kept, so older or newer versions don't lose data."""

    model_config = ConfigDict(extra="allow")

    name: str = ""
    language: str = "de"
    street: str = ""
    house_no: str = ""
    postcode: str = ""
    city: str = ""
    country: str = "CH"
    email: str = ""
    iban: str = ""
    currency: str = "CHF"
    fiscal_year_start_month: int = Field(1, ge=1, le=12)
    resignation_notice_months: int = Field(6, ge=0, le=6)
    categories: dict[str, Category] = Field(default_factory=dict)
    commercial_register: bool = False
    member_retention_years: int = Field(5, ge=0)
    closed_through: str | None = None
    bank_accounts: dict[str, str] = Field(default_factory=dict)
    git_remote: str = ""
    git_auto_push: bool = False
    envelope_window: str = "right"      # address window of the envelope (SN 010130): right or left
    applications_open: bool = False     # older data directories without ``modules``: read by modules.chosen()
    modules: dict[str, bool] | None = None   # optional modules switched on; None = all (older data)
    statutes_url: str = ""
    privacy_url: str = ""
    member_fields: list[MemberField] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)   # cost centres, see core/projects.py
    assembly_notice_days: int = Field(20, ge=0, le=180)   # invitation to the general assembly: days ahead
    assembly_majority: str = "present"   # Art. 67 Abs. 2 ZGB; statutes may say "cast" or "two_thirds"
    donation_exemption: str = Field("", max_length=2000)   # tax exemption text on donation receipts (module "donations")
    donation_signer: str = Field("", max_length=200)       # name and function under the receipt
    event_signup_retention_days: int = Field(30, ge=0, le=365)   # module "events": non-members' sign-ups, days after the event
    supporter_levels: list[SupporterLevel] = Field(default_factory=list)   # module "donations": supporter status

    @field_validator("assembly_majority")
    @classmethod
    def _majority(cls, v: str) -> str:
        if v not in MAJORITIES:
            raise UserError(_("Unbekanntes Mehr."))
        return v

    @field_validator("envelope_window")
    @classmethod
    def _window(cls, v: str) -> str:
        return v if v in ("right", "left") else "right"

    @field_validator("language")
    @classmethod
    def _lang(cls, v: str) -> str:
        v = (v or "").strip().lower()[:2]
        return v if v in LANGUAGES else "de"

    @field_validator("currency")
    @classmethod
    def _currency(cls, v: str) -> str:
        v = (v or "").strip().upper()
        if not CURRENCY.fullmatch(v):
            raise UserError(_("Ungültige Währung %(currency)s", currency=v))
        return v

    @field_validator("statutes_url", "privacy_url")
    @classmethod
    def _url(cls, v: str, info: ValidationInfo) -> str:
        v = (v or "").strip()
        if info.field_name == "statutes_url" and v == STATUTES_DOCUMENT:   # the current statutes (module "documents")
            return v
        if v and not v.startswith(("https://", "http://")):
            raise UserError(_("Links müssen mit https:// beginnen"))
        return v

    @field_validator("closed_through", mode="before")
    @classmethod
    def _date(cls, v: Any) -> str | None:
        return str(v) if v else None

    @field_validator("categories")
    @classmethod
    def _cats(cls, v: dict) -> dict:
        if not v:
            raise UserError(_("Mindestens eine Mitgliederkategorie ist nötig"))
        for key in v:
            if not CATEGORY_KEY.fullmatch(key):
                raise UserError(_("Ungültiger Kategorie-Schlüssel %(key)s", key=key))
        return v

    @field_validator("member_fields", "projects", mode="before")
    @classmethod
    def _no_fields(cls, v: Any) -> Any:
        return v or []

    @field_validator("member_fields")
    @classmethod
    def _fields(cls, v: list[MemberField]) -> list[MemberField]:
        keys = [f.key for f in v]
        dup = next((k for k in keys if keys.count(k) > 1), None)
        if dup:
            raise UserError(_("Der Feld-Schlüssel %(key)s kommt doppelt vor", key=dup))
        if len(v) > MAX_FIELDS:
            raise UserError(_("Höchstens %(n)s Zusatzfelder", n=MAX_FIELDS))
        return v


    @field_validator("projects")
    @classmethod
    def _projects(cls, v: list[Project]) -> list[Project]:
        keys = [p.key for p in v]
        dup = next((k for k in keys if keys.count(k) > 1), None)
        if dup:
            raise UserError(_("Der Projekt-Schlüssel %(key)s kommt doppelt vor", key=dup))
        if len(v) > MAX_PROJECTS:
            raise UserError(_("Höchstens %(n)s Projekte", n=MAX_PROJECTS))
        return v

    @field_validator("supporter_levels")
    @classmethod
    def _levels(cls, v: list[SupporterLevel]) -> list[SupporterLevel]:
        keys = [x.key for x in v]
        dup = next((k for k in keys if keys.count(k) > 1), None)
        if dup:
            raise UserError(_("Der Schlüssel %(key)s kommt doppelt vor", key=dup))
        if len(v) > MAX_LEVELS:
            raise UserError(_("Höchstens %(n)s Stufen", n=MAX_LEVELS))
        return v


def validate(data: dict) -> dict:
    """Return the cleaned settings or raise ``UserError`` with a readable message."""
    try:
        return AssociationSettings.model_validate(data).model_dump(mode="json")
    except ValidationError as exc:
        msgs = []
        for err in exc.errors():
            where = ".".join(str(p) for p in err.get("loc", ()))
            msg = err.get("msg", "")
            msg = msg.removeprefix("Value error, ")
            msgs.append(f"{where}: {msg}" if where else msg)
        raise UserError("; ".join(msgs)) from None
