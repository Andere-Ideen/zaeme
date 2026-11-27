"""The attendance list of a general assembly, for printing (A4 PDF).

Every member with a vote (by name, numbered for counting), their place, the answer to the
invitation and an empty column for the signature at the door; at the end lines for the number of
members present and of guests. The board prints it before the day and records the attendance in
Zäme afterwards. In the association's language, like the minutes. Board only: it lists members.
"""

from __future__ import annotations

import datetime as dt
import io

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from ...core import i18n, pdf
from ...core.i18n import N_, _
from ...core.members import full_name
from ...core.util import fmt_date
from . import core as A

PAGE_W, PAGE_H = A4
LEFT, RIGHT, BOTTOM = pdf.LEFT, pdf.RIGHT, 22 * mm
ROW = 9 * mm
ANSWER_LABELS = {"yes": N_("angemeldet"), "no": N_("entschuldigt")}
# (heading, width); the signature column takes the rest of the line
COLUMNS = [(N_("Nr."), 10 * mm), (N_("Name"), 58 * mm), (N_("Ort"), 34 * mm), (N_("Antwort"), 24 * mm),
           (N_("Unterschrift"), 0)]


def rows(a: dict, people: list[dict]) -> list[list[str]]:
    """One row per member: number, name, place, answer (translated in the current language)."""
    replies = a.get("replies") or {}
    out = []
    for n, m in enumerate(people, 1):
        answer = (replies.get(m["id"]) or {}).get("answer", "")
        out.append([str(n), full_name(m), str(m.get("city") or ""),
                    _(ANSWER_LABELS[answer]) if answer in ANSWER_LABELS else ""])
    return out


def render(cfg: dict, a: dict, people: list[dict], day: dt.date | None = None) -> bytes:
    """The list for ``people`` (the voters, sorted by the caller)."""
    pdf._fonts()
    with i18n.using(cfg.get("language")):
        buf = io.BytesIO()
        c = Canvas(buf, pagesize=A4, pageCompression=1, initialFontName=pdf.FONT)
        title = _("Präsenzliste: %(title)s", title=a["title"])
        c.setTitle(title)
        c.setAuthor(cfg.get("name", ""))
        c.setCreator("Zäme")
        replies = a.get("replies") or {}
        answers = [(replies.get(m["id"]) or {}).get("answer") for m in people]
        _draw(c, cfg, a, title, rows(a, people), day or dt.date.today(), answers.count("yes"), answers.count("no"))
        c.save()
        return buf.getvalue()


def _xs() -> list[float]:
    xs, x = [], LEFT
    for __, width in COLUMNS:
        xs.append(x)
        x += width
    return xs


def _head(c: Canvas, y: float) -> float:
    c.setFont(pdf.BOLD, 9)
    for (label, __), x in zip(COLUMNS, _xs(), strict=True):
        c.drawString(x + 1 * mm, y, _(label))
    c.setLineWidth(0.6)
    c.line(LEFT, y - 2.5 * mm, RIGHT, y - 2.5 * mm)
    return y - 2.5 * mm


def _foot(c: Canvas, cfg: dict, a: dict, page: int) -> None:
    c.setFont(pdf.FONT, 7.5)
    c.setFillGray(0.35)
    c.drawString(LEFT, 12 * mm, pdf._fit(f"{cfg.get('name', '')} · {a['title']} · {A.when(a)}", 140 * mm, pdf.FONT, 7.5))
    c.drawRightString(RIGHT, 12 * mm, _("Seite %(n)s", n=page))
    c.setFillGray(0)


def _draw(c: Canvas, cfg: dict, a: dict, title: str, table: list[list[str]], day: dt.date, yes: int, no: int) -> None:
    page = 1
    c.setFont(pdf.BOLD, 9)
    c.drawString(LEFT, PAGE_H - 20 * mm, pdf._fit(cfg.get("name", ""), 120 * mm, pdf.BOLD, 9))
    c.setFont(pdf.FONT, 9)
    c.drawRightString(RIGHT, PAGE_H - 20 * mm, fmt_date(day))
    c.setFont(pdf.BOLD, 15)
    c.drawString(LEFT, PAGE_H - 32 * mm, pdf._fit(title, RIGHT - LEFT, pdf.BOLD, 15))
    info = [_("Wann: %(date)s", date=A.when(a))]
    if a.get("location"):
        info.append(_("Wo: %(place)s", place=a["location"]))
    y = pdf._text_block(c, LEFT, PAGE_H - 40 * mm, info, size=10, leading=5 * mm, width=RIGHT - LEFT)
    y = _head(c, y - 6 * mm)
    xs = _xs()
    widths = [w or RIGHT - x for (__, w), x in zip(COLUMNS, xs, strict=True)]
    c.setLineWidth(0.3)
    for row in table:
        if y - ROW < BOTTOM:
            _foot(c, cfg, a, page)
            c.showPage()
            page += 1
            y = _head(c, PAGE_H - 20 * mm)
            c.setLineWidth(0.3)
        y -= ROW
        c.setFont(pdf.FONT, 10)
        for cell, x, width in zip(row, xs, widths, strict=False):
            c.drawString(x + 1 * mm, y + 3 * mm, pdf._fit(cell, width - 2 * mm, pdf.FONT, 10))
        c.setStrokeGray(0.6)
        c.line(LEFT, y, RIGHT, y)
        c.line(xs[-1], y, xs[-1], y + ROW)      # the signature box
        c.setStrokeGray(0)
    if y - 30 * mm < BOTTOM:
        _foot(c, cfg, a, page)
        c.showPage()
        page += 1
        y = PAGE_H - 20 * mm
    y -= 12 * mm
    c.setFont(pdf.FONT, 10)
    c.drawString(LEFT, y, _("%(n)s Stimmberechtigte, %(yes)s angemeldet, %(no)s entschuldigt",
                            n=len(table), yes=yes, no=no))
    y -= 10 * mm
    for label in (_("Anwesende Stimmberechtigte:"), _("Gäste ohne Stimmrecht:")):
        c.drawString(LEFT, y, label)
        c.setLineWidth(0.3)
        c.line(LEFT + 62 * mm, y - 1 * mm, LEFT + 92 * mm, y - 1 * mm)
        y -= 9 * mm
    _foot(c, cfg, a, page)
    c.showPage()
