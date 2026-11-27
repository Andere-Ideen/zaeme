"""Default chart of accounts for a Swiss association.

Numbers follow the structure of the Swiss "Kontenrahmen KMU" (1 Aktiven,
2 Passiven, 3 Ertrag, 4-6 Aufwand, 8 ausserordentlich/Steuern) reduced to what
a typical association needs. There is no legal obligation to use a specific
chart of accounts, but the KMU structure is what treasurers and auditors
(Revisoren) in Switzerland expect.

Beancount needs the five root types Assets/Liabilities/Equity/Income/Expenses;
the account name is ``<Root>:<Nummer>-<Name>``, the German display label is
stored as ``name`` metadata on the ``open`` directive.
"""

from __future__ import annotations

import re
from pathlib import Path

from .errors import UserError
from .i18n import N_, _
from .util import CURRENCY, ascii_slug, bean_text

ROOTS = {
    "Assets": N_("Aktiven"),
    "Liabilities": N_("Fremdkapital"),
    "Equity": N_("Vereinsvermögen"),
    "Income": N_("Ertrag"),
    "Expenses": N_("Aufwand"),
}

# (root, number, label, role)
DEFAULT_ACCOUNTS: list[tuple[str, str, str, str]] = [
    ("Assets", "1000", N_("Kasse"), "money"),
    ("Assets", "1020", N_("Bank"), "money"),
    ("Assets", "1100", N_("Forderungen Mitglieder"), "receivable"),
    ("Assets", "1140", N_("Übrige Forderungen"), ""),
    ("Assets", "1300", N_("Aktive Rechnungsabgrenzung"), ""),
    ("Assets", "1500", N_("Material und Mobiliar"), ""),
    ("Liabilities", "2000", N_("Verbindlichkeiten"), "payable"),
    ("Liabilities", "2300", N_("Passive Rechnungsabgrenzung"), ""),
    ("Liabilities", "2600", N_("Rückstellungen"), ""),
    ("Equity", "2800", N_("Vereinsvermögen"), "equity"),
    ("Equity", "2970", N_("Ergebnisvortrag"), "earnings"),
    ("Income", "3000", N_("Mitgliederbeiträge"), "fees"),
    ("Income", "3100", N_("Spenden und Gönnerbeiträge"), "donations"),
    ("Income", "3200", N_("Sponsoring"), ""),
    ("Income", "3400", N_("Erträge Anlässe"), ""),
    ("Income", "3600", N_("Beiträge öffentliche Hand"), ""),
    ("Income", "3800", N_("Übriger Ertrag"), "other_income"),
    ("Income", "6950", N_("Finanzertrag"), ""),
    ("Expenses", "4000", N_("Aufwand Anlässe"), ""),
    ("Expenses", "4400", N_("Material"), ""),
    ("Expenses", "5000", N_("Entschädigungen"), ""),
    ("Expenses", "6000", N_("Raumaufwand und Miete"), ""),
    ("Expenses", "6300", N_("Versicherungen"), ""),
    ("Expenses", "6500", N_("Verwaltungsaufwand"), ""),
    ("Expenses", "6570", N_("Informatik"), ""),
    ("Expenses", "6600", N_("Kommunikation und Werbung"), ""),
    ("Expenses", "6900", N_("Finanzaufwand und Bankspesen"), ""),
    ("Expenses", "8900", N_("Steuern"), ""),
]

OPEN_DATE = "2000-01-01"


def account_name(root: str, number: str, label: str) -> str:
    if root not in ROOTS:
        raise UserError(_("Unbekannter Kontotyp %(root)s", root=root))
    number = "".join(c for c in number if c.isdigit())
    if not number:
        raise UserError(_("Kontonummer fehlt"))
    slug = ascii_slug(label)
    return f"{root}:{number}-{slug}" if slug else f"{root}:{number}"


def open_directive(account: str, label: str, role: str = "", date: str = OPEN_DATE,
                   currency: str = "CHF") -> str:
    if not CURRENCY.fullmatch(currency or ""):
        raise UserError(_("Ungültige Währung %(currency)s", currency=currency))
    if role and not re.fullmatch(r"[a-z_]+", role):
        raise ValueError(f"invalid account role {role!r}")
    lines = [f"{date} open {account} {currency}", f'  name: "{bean_text(label)}"']
    if role:
        lines.append(f'  role: "{role}"')
    return "\n".join(lines) + "\n"


def write_initial_ledger(ledger_dir: Path, settings: dict) -> None:
    ledger_dir.mkdir(parents=True, exist_ok=True)
    (ledger_dir / "years").mkdir(exist_ok=True)
    cur = settings.get("currency", "CHF")
    if not CURRENCY.fullmatch(cur or ""):
        raise UserError(_("Ungültige Währung %(currency)s", currency=cur))
    title = bean_text(settings.get("name", "Verein"))
    earnings = account_name("Equity", "2970", _("Ergebnisvortrag"))
    equity = account_name("Equity", "2800", _("Vereinsvermögen"))
    main = f'''; Zäme – Buchhaltung des Vereins (beancount)
; Diese Datei wird von der Applikation gepflegt; Buchungen liegen in years/.
option "title" "{title}"
option "operating_currency" "{cur}"
option "name_assets" "Assets"
option "account_previous_earnings" "{earnings}"
option "account_current_earnings" "{earnings}"
option "account_previous_balances" "{equity}"
option "inferred_tolerance_default" "{cur}:0.005"

{OPEN_DATE} commodity {cur}
include "accounts.beancount"
include "years/*.beancount"
'''
    (ledger_dir / "main.beancount").write_text(main, encoding="utf-8")
    chunks = ["; Kontenplan (angelehnt an Kontenrahmen KMU)\n"]
    for root, number, label, role in DEFAULT_ACCOUNTS:
        label = _(label)  # in the language the association is created in
        chunks.append(open_directive(account_name(root, number, label), label, role, currency=cur))
    (ledger_dir / "accounts.beancount").write_text("\n".join(chunks), encoding="utf-8")
    import datetime as _dt
    year_file = ledger_dir / "years" / f"{_dt.date.today().year}.beancount"
    if not year_file.exists():
        year_file.write_text(f"; Buchungen {_dt.date.today().year}\n", encoding="utf-8")
