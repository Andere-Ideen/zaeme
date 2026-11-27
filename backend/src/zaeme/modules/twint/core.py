"""TWINT: the association's TWINT codes and the bookings of their payouts.

Zäme cannot make a TWINT code itself: TWINT has no public specification for it. The association
gets its codes (free, it pays per payment) from TWINT's merchant portal, as a QR sticker or a
payment link, or from a provider of TWINT's club offer, one per purpose: a working group, an event,
donations. Each code is entered here as ``twint/T0001.yaml``::

    id: T0001
    name: Kuchenverkauf Jugendchor
    link: https://…            # the payment link; Zäme draws its QR code (or: an image, below)
    image: twint/images/T0001.png   # the sticker as TWINT made it (when there is no link)
    group: jugendchor          # optional: shown on the group's page (module groups)
    event: V2026-03            # optional: shown on the event's page, public with a public event
    account: Income:3400-Erträge-Anlässe   # where its payments go as income
    project: sommerfest        # optional: the project (core/projects.py) of those bookings
    archived: ''               # date: no longer used, kept (bookings refer to it)

TWINT pays out weekly (or daily) one sum per settlement, fees already taken off, and lists what
came in through which code in its payout statement. The treasurer enters a payout from that
statement (``book_payout``): per code the gross amount and the fee, one booking each,
*TWINT clearing account (net) + fees / income of the code (gross)*, with the project of the code
and the statement as voucher. The bank import then books the payout itself, *bank / TWINT
clearing account*; the clearing account (role ``twint``, number 1090) is zero once both are in.
Like every booking, a wrong one is reversed, never changed.
"""

from __future__ import annotations

import datetime as dt
import io
import re
from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import urlsplit

from ...core import i18n, images, projects
from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.ledger import Ledger, LedgerError
from ...core.repo import DataRepo
from ...core.util import parse_date, safe_filename, to_money

DIR = "twint"
IMAGES = "twint/images"
ID = re.compile(r"T\d{4,6}")
KIND = "twint"
NAME_MAX = 120
LINK_MAX = 500
NOTE_MAX = 500
IMAGE_TYPES = {"png", "jpg", "jpeg", "webp", "pdf"}
MAX_IMAGE = 5 * 1024 * 1024
MAX_VOUCHER = 15 * 1024 * 1024
MAX_AMOUNT = Decimal("1000000.00")
MAX_LINES = 200
# the accounts this module opens on first use (by role, then by number): (root, number, label)
CLEARING = ("Assets", "1090", N_("TWINT (Durchlaufkonto)"))
FEES = ("Expenses", "6900", N_("Finanzaufwand und Bankspesen"))
EVENT_INCOME = "3400"


class TwintError(UserError):
    pass


# ---------------------------------------------------------------- codes

def records(repo: DataRepo) -> list[dict]:
    out = [d for p in repo.data_files(DIR, pattern="T*")
           if ID.fullmatch(p.stem) and isinstance(d := repo.read_data(DIR, p.name, numbers=False), dict)]
    return sorted(out, key=lambda d: d.get("id", ""))


def get(repo: DataRepo, code_id: str) -> dict | None:
    if not ID.fullmatch(code_id or ""):
        return None
    d = repo.read_data(DIR, f"{code_id}.yaml", numbers=False)
    return d if isinstance(d, dict) else None


def next_id(repo: DataRepo) -> str:
    nums = [int(d["id"][1:]) for d in records(repo) if ID.fullmatch(d.get("id", ""))]
    return f"T{(max(nums) + 1) if nums else 1:04d}"


def check_link(link: str) -> str:
    """A payment link as TWINT or the provider gave it: https, no spaces, at most 500 characters."""
    link = (link or "").strip()
    if not link:
        return ""
    parts = urlsplit(link)
    if len(link) > LINK_MAX or parts.scheme != "https" or not parts.hostname or any(c.isspace() for c in link):
        raise TwintError(_("Bitte den Zahlungslink so eingeben, wie TWINT ihn gibt (beginnt mit https://)."))
    return link


