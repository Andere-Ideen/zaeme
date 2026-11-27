"""PDFs of the module: the payslip (Lohnabrechnung), the figures for the Lohnausweis (Form 11) and
the AHV wage declaration list. Built on the letter layout of ``core/pdf.py`` (bundled Unicode font,
sender top left, address in the window of a Swiss window envelope).

The payslip is the written statement Art. 323b OR asks for with every wage payment: period, lines,
gross, each deduction with its base and rate, net, expenses, payout, the year to date and the notes
for the employee. It does not show the AHV number (not needed there; the Lohnausweis has it), so
a payslip sent on carries less. A draft says so where the number would be.
"""

from __future__ import annotations

import datetime as dt
import io
from decimal import Decimal

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

from ...core import i18n, pdf
from ...core.i18n import N_, _
from ...core.members import full_name
from ...core.util import fmt_date, fmt_money, parse_date
from . import core as C

PAGE_W, PAGE_H = A4
LEFT, RIGHT, BOTTOM = pdf.LEFT, pdf.RIGHT, 20 * mm


def _canvas(cfg: dict, title: str) -> tuple[Canvas, io.BytesIO]:
    pdf._fonts()
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=A4, pageCompression=1, initialFontName=pdf.FONT)
    c.setTitle(title)
    c.setAuthor(cfg.get("name", ""))
    c.setCreator("Zäme")
    return c, buf


def _header(c: Canvas, cfg: dict, person: dict | None, name: str) -> float:
    sender = pdf._address_lines(cfg.get("name", ""), cfg)
    pdf._text_block(c, LEFT, PAGE_H - 20 * mm, sender + [cfg.get("email", "")], size=9, leading=4 * mm,
                    bold_first=True, width=85 * mm)
    x = pdf.WINDOW_X.get(cfg.get("envelope_window", "right"), pdf.WINDOW_X["right"])
    c.setFont(pdf.FONT, 6.5)
    c.drawString(x, pdf.WINDOW_TOP - 3 * mm, pdf._fit(", ".join(p for p in sender if p), pdf.WINDOW_W, pdf.FONT, 6.5))
    c.setLineWidth(0.3)
    c.line(x, pdf.WINDOW_TOP - 4 * mm, x + 80 * mm, pdf.WINDOW_TOP - 4 * mm)
    lines = pdf._address_lines(name, person or {})
    size = pdf._fit_size(lines, pdf.WINDOW_W, 11, 8)
    pdf._text_block(c, x, pdf.WINDOW_TOP - 9 * mm, lines, size=size, leading=5 * mm * size / 11, width=pdf.WINDOW_W)
    return PAGE_H - 100 * mm


class _Page:
    """A running y position that starts a new page when the next block does not fit."""

    def __init__(self, c: Canvas, y: float):
        self.c, self.y = c, y

    def need(self, height: float) -> None:
        if self.y - height < BOTTOM:
            self.c.showPage()
            self.y = PAGE_H - 20 * mm

    def row(self, left: str, right: str = "", *, bold: bool = False, size: float = 9.5, middle: str = "",
            indent: float = 0) -> None:
        self.need(5.2 * mm)
        font = pdf.BOLD if bold else pdf.FONT
        self.c.setFont(font, size)
        self.c.drawString(LEFT + indent, self.y, pdf._fit(left, 95 * mm - indent, font, size))
        if middle:
            self.c.setFont(pdf.FONT, size - 1)
            self.c.drawString(LEFT + 98 * mm, self.y, pdf._fit(middle, 45 * mm, pdf.FONT, size - 1))
            self.c.setFont(font, size)
        if right:
            self.c.drawRightString(RIGHT, self.y, right)
        self.y -= 5.2 * mm

    def line(self) -> None:
        self.c.setLineWidth(0.4)
        self.c.line(LEFT, self.y + 3.6 * mm, RIGHT, self.y + 3.6 * mm)

    def heading(self, text: str) -> None:
        self.need(11 * mm)
        self.y -= 2 * mm
        self.c.setFont(pdf.BOLD, 10.5)
        self.c.drawString(LEFT, self.y, text)
        self.y -= 6 * mm

    def para(self, text: str, size: float = 8.5) -> None:
        lines = pdf._wrap(text, RIGHT - LEFT, size)
        self.need(len(lines) * 4 * mm)
        self.y = pdf._text_block(self.c, LEFT, self.y, lines, size=size, leading=4 * mm) - 1.5 * mm


