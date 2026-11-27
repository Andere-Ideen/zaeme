"""The yearly donation receipt (Spendenbestätigung) as an A4 letter, one or many in one PDF.

Built on the letter layout of ``core/pdf.py`` (sender top left, address in the window of a Swiss
window envelope, bundled Unicode font). The receipt lists the donor's donations of one calendar
year with the total, says that they were given without anything in return, and quotes the
association's tax exemption (``donation_exemption`` in the settings), which the tax office needs
for the deduction. Each receipt is written in the donor's language, else the association's.

An issued receipt (``archive.py``) carries its number and date; one that is not issued yet is a
draft: it says so where the number would be.
"""

from __future__ import annotations

import datetime as dt
import io
from decimal import Decimal

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from ...core import i18n, pdf
from ...core.i18n import _
from ...core.members import full_name
from ...core.util import fmt_date, fmt_money
from .core import DonorYear, exemption

PAGE_W, PAGE_H = A4
LEFT, RIGHT, BOTTOM = pdf.LEFT, pdf.RIGHT, 25 * mm


def recipient_lines(record: dict | None, fallback: str) -> list[str]:
    """Organisation and/or person, street, place, country (outside Switzerland)."""
    d = record or {}
    org, person = (d.get("organisation") or "").strip(), full_name(d)
    lines = pdf._address_lines(org or person or fallback, d)
    if org and person:
        lines.insert(1, person)
    return lines


def render(cfg: dict, items: list[DonorYear], cover: bool = False, day: dt.date | None = None, empty: str = "") -> bytes:
    """All receipts in one PDF (in the order given), optionally with a cover page for the batch;
    ``empty`` is the text of the one page without any."""
    pdf._fonts()
    day = day or dt.date.today()
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=A4, pageCompression=1, initialFontName=pdf.FONT)
    c.setTitle(_("Spendenbestätigungen") if len(items) != 1 else _("Spendenbestätigung %(year)s", year=items[0].year))
    c.setAuthor(cfg.get("name", ""))
    c.setCreator("Zäme")
    if cover and items:
        _cover(c, cfg, items)
        c.showPage()
    for item in items:
        with i18n.using(pdf.letter_language(cfg, item.record)):
            _receipt(c, cfg, item, item.issued or day)
        c.showPage()
    if not items:
        c.setFont(pdf.FONT, 11)
        c.drawString(LEFT, PAGE_H - 30 * mm, empty or _("Keine Spenden in diesem Jahr."))
        c.showPage()
    c.save()
    return buf.getvalue()


def _cover(c: Canvas, cfg: dict, items: list[DonorYear]) -> None:
    total = sum((i.total for i in items), Decimal(0))
    c.setFont(pdf.BOLD, 16)
    c.drawString(LEFT, PAGE_H - 30 * mm, cfg.get("name", ""))
    c.setFont(pdf.FONT, 11)
    y = PAGE_H - 42 * mm
    for text in (_("Spendenbestätigungen %(year)s", year=items[0].year),
                 _("%(n)s Briefe", n=len(items)),
                 _("Total Spenden: %(amount)s %(currency)s", amount=fmt_money(total), currency=cfg.get("currency", "CHF")),
                 _("Sortiert nach Postleitzahl und Name.")):
        c.drawString(LEFT, y, text)
        y -= 6 * mm


def _header(c: Canvas, cfg: dict, item: DonorYear) -> None:
    sender = pdf._address_lines(cfg.get("name", ""), cfg)
    pdf._text_block(c, LEFT, PAGE_H - 20 * mm, sender + [cfg.get("email", "")], size=9, leading=4 * mm,
                    bold_first=True, width=85 * mm)
    x = pdf.WINDOW_X.get(cfg.get("envelope_window", "right"), pdf.WINDOW_X["right"])
    c.setFont(pdf.FONT, 6.5)
    c.drawString(x, pdf.WINDOW_TOP - 3 * mm, pdf._fit(", ".join(p for p in sender if p), pdf.WINDOW_W, pdf.FONT, 6.5))
    c.setLineWidth(0.3)
    c.line(x, pdf.WINDOW_TOP - 4 * mm, x + 80 * mm, pdf.WINDOW_TOP - 4 * mm)
    lines = recipient_lines(item.record, item.name)
    size = pdf._fit_size(lines, pdf.WINDOW_W, 11, 8)
    pdf._text_block(c, x, pdf.WINDOW_TOP - 9 * mm, lines, size=size, leading=5 * mm * size / 11, width=pdf.WINDOW_W)


