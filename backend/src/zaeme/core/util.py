"""Small helpers: money, dates, fiscal years, slugs, ISO 11649 references."""

from __future__ import annotations

import datetime as dt
import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .errors import UserError
from .i18n import _

CENT = Decimal("0.01")


def to_money(value) -> Decimal:
    """Parse user input like "1'234.50", "1234,5" or "12" into a Decimal (2 places)."""
    if isinstance(value, Decimal):
        d = value
    else:
        s = str("" if value is None else value).strip().replace("'", "").replace("’", "").replace(" ", "")
        if s.count(",") == 1 and "." not in s:
            s = s.replace(",", ".")
        try:
            d = Decimal(s)
        except InvalidOperation as exc:
            raise UserError(_("Ungültiger Betrag: %(value)r", value=value)) from exc
    try:
        if not d.is_finite():
            raise InvalidOperation
        return d.quantize(CENT, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:  # NaN, Infinity, 1e999999
        raise UserError(_("Ungültiger Betrag: %(value)r", value=value)) from exc


def bean_text(text) -> str:
    """Text safe inside a beancount string literal: one line, no backslash, no double quote."""
    text = " ".join(str(text or "").split())
    return text.replace("\\", "/").replace('"', "'")


CURRENCY = re.compile(r"[A-Z]{3}")


def csv_cell(value) -> str:
    """A CSV value that a spreadsheet does not run as a formula (=, +, -, @ …)."""
    text = "" if value is None else str(value)
    if text and text[0] in "=+-@\t\r" and not re.fullmatch(r"-?\d+(\.\d+)?", text):
        return "'" + text
    return text


def fmt_money(value, currency: str | None = None, blank_zero: bool = False) -> str:
    """Swiss formatting: 1'234.50 (apostrophe as thousands separator)."""
    if value is None:
        return ""
    d = to_money(value)
    if blank_zero and d == 0:
        return ""
    sign = "-" if d < 0 else ""
    whole, frac = f"{abs(d):.2f}".split(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    out = f"{sign}{"'".join(groups)}.{frac}"
    return f"{out} {currency}" if currency else out


def parse_date(value) -> dt.date | None:
    if value in (None, ""):
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise UserError(_("Ungültiges Datum: %(value)r (erwartet JJJJ-MM-TT oder TT.MM.JJJJ)", value=value))


def fmt_date(value) -> str:
    d = parse_date(value) if not isinstance(value, dt.date) else value
    return d.strftime("%d.%m.%Y") if d else ""


def fiscal_year(day: dt.date, start_month: int = 1) -> tuple[dt.date, dt.date, str]:
    """Return (first_day, last_day, label) of the fiscal year containing `day`."""
    year = day.year if day.month >= start_month else day.year - 1
    start = dt.date(year, start_month, 1)
    if start_month == 1:
        end = dt.date(year, 12, 31)
        label = str(year)
    else:
        end = dt.date(year + 1, start_month, 1) - dt.timedelta(days=1)
        label = f"{year}/{str(year + 1)[-2:]}"
    return start, end, label


def fiscal_year_by_label(label: str, start_month: int = 1) -> tuple[dt.date, dt.date, str]:
    try:
        return fiscal_year(dt.date(int(str(label).split("/")[0]), start_month, 1), start_month)
    except ValueError as exc:  # not a number, or year 0 / 10000
        raise UserError(_("Ungültiges Geschäftsjahr: %(label)s", label=str(label)[:20])) from exc


_TRANSLIT = {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}


def ascii_slug(text: str, sep: str = "-") -> str:
    """'Mitgliederbeiträge & Spenden' -> 'Mitgliederbeitraege-Spenden'."""
    for k, v in _TRANSLIT.items():
        text = text.replace(k, v)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    parts = re.findall(r"[A-Za-z0-9]+", text)
    return sep.join(p[:1].upper() + p[1:] for p in parts)


def safe_filename(name: str) -> str:
    base, _, ext = (name or "beleg").rpartition(".")
    if not base:
        base, ext = ext, ""
    slug = ascii_slug(base, "_")[:60] or "beleg"
    ext = re.sub(r"[^A-Za-z0-9]", "", ext)[:8].lower()
    return f"{slug}.{ext}" if ext else slug


# ---------------------------------------------------------------- ISO 11649 (SCOR)

def _iso7064_mod97(s: str) -> int:
    digits = "".join(str(int(c, 36)) for c in s)
    return int(digits) % 97


def scor_reference(core: str) -> str:
    """Build an ISO 11649 creditor reference ("RF..") from an alphanumeric core."""
    core = re.sub(r"[^A-Za-z0-9]", "", core).upper()
    if not 1 <= len(core) <= 21:
        raise UserError(_("Referenz-Kern muss 1-21 alphanumerische Zeichen haben"))
    check = 98 - _iso7064_mod97(core + "RF00")
    return f"RF{check:02d}{core}"


def scor_valid(ref: str) -> bool:
    ref = ref.replace(" ", "").upper()
    if not ref.startswith("RF") or len(ref) < 5 or not ref.isascii() or not ref.isalnum():
        return False
    return _iso7064_mod97(ref[4:] + ref[:4]) == 1


# ---------------------------------------------------------------- Swiss QR reference (QRR)

def qr_reference(invoice_number: str) -> str:
    """27-digit QR reference (for a QR-IBAN) derived from the invoice number, mod 10 recursive check digit."""
    from stdnum.ch import esr

    digits = re.sub(r"\D", "", invoice_number).rjust(26, "0")[-26:]
    return digits + esr.calc_check_digit(digits)