def check_image(filename: str, data: bytes) -> str:
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    if ext not in IMAGE_TYPES:
        raise TwintError(_("Bitte den TWINT-Code als PNG, JPG, WebP oder PDF hochladen."))
    if not data:
        raise TwintError(_("Die Datei fehlt oder ist leer."))
    if len(data) > MAX_IMAGE:
        raise TwintError(_("Datei zu gross (max. 5 MB)"))
    ext = "jpg" if ext == "jpeg" else ext
    if ext == "pdf":
        ok = data.startswith(b"%PDF-")
    else:   # the content must be the picture the name says (it is drawn on the poster, served as such)
        from PIL import Image, UnidentifiedImageError
        big = False
        try:
            with Image.open(io.BytesIO(data)) as img:
                fmt = (img.format or "").lower()
                # it is decoded for the poster: a huge picture would need too much memory
                big = img.width * img.height > images.MAX_PIXELS
                img.verify()
            ok = {"jpeg": "jpg"}.get(fmt, fmt) == ext
        except Image.DecompressionBombError:   # Pillow's own limit, checked on open
            ok, big = False, True
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
            ok = False
        if big:
            raise TwintError(_("Bild zu gross (max. %(mp)s Megapixel). Bitte ein kleineres Foto hochladen.",
                               mp=images.MAX_PIXELS // 1_000_000))
    if not ok:
        raise TwintError(_("Bitte den TWINT-Code als PNG, JPG, WebP oder PDF hochladen."))
    return ext


def default_account(ledger: Ledger, event: str = "") -> str:
    """Where a new code's payments go when nobody chose: event income for an event's code, else donations."""
    if event:
        try:
            return ledger.by_number(EVENT_INCOME)
        except LedgerError:
            pass
    for role in ("donations", "other_income"):
        try:
            return ledger.account_by_role(role).name
        except LedgerError:
            continue
    income = ledger.accounts(["Income"])
    if not income:
        raise TwintError(_("Im Kontenplan gibt es kein Ertragskonto."))
    return income[0].name


def _income(ledger: Ledger, account: str) -> str:
    acc = ledger.account(account or "")
    if not acc or acc.root != "Income" or acc.closed:
        raise TwintError(_("Bitte ein Ertragskonto wählen."))
    return acc.name


def _clean(repo: DataRepo, ledger: Ledger, data: dict, current: dict) -> dict:
    out = dict(current)
    if "name" in data:
        name = " ".join(str(data["name"] or "").split())
        if not name:
            raise TwintError(_("Bitte einen Namen angeben."))
        if len(name) > NAME_MAX:
            raise TwintError(_("Text zu lang (max. %(n)s Zeichen)", n=NAME_MAX))
        out["name"] = name
    if "link" in data:
        out["link"] = check_link(str(data["link"] or ""))
    if "note" in data:
        note = str(data["note"] or "").strip()
        if len(note) > NOTE_MAX:
            raise TwintError(_("Text zu lang (max. %(n)s Zeichen)", n=NOTE_MAX))
        out["note"] = note
    for key in ("group", "event"):
        if key in data:
            out[key] = str(data[key] or "").strip()
    if "account" in data:
        out["account"] = _income(ledger, str(data["account"] or ""))
    if "project" in data:
        key = str(data["project"] or "").strip()
        # a project closed since keeps its codes (unchanged): a new choice must be an active one
        out["project"] = key if key and key == current.get("project") and _defined(repo.settings, key) \
            else projects.check(repo.settings, key) or ""
    if "archived" in data:
        out["archived"] = dt.date.today().isoformat() if data["archived"] else ""
    return out


def _store_image(repo: DataRepo, code_id: str, filename: str, data: bytes) -> str:
    ext = check_image(filename, data)
    rel = f"{IMAGES}/{code_id}.{ext}"
    for old in repo.file(IMAGES).glob(f"{code_id}.*") if repo.file(IMAGES).is_dir() else []:
        old.unlink()          # the image of a code is replaced, not versioned: it is no voucher
    dest = repo.file(rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return rel


def create(repo: DataRepo, ledger: Ledger, data: dict, *, user: str, filename: str = "", image: bytes = b"") -> dict:
    """A new code (inside ``repo.write``). It needs a link or an image."""
    code_id = next_id(repo)
    base = {"id": code_id, "name": "", "link": "", "image": "", "group": "", "event": "", "project": "",
            "note": "", "archived": "", "created": dt.datetime.now().isoformat(timespec="seconds"), "by": user}
    if not data.get("account"):
        base["account"] = default_account(ledger, str(data.get("event") or ""))
    d = _clean(repo, ledger, {"name": "", **data}, base)
    if filename or image:
        d["image"] = _store_image(repo, code_id, filename, image)
    if not d["link"] and not d["image"]:
        raise TwintError(_("Bitte den Zahlungslink eingeben oder den QR-Code von TWINT hochladen."))
    repo.write_data(f"{DIR}/{code_id}.yaml", d)
    return d


def update(repo: DataRepo, ledger: Ledger, d: dict, data: dict, *, filename: str = "", image: bytes = b"") -> dict:
    new = _clean(repo, ledger, data, d)
    if filename or image:
        new["image"] = _store_image(repo, d["id"], filename, image)
    if not new["link"] and not new["image"]:
        raise TwintError(_("Bitte den Zahlungslink eingeben oder den QR-Code von TWINT hochladen."))
    repo.write_data(f"{DIR}/{d['id']}.yaml", new)
    return new


def for_group(repo: DataRepo, key: str) -> list[dict]:
    return [d for d in records(repo) if key and d.get("group") == key and not d.get("archived")]


def for_event(repo: DataRepo, event_id: str) -> list[dict]:
    return [d for d in records(repo) if event_id and d.get("event") == event_id and not d.get("archived")]


# ---------------------------------------------------------------- QR code

def qr_drawing(link: str, size: float):
    """The QR code of the link as a ReportLab drawing (``size`` in points, square)."""
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing

    widget = QrCodeWidget(link, barLevel="M", barBorder=4)
    x0, y0, x1, y1 = widget.getBounds()
    w, h = x1 - x0, y1 - y0
    drawing = Drawing(size, size, transform=[size / w, 0, 0, size / h, 0, 0])
    drawing.add(widget)
    return drawing


def qr_svg(link: str) -> str:
    from reportlab.graphics import renderSVG

    return renderSVG.drawToString(qr_drawing(link, 240))


def poster(cfg: dict, code: dict, image_path=None) -> bytes:
    """An A4 page to print and put up: the association, the code's name, the QR code and a line on
    how to pay. For a code with only a PDF sticker there is nothing to draw: download that instead."""
    from reportlab.graphics import renderPDF
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen.canvas import Canvas

    from ...core import pdf

    pdf._fonts()
    w, h = A4
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=A4, initialFontName=pdf.FONT)
    c.setTitle(code.get("name", "TWINT"))
    c.setAuthor(cfg.get("name", ""))
    c.setCreator("Zäme")
    with i18n.using(cfg.get("language")):
        c.setFont(pdf.FONT, 14)
        c.drawCentredString(w / 2, h - 30 * mm, cfg.get("name", ""))
        c.setFont(pdf.BOLD, 24)
        c.drawCentredString(w / 2, h - 45 * mm, code.get("name", ""))
        side = 130 * mm
        top = h - 60 * mm
        if code.get("link"):
            renderPDF.draw(qr_drawing(code["link"], side), c, (w - side) / 2, top - side)
        elif image_path is not None:
            c.drawImage(ImageReader(str(image_path)), (w - side) / 2, top - side, side, side,
                        preserveAspectRatio=True, anchor="c", mask="auto")
        c.setFont(pdf.FONT, 13)
        c.drawCentredString(w / 2, top - side - 15 * mm, _("Mit der TWINT-App scannen und bezahlen."))
    c.showPage()
    c.save()
    return buf.getvalue()


# ---------------------------------------------------------------- payouts

def _account(ledger: Ledger, role: str, spec: tuple[str, str, str]) -> str:
    try:
        return ledger.account_by_role(role).name
    except LedgerError:
        pass
    root, number, label = spec
    try:
        return ledger.by_number(number)
    except LedgerError:
        pass
    with i18n.using(ledger.repo.settings.get("language") or i18n.DEFAULT):
        name = ledger.add_account(root, number, _(label), role)
    ledger.load(fresh=True)
    return name


def clearing_account(ledger: Ledger, create: bool = True) -> str | None:
    if not create:
        try:
            return ledger.account_by_role(KIND).name
        except LedgerError:
            try:
                return ledger.by_number(CLEARING[1])
            except LedgerError:
                return None
    return _account(ledger, KIND, CLEARING)


@dataclass
class PayoutLine:
    code: dict
    gross: Decimal
    fee: Decimal


def payout_lines(repo: DataRepo, raw: list[dict]) -> list[PayoutLine]:
    """``[{"code": "T0001", "gross": "120.00", "fee": "1.56"}, …]`` checked: a known code, a gross
    amount above 0, a fee from 0 up to the gross amount."""
    if not raw:
        raise TwintError(_("Bitte mindestens einen Betrag eingeben."))
    if len(raw) > MAX_LINES:
        raise TwintError(_("Zu viele Zeilen (max. %(n)s)", n=MAX_LINES))
    out = []
    for r in raw:
        code = get(repo, str(r.get("code") or ""))
        if not code:
            raise TwintError(_("TWINT-Code %(id)s nicht gefunden", id=str(r.get("code") or "")[:20]))
        gross, fee = to_money(r.get("gross") or "0"), to_money(r.get("fee") or "0")
        if gross <= 0 or gross > MAX_AMOUNT:
            raise TwintError(_("%(code)s: Der Betrag muss grösser als 0 sein.", code=code["name"]))
        if fee < 0 or fee > gross:
            raise TwintError(_("%(code)s: Die Gebühr muss zwischen 0 und dem Betrag liegen.", code=code["name"]))
        out.append(PayoutLine(code, gross, fee))
    return out


def store_voucher(repo: DataRepo, day: dt.date, filename: str, data: bytes) -> str:
    """The payout statement of TWINT as the voucher of the bookings (``documents/<year>/twint/``)."""
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    if ext not in {"pdf", "csv", "xlsx", "xml", "png", "jpg", "jpeg"}:
        raise TwintError(_("Bitte die Abrechnung von TWINT als PDF, CSV, XLSX, XML oder Bild hochladen."))
    if not data or len(data) > MAX_VOUCHER:
        raise TwintError(_("Datei zu gross (max. 15 MB)") if data else _("Die Datei fehlt oder ist leer."))
    rel = f"documents/{day.year}/twint/{day.isoformat()}_{safe_filename(filename)}"
    dest = repo.file(rel)
    n = 2
    while dest.exists():
        rel = f"documents/{day.year}/twint/{day.isoformat()}-{n}_{safe_filename(filename)}"
        dest, n = repo.file(rel), n + 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return rel


def _defined(settings: dict, key: str) -> bool:
    return any(p["key"] == key for p in projects.defined(settings))


def _project_tags(settings: dict, key: str) -> list[str]:
    """The tag of a code's project. A project closed after the code got it still takes the code's
    payouts: TWINT pays out days or weeks after the payments."""
    key = (key or "").strip()
    if key and _defined(settings, key):
        return [projects.tag(key)]
    return projects.tags(settings, key)


def book_payout(ledger: Ledger, settings: dict, lines: list[PayoutLine], *, date, user: str,
                document: str = "", reference: str = "") -> list[str]:
    """One booking per code: TWINT clearing account (net) and fees / the code's income (gross)."""
    day = parse_date(date)
    if not day:
        raise TwintError(_("Datum fehlt"))
    if day > dt.date.today():
        raise TwintError(_("Das Datum liegt in der Zukunft."))
    reference = " ".join((reference or "").split())[:100]
    clearing = clearing_account(ledger)
    fees = _account(ledger, "bank_fees", FEES) if any(x.fee for x in lines) else ""
    ids = []
    with ledger.batch():
        for x in lines:
            income = _income(ledger, x.code.get("account", ""))
            postings = [(clearing, x.gross - x.fee), (income, -x.gross)]
            if x.fee:
                postings.insert(1, (fees, x.fee))
            meta = {"kind": KIND, "twint": x.code["id"], "user": user}
            if document:
                meta["document"] = document
            if reference:
                meta["twint_payout"] = reference
            ids.append(ledger.book(day, _("TWINT %(name)s", name=x.code["name"]), postings, meta=meta,
                                   tags=_project_tags(settings, x.code.get("project") or "")))
    return ids


def payouts(ledger: Ledger) -> list:
    """The payout bookings, newest first (reversals left out, reversed ones marked by ``reversed_by``)."""
    return sorted((t for t in ledger.transactions() if t.kind == KIND and t.meta.get("twint")),
                  key=lambda t: (t.date, t.id), reverse=True)


def gross_and_fee(t) -> tuple[Decimal, Decimal]:
    gross = -sum((p.amount for p in t.postings if p.account.startswith("Income")), Decimal("0"))
    fee = sum((p.amount for p in t.postings if p.account.startswith("Expenses")), Decimal("0"))
    return gross, fee


def clearing_balance(ledger: Ledger) -> Decimal:
    """Booked from statements but not yet arrived at the bank (should be 0 once the bank import ran)."""
    name = clearing_account(ledger, create=False)
    return ledger.balances().get(name, Decimal("0")) if name else Decimal("0")