def _amount(value) -> str:
    return fmt_money(Decimal(str(value or "0")))


def _rate(value) -> str:
    return f"{Decimal(str(value or 0)).normalize():f} %" if value not in (None, "") else "–"


def payslip(cfg: dict, rec: dict, person: dict | None, *, number: str = "", rates: dict | None = None,
            result: dict | None = None, warnings: list[str] = (), employment: dict | None = None) -> bytes:
    """One payslip as PDF in the person's language. ``rec``: a booked payslip (with ``result`` and
    ``rates_used``) or a draft (``result``, ``rates`` and ``warnings`` from ``core.evaluate``)."""
    lang = pdf.letter_language(cfg, person)
    name = full_name(person) or rec.get("person", "")
    result = result or rec.get("result") or {}
    rates = rates or rec.get("rates_used") or {}
    warnings = list(warnings or rec.get("warnings") or [])
    currency = cfg.get("currency", "CHF")
    with i18n.using(lang):
        c, buf = _canvas(cfg, _("Lohnabrechnung %(number)s", number=number) if number else _("Lohnabrechnung"))
        page = _Page(c, _header(c, cfg, person, name))
        day = parse_date(rec.get("date")) or dt.date.today()
        c.setFont(pdf.FONT, 10)
        c.drawRightString(RIGHT, page.y, f"{cfg.get('city', '')}, {fmt_date(day)}".lstrip(", "))
        page.y -= 12 * mm
        period = rec.get("period") or {}
        c.setFont(pdf.BOLD, 14)
        c.drawString(LEFT, page.y, pdf._fit(_("Lohnabrechnung %(from)s–%(to)s", **{
            "from": fmt_date(parse_date(period.get("from"))), "to": fmt_date(parse_date(period.get("to")))}),
            RIGHT - LEFT, pdf.BOLD, 14))
        page.y -= 6 * mm
        if number:
            c.setFont(pdf.FONT, 8)
            c.setFillGray(0.35)
            c.drawString(LEFT, page.y, _("Nr. %(number)s", number=number) + (
                f" · {employment.get('function')}" if employment and employment.get("function") else ""))
            c.setFillGray(0)
        else:
            c.setFont(pdf.BOLD, 10)
            c.drawString(LEFT, page.y, _("Entwurf, noch nicht gebucht"))
        page.y -= 9 * mm

        lines = rec.get("lines") or []
        page.heading(_("Lohn"))
        for ln in lines:
            if ln["type"] in C.WAGE_TYPES:
                detail = f"{ln['units']} × {_amount(ln['rate'])}" if ln.get("units") and ln.get("rate") else ""
                page.row(ln["text"], _amount(ln["amount"]), middle=detail)
        page.line()
        page.row(_("Bruttolohn"), f"{_amount(result.get('gross'))} {currency}", bold=True)

        ee = result.get("employee") or {}
        page.heading(_("Abzüge"))
        ahv_base = Decimal(result.get("ahv_wage") or 0) + Decimal(result.get("catch_up") or 0)
        rows = [(_("AHV/IV/EO"), ee.get("ahv"), ahv_base, rates.get("ahv_employee")),
                (_("ALV"), ee.get("alv"), result.get("alv_wage"), rates.get("alv_employee")),
                (_("Nichtberufsunfall (NBU)"), ee.get("nbu"), result.get("uvg_wage"), rates.get("nbu")),
                (_("Berufliche Vorsorge (BVG)"), ee.get("bvg"), None, None)]
        for label, value, base, rate in rows:
            if Decimal(str(value or 0)):
                middle = _("%(rate)s von %(base)s", rate=_rate(rate), base=_amount(base)) if base is not None else ""
                page.row(label, f"−{_amount(value)}", middle=middle)
        if not Decimal(str(result.get("employee_total") or 0)):
            page.row(_("Keine Abzüge"), "")
        page.line()
        page.row(_("Nettolohn"), f"{_amount(result.get('net'))} {currency}", bold=True)
        tax = Decimal(str(ee.get("withholding") or 0))
        if tax:
            page.row(_("Quellensteuer"), f"−{_amount(tax)}")
        for ln in lines:
            if ln["type"] == "expense":
                page.row(ln["text"], _amount(ln["amount"]), middle=_("Spesen"))
        page.line()
        page.row(_("Auszahlung"), f"{_amount(result.get('payout'))} {currency}", bold=True, size=10.5)
        iban = (employment or {}).get("iban")
        if iban and Decimal(str(result.get("payout") or 0)) > 0:
            page.row(_("auf IBAN %(iban)s", iban=iban), size=8.5)

        ytd = rec.get("year_to_date") or {}
        if ytd:
            page.heading(_("Seit Jahresbeginn"))
            page.row(_("Bruttolohn"), _amount(ytd.get("gross")))
            page.row(_("AHV-pflichtiger Lohn"), _amount(ytd.get("ahv_wage")))

        er = result.get("employer") or {}
        page.heading(_("Beiträge des Vereins (zur Information)"))
        for key, label in (("ahv", _("AHV/IV/EO")), ("alv", _("ALV")), ("fak", _("Familienausgleichskasse (FAK)")),
                           ("admin", _("Verwaltungskosten Ausgleichskasse")), ("bu", _("Berufsunfall (BU)")),
                           ("nbu", _("Nichtberufsunfall (NBU)")), ("bvg", _("Berufliche Vorsorge (BVG)"))):
            if Decimal(str(er.get(key) or 0)):
                page.row(label, _amount(er.get(key)), size=8.5)
        page.row(_("Total"), _amount(result.get("employer_total")), size=8.5, bold=True)

        notes = []
        if result.get("small_wage"):
            notes.append(_("Geringfügiger Lohn (Art. 34d AHVV): auf diesem Lohn werden keine AHV-Beiträge erhoben. "
                           "Du kannst verlangen, dass sie trotzdem abgerechnet werden; sag es dem Vorstand."))
        if Decimal(str(result.get("catch_up") or 0)):
            notes.append(_("Der Lohn dieses Jahres liegt über CHF %(limit)s: die Beiträge der früheren Abrechnungen "
                           "(Basis %(base)s) sind hier nachgerechnet.", limit=_amount(rates.get("small_wage_limit")),
                           base=_amount(result.get("catch_up"))))
        if Decimal(str(result.get("allowance") or 0)):
            notes.append(_("Ab Referenzalter: Freibetrag von %(amount)s angewendet.", amount=_amount(result.get("allowance"))))
        if result.get("young"):
            notes.append(_(C.WARNINGS["young"][1]))
        holiday = [ln for ln in lines if ln["type"] == "holiday"]
        if holiday:
            notes.append(_("Die Ferienentschädigung ist im Lohn enthalten und separat ausgewiesen."))
        if notes:
            page.heading(_("Hinweise"))
            for note in notes:
                page.para(note)
        if not number and warnings:
            page.heading(_("Warnungen (nur im Entwurf)"))
            for key in warnings:
                if key in C.WARNINGS:
                    page.para("• " + _(C.WARNINGS[key][1]))
        c.showPage()
        c.save()
    return buf.getvalue()