def _receipt(c: Canvas, cfg: dict, item: DonorYear, day: dt.date) -> None:
    currency = cfg.get("currency", "CHF")
    association = cfg.get("name", "")
    _header(c, cfg, item)
    y = PAGE_H - 100 * mm
    c.setFont(pdf.FONT, 10)
    c.drawRightString(RIGHT, y, f"{cfg.get('city', '')}, {fmt_date(day)}".lstrip(", "))
    y -= 12 * mm
    c.setFont(pdf.BOLD, 14)
    c.drawString(LEFT, y, pdf._fit(_("Spendenbestätigung %(year)s", year=item.year), RIGHT - LEFT, pdf.BOLD, 14))
    y -= 6 * mm
    if item.number:
        c.setFont(pdf.FONT, 8)
        c.setFillGray(0.35)
        c.drawString(LEFT, y, _("Bestätigung Nr. %(number)s", number=item.number))
        c.setFillGray(0)
    else:   # a draft must not pass for a receipt
        c.setFont(pdf.BOLD, 10)
        c.drawString(LEFT, y, _("Entwurf, noch nicht ausgestellt"))
    y -= 8 * mm

    def need(height: float) -> None:
        nonlocal y
        if y - height < BOTTOM:
            c.showPage()
            y = PAGE_H - 20 * mm

    intro = _("%(association)s bestätigt, im Jahr %(year)s von %(donor)s die folgenden Spenden erhalten zu haben:",
              association=association, year=item.year, donor=item.name)
    y = pdf._text_block(c, LEFT, y, pdf._wrap(intro, RIGHT - LEFT), size=10) - 3 * mm

    c.setFont(pdf.BOLD, 9)
    c.drawString(LEFT, y, _("Datum"))
    c.drawString(LEFT + 28 * mm, y, _("Text"))
    c.drawRightString(RIGHT, y, _("Betrag"))
    y -= 2 * mm
    c.setLineWidth(0.4)
    c.line(LEFT, y, RIGHT, y)
    y -= 4.5 * mm
    for x in item.donations:
        need(6 * mm)
        c.setFont(pdf.FONT, 10)
        c.drawString(LEFT, y, fmt_date(x.date))
        c.drawString(LEFT + 28 * mm, y, pdf._fit(x.text, RIGHT - LEFT - 28 * mm - 35 * mm))
        c.drawRightString(RIGHT, y, f"{fmt_money(x.amount)} {currency}")
        y -= 6 * mm
    need(8 * mm)
    c.line(LEFT, y + 3.6 * mm, RIGHT, y + 3.6 * mm)
    c.setFont(pdf.BOLD, 10)
    c.drawString(LEFT, y, _("Total %(year)s", year=item.year))
    c.drawRightString(RIGHT, y, f"{fmt_money(item.total)} {currency}")
    y -= 10 * mm

    paragraphs = [_("Die Spenden wurden freiwillig und ohne Gegenleistung geleistet.")]
    if exemption(cfg):
        paragraphs.append(exemption(cfg))
    paragraphs.append(_("Herzlichen Dank für die Unterstützung!"))
    for para in paragraphs:
        lines = pdf._wrap(para, RIGHT - LEFT)
        need(len(lines) * 4.8 * mm)
        y = pdf._text_block(c, LEFT, y, lines, size=10, leading=4.8 * mm) - 3 * mm

    need(24 * mm)
    y -= 14 * mm
    c.setLineWidth(0.3)
    c.line(LEFT, y + 4 * mm, LEFT + 70 * mm, y + 4 * mm)
    signer = " ".join(str(cfg.get("donation_signer") or "").split())
    pdf._text_block(c, LEFT, y, [signer, association] if signer else [association], size=9, leading=4 * mm,
                    width=RIGHT - LEFT)
