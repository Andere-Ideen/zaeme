"""PDF letters: invoices and reminders with the Swiss QR payment part, one per A4 page; plain text
letters and documents (``TextLetter``: invitations, minutes) that run over several pages.

Drawn with ReportLab in millimetres (no system libraries needed). The address sits in the window
of a Swiss C5/C4 window envelope (SN 010130: window right by default, or left), the QR payment
part (210 × 105 mm, from ``qrbill``) at the bottom of the page. Each letter is written in the
member's language (``language`` field), else in the association's language.

Letters are rendered on request from the books. Each new invoice is additionally archived once as
issued (``modules/invoices/archive.py``, rendered by the worker) as a voucher for the auditors.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from . import i18n, qr
from .i18n import _
from .members import full_name
from .util import fmt_date, fmt_money

PAGE_W, PAGE_H = A4
LEFT = 20 * mm
RIGHT = PAGE_W - 20 * mm
WINDOW_X = {"right": 118 * mm, "left": 22 * mm}
WINDOW_TOP = PAGE_H - 50 * mm          # top edge of the address window
QR_HEIGHT = 105 * mm
WINDOW_W = 80 * mm                     # usable width of the address window (the line above it)

FONT_DIR = Path(__file__).resolve().parent.parent / "fonts"
FONT, BOLD = "DejaVuSans", "DejaVuSans-Bold"


@cache
def _fonts() -> None:
    """Register the bundled fonts once (see ``fonts/README.md``).

    The letter uses DejaVu Sans, which has every character of Swiss and European names; the built-in
    Helvetica of PDF readers has no Č, Ł or Ş. The QR payment part asks for ``Arial,Helvetica``;
    there the Swiss rules allow Liberation Sans, which has Arial's metrics, so "Arial" maps to it.
    """
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from svglib.fonts import get_global_font_map

    pdfmetrics.registerFont(TTFont(FONT, str(FONT_DIR / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(BOLD, str(FONT_DIR / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=BOLD, italic=FONT, boldItalic=BOLD)
    fm = get_global_font_map()
    fm.register_font("Arial", str(FONT_DIR / "LiberationSans-Regular.ttf"), rlgFontName="LiberationSans")
    fm.register_font("Arial", str(FONT_DIR / "LiberationSans-Bold.ttf"), weight="bold",
                     rlgFontName="LiberationSans-Bold")


def _width(text: str, font: str, size: float) -> float:
    from reportlab.pdfbase.pdfmetrics import stringWidth
    return stringWidth(text, font, size)


def _fit(text: str, width: float, font: str = FONT, size: float = 10) -> str:
    """The text, shortened with an ellipsis so it never runs past ``width``."""
    text = str(text or "")
    if _width(text, font, size) <= width:
        return text
    while text and _width(text + "…", font, size) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _fit_size(lines: list[str], width: float, size: float, smallest: float, font: str = FONT) -> float:
    """The largest font size from ``size`` down to ``smallest`` at which every line fits."""
    while size > smallest and any(_width(line, font, size) > width for line in lines if line):
        size -= 0.5
    return size


@dataclass
class Letter:
    """One page: an invoice, or a reminder for it."""

    invoice: object                     # ledger.Invoice
    member: dict | None
    title: str = ""                     # default: the invoice text
    intro: str = ""                     # paragraph above the amounts
    date: object = None                 # letter date, default invoice.date
    due: object = None                  # date shown as "payable by", default invoice.due
    language: str | None = None
    note: str = ""                      # small line at the very top (e.g. "archived later on …")


def letter_language(cfg: dict, member: dict | None) -> str:
    return i18n.normalize((member or {}).get("language")) or i18n.normalize(cfg.get("language")) or i18n.DEFAULT


def render(cfg: dict, letters: list[Letter], cover: bool = False) -> bytes:
    _fonts()
    """All letters in one PDF (sorted by the caller), optionally with a cover page for the batch."""
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=A4, pageCompression=1, initialFontName=FONT)
    c.setTitle(cfg.get("name", "Zäme"))
    c.setAuthor(cfg.get("name", ""))
    c.setCreator("Zäme")
    if cover and letters:
        _cover(c, cfg, letters)
        c.showPage()
    for letter in letters:
        with i18n.using(letter.language or letter_language(cfg, letter.member)):
            _letter(c, cfg, letter)
        c.showPage()
    if not letters:
        c.setFont(FONT, 11)
        c.drawString(LEFT, PAGE_H - 30 * mm, _("Keine Rechnungen ausgewählt."))
        c.showPage()
    c.save()
    return buf.getvalue()


def sort_key(letter: Letter):
    """Postcode, then name: helps when posting a pile of letters."""
    m = letter.member or {}
    return (str(m.get("postcode", "")), str(m.get("last_name", "")).lower(), str(m.get("first_name", "")).lower(),
            letter.invoice.number)


def _cover(c: Canvas, cfg: dict, letters: list[Letter]) -> None:
    total = sum((lt.invoice.open_amount for lt in letters), Decimal(0))
    c.setFont(BOLD, 16)
    c.drawString(LEFT, PAGE_H - 30 * mm, cfg.get("name", ""))
    c.setFont(FONT, 11)
    y = PAGE_H - 42 * mm
    for text in (_("%(n)s Briefe", n=len(letters)),
                 _("Total offen: %(amount)s %(currency)s", amount=fmt_money(total), currency=cfg.get("currency", "CHF")),
                 _("Sortiert nach Postleitzahl und Name.")):
        c.drawString(LEFT, y, text)
        y -= 6 * mm


def _text_block(c: Canvas, x: float, y: float, lines: list[str], size: float = 10, leading: float = 4.6 * mm,
                bold_first: bool = False, width: float | None = None) -> float:
    for i, line in enumerate(lines):
        if not line:
            continue
        font = BOLD if bold_first and i == 0 else FONT
        c.setFont(font, size)
        c.drawString(x, y, _fit(line, width, font, size) if width else line)
        y -= leading
    return y


def _wrap(text: str, width: float, size: float = 10) -> list[str]:
    out: list[str] = []
    for para in str(text or "").split("\n"):
        line = ""
        for word in para.split():
            test = f"{line} {word}".strip()
            if _width(test, FONT, size) <= width:
                line = test
                continue
            if line:
                out.append(line)
            while len(word) > 1 and _width(word, FONT, size) > width:
                # a token wider than the line (a long URL, a divider): broken hard, never past the margin
                n = len(word) - 1
                while n > 1 and _width(word[:n], FONT, size) > width:
                    n -= 1
                out.append(word[:n])
                word = word[n:]
            line = word
        out.append(line)
    return out


def _address_lines(name: str, d: dict) -> list[str]:
    street = f"{d.get('street', '')} {d.get('house_no', '')}".strip()
    place = f"{d.get('postcode', '')} {d.get('city', '')}".strip()
    country = (d.get("country") or "CH").upper()
    return [name, street, place] + ([country] if country not in ("CH", "") else [])


def _letter(c: Canvas, cfg: dict, lt: Letter) -> None:
    inv, m = lt.invoice, lt.member or {}
    currency = cfg.get("currency", "CHF")
    if lt.note:
        c.setFont(FONT, 7)
        c.setFillGray(0.35)
        c.drawString(LEFT, PAGE_H - 10 * mm, lt.note)
        c.setFillGray(0)

    # sender, top left
    sender = _address_lines(cfg.get("name", ""), cfg)
    _text_block(c, LEFT, PAGE_H - 20 * mm, sender + [cfg.get("email", "")], size=9, leading=4 * mm, bold_first=True,
                width=85 * mm)

    # recipient in the envelope window, with the small sender line above it
    x = WINDOW_X.get(cfg.get("envelope_window", "right"), WINDOW_X["right"])
    c.setFont(FONT, 6.5)
    c.drawString(x, WINDOW_TOP - 3 * mm, _fit(", ".join(p for p in sender if p), WINDOW_W, FONT, 6.5))
    c.setLineWidth(0.3)
    c.line(x, WINDOW_TOP - 4 * mm, x + 80 * mm, WINDOW_TOP - 4 * mm)
    if m:
        lines = _address_lines(full_name(m), m)
        size = _fit_size(lines, WINDOW_W, 11, 8)   # long names shrink first, then get shortened
        _text_block(c, x, WINDOW_TOP - 9 * mm, lines, size=size, leading=5 * mm * size / 11,
                    width=WINDOW_W)

    # place and date, title
    y = PAGE_H - 100 * mm
    c.setFont(FONT, 10)
    c.drawRightString(RIGHT, y, f"{cfg.get('city', '')}, {fmt_date(lt.date or inv.date)}")
    y -= 12 * mm
    c.setFont(BOLD, 14)
    c.drawString(LEFT, y, _fit(lt.title or inv.text, RIGHT - LEFT, BOLD, 14))
    y -= 9 * mm

    if lt.intro:
        y = _text_block(c, LEFT, y, _wrap(lt.intro, RIGHT - LEFT), size=10) - 3 * mm

    # amounts: the invoice, fees charged later (reminders), payments, what is still open
    charges = list(getattr(inv, "charges", []) or [])
    base = inv.amount - sum((ch.amount for ch in charges), Decimal(0))
    rows: list[tuple[str, Decimal, bool]] = [
        (f"{inv.text} ({_('Rechnung %(number)s', number=inv.number)}, {_('Mitglied %(id)s', id=inv.member_id)})",
         base, False)]
    rows += [(ch.text, ch.amount, False) for ch in charges]
    if inv.paid:
        rows.append((_("Bereits bezahlt"), -inv.paid, False))
    rows.append((_("Offener Betrag"), inv.open_amount, True))
    c.setLineWidth(0.4)
    for label, amount, total in rows:
        if total:
            c.line(LEFT, y + 3.6 * mm, RIGHT, y + 3.6 * mm)
        c.setFont(BOLD if total else FONT, 10)
        c.drawString(LEFT, y, _fit(label, RIGHT - LEFT - 35 * mm, BOLD if total else FONT, 10))
        c.drawRightString(RIGHT, y, f"{fmt_money(amount)} {currency}")
        y -= 6 * mm
    y -= 4 * mm

    due = lt.due or inv.due
    closing = []
    if due and inv.open_amount > 0:
        closing.append(_("Zahlbar bis %(date)s.", date=fmt_date(due)))
    closing.append(_("Herzlichen Dank für deine Unterstützung!"))
    _text_block(c, LEFT, y, closing, size=10)

    # QR payment part, full width at the bottom
    if inv.open_amount > 0 and qr.ready(cfg):
        _qr_part(c, cfg, inv, m)


def _qr_part(c: Canvas, cfg: dict, inv, member: dict) -> None:
    _fonts()
    from reportlab.graphics import renderPDF
    from svglib.svglib import svg2rlg

    svg = qr.bill_svg(cfg, inv, member or None)
    drawing = svg2rlg(io.BytesIO(svg.encode("utf-8")))
    scale = PAGE_W / drawing.width
    drawing.width, drawing.height = PAGE_W, drawing.height * scale
    drawing.scale(scale, scale)
    renderPDF.draw(drawing, c, 0, 0)


def invoice_letters(cfg: dict, invoices: list, members: dict[str, dict]) -> list[Letter]:
    letters = [Letter(invoice=i, member=members.get(i.member_id)) for i in invoices]
    return sorted(letters, key=sort_key)


# ---------------------------------------------------------------- plain text letters and documents
BOTTOM = 20 * mm


@dataclass
class TextLetter:
    """A letter (with ``member``: the address in the envelope window) or a document (without) whose
    text runs over as many pages as it needs."""

    title: str
    text: str                           # paragraphs and lines as typed; long lines are wrapped
    member: dict | None = None
    date: object = None                 # default: today
    language: str | None = None


def render_text(cfg: dict, letters: list[TextLetter]) -> bytes:
    """All letters in one PDF, each starting on a new page."""
    import datetime as dt

    _fonts()
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=A4, pageCompression=1, initialFontName=FONT)
    c.setTitle(letters[0].title if len(letters) == 1 else cfg.get("name", "Zäme"))
    c.setAuthor(cfg.get("name", ""))
    c.setCreator("Zäme")
    for lt in letters:
        with i18n.using(lt.language or letter_language(cfg, lt.member)):
            _text_letter(c, cfg, lt, lt.date or dt.date.today())
        c.showPage()
    if not letters:
        c.showPage()
    c.save()
    return buf.getvalue()


def _text_letter(c: Canvas, cfg: dict, lt: TextLetter, day) -> None:
    sender = _address_lines(cfg.get("name", ""), cfg)
    _text_block(c, LEFT, PAGE_H - 20 * mm, sender + [cfg.get("email", "")], size=9, leading=4 * mm, bold_first=True,
                width=85 * mm)
    if lt.member:
        x = WINDOW_X.get(cfg.get("envelope_window", "right"), WINDOW_X["right"])
        c.setFont(FONT, 6.5)
        c.drawString(x, WINDOW_TOP - 3 * mm, _fit(", ".join(p for p in sender if p), WINDOW_W, FONT, 6.5))
        c.setLineWidth(0.3)
        c.line(x, WINDOW_TOP - 4 * mm, x + 80 * mm, WINDOW_TOP - 4 * mm)
        lines = _address_lines(full_name(lt.member), lt.member)
        size = _fit_size(lines, WINDOW_W, 11, 8)
        _text_block(c, x, WINDOW_TOP - 9 * mm, lines, size=size, leading=5 * mm * size / 11, width=WINDOW_W)
        y = PAGE_H - 100 * mm
    else:
        y = PAGE_H - 50 * mm
    c.setFont(FONT, 10)
    c.drawRightString(RIGHT, y, f"{cfg.get('city', '')}, {fmt_date(day)}".lstrip(", "))
    y -= 12 * mm
    c.setFont(BOLD, 14)
    c.drawString(LEFT, y, _fit(lt.title, RIGHT - LEFT, BOLD, 14))
    y -= 9 * mm
    leading = 4.8 * mm
    for line in _wrap(lt.text, RIGHT - LEFT):
        if y < BOTTOM:
            c.showPage()
            y = PAGE_H - 20 * mm
        if line:
            c.setFont(FONT, 10)
            c.drawString(LEFT, y, line)
        y -= leading