FIELD_LABELS = {
    "1": N_("Lohn"), "2": N_("Gehaltsnebenleistungen"), "3": N_("Unregelmässige Leistungen"), "4": N_("Kapitalleistungen"),
    "5": N_("Beteiligungsrechte"), "6": N_("Verwaltungsratsentschädigungen"), "7": N_("Andere Leistungen"),
    "8": N_("Bruttolohn total"), "9": N_("Beiträge AHV/IV/EO/ALV/NBUV"), "10.1": N_("Berufliche Vorsorge: ordentliche Beiträge"),
    "10.2": N_("Berufliche Vorsorge: Beiträge für den Einkauf"), "11": N_("Nettolohn"), "12": N_("Quellensteuerabzug"),
    "13.1.1": N_("Effektive Spesen: Reise, Verpflegung, Übernachtung"), "13.1.2": N_("Effektive Spesen: übrige"),
    "13.2.1": N_("Pauschalspesen: Repräsentation"), "13.2.2": N_("Pauschalspesen: Auto"), "13.2.3": N_("Pauschalspesen: übrige"),
    "14": N_("Weitere Gehaltsnebenleistungen"), "15": N_("Bemerkungen"),
}


def certificate(cfg: dict, data: dict, person: dict | None) -> bytes:
    """The figures of the Lohnausweis in the official field order, to copy onto Form 11 (or into the
    fillable PDF / eLohnausweis of the ESTV). Not the form itself."""
    lang = pdf.letter_language(cfg, person)
    with i18n.using(lang):
        c, buf = _canvas(cfg, _("Angaben für den Lohnausweis (Formular 11) %(year)s", year=data["year"]))
        page = _Page(c, PAGE_H - 20 * mm)
        c.setFont(pdf.BOLD, 14)
        c.drawString(LEFT, page.y, _("Angaben für den Lohnausweis (Formular 11) %(year)s", year=data["year"]))
        page.y -= 6 * mm
        page.para(_("Zum Übertragen auf das offizielle Formular 11 oder in den ausfüllbaren Lohnausweis der ESTV; "
                    "dieses Blatt ist nicht der Lohnausweis."))
        page.y -= 2 * mm
        page.row("C  " + _("AHV-Nr."), data["C"]["ahv_number"] or "–")
        page.row("C  " + _("Geburtsdatum"), fmt_date(parse_date(data["C"]["birthdate"])) or "–")
        page.row("D  " + _("Jahr"), str(data["D"]))
        e = data["E"]
        page.row("E  " + _("Zeitraum"), f"{fmt_date(parse_date(e['from']))} – {fmt_date(parse_date(e['to']))}"
                 if e["from"] else "–")
        page.row("F  " + _("Unentgeltliche Beförderung zwischen Wohn- und Arbeitsort"), "X" if data["F"] else "")
        page.row("G  " + _("Kantinenverpflegung / Lunch-Checks"), "X" if data["G"] else "")
        h = data["H"]
        page.row("H  " + _("Name und Adresse"), ", ".join(x for x in (h["name"], h["street"], h["city"]) if x))
        page.row("I  " + _("Arbeitgeber, Unterschrift"), ", ".join(x for x in (cfg.get("name", ""), data["I"]) if x))
        page.y -= 3 * mm
        fields = data["fields"]
        for key in C.FORM11_FIELDS:
            if key == "15":
                page.row("15  " + _(FIELD_LABELS[key]), "")
                for remark in data["remarks"]:
                    page.para(remark)
                continue
            if key == "14":
                page.row("14  " + _(FIELD_LABELS[key]), "")
                continue
            bold = key in ("8", "11")
            page.row(f"{key}  " + _(FIELD_LABELS[key]), _amount(fields.get(key)), bold=bold)
        if data.get("copy_canton"):
            page.y -= 2 * mm
            page.para(_("Der Kanton %(canton)s verlangt eine Kopie des Lohnausweises.", canton=cfg.get("employment", {}).get("canton", "")))
        c.showPage()
        c.save()
    return buf.getvalue()


def declaration(cfg: dict, year: int, declared: list[dict], small: list[dict], office: str) -> bytes:
    """The AHV wage declaration list: what the Ausgleichskasse's form or portal asks, in that order."""
    with i18n.using(cfg.get("language") or i18n.DEFAULT):
        c, buf = _canvas(cfg, _("Lohnmeldung %(year)s", year=year))
        page = _Page(c, PAGE_H - 20 * mm)
        c.setFont(pdf.BOLD, 14)
        c.drawString(LEFT, page.y, _("Lohnmeldung %(year)s", year=year))
        page.y -= 6 * mm
        page.para(", ".join(x for x in (cfg.get("name", ""), office) if x))
        page.y -= 2 * mm
        page.row(_("AHV-Nr. · Name · Geburtsdatum"), _("AHV-Lohn"), middle=_("Zeitraum · ALV-Lohn"), bold=True, size=8.5)
        for r in declared:
            when = f"{fmt_date(r['from'])}–{fmt_date(r['to'])}" if r["from"] else ""
            page.row(f"{r['ahv_number'] or '–'} · {r['name']} · {fmt_date(parse_date(r['birthdate'])) or '–'}",
                     _amount(r["ahv_wage"]), middle=f"{when} · {_amount(r['alv_wage'])}", size=8.5)
        page.line()
        page.row(_("Total"), _amount(sum((r["ahv_wage"] for r in declared), Decimal(0))), bold=True, size=9)
        if small:
            page.heading(_("Geringfügige Löhne ohne Beiträge (nicht gemeldet)"))
            for r in small:
                page.row(f"{r['ahv_number'] or '–'} · {r['name']}", _amount(r["gross"]), size=8.5)
            page.para(_("Frage die Ausgleichskasse, ob sie diese Löhne trotzdem aufgeführt haben will."))
        c.showPage()
        c.save()
    return buf.getvalue()
