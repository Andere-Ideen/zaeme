"""The budget per fiscal year, next to the books (``budget/<year>.yaml``).

The general assembly approves a budget for the coming year, usually together with the annual
accounts. Zäme keeps it as one small YAML file per fiscal year: top-level income and expense
account -> amount as a string, both as positive numbers like in the income statement::

    Income:3000-Mitgliederbeitraege: '2500.00'
    Expenses:6000-Raumaufwand-Und-Miete: '2400.00'

The ledger stays untouched: a budget is a plan, not a booking. The file of a fiscal year starting
in another month than January is named after both years (``2025-26.yaml`` for ``2025/26``).
"""

from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

from ...core.errors import UserError
from ...core.i18n import _
from ...core.ledger import Ledger
from ...core.repo import DataRepo
from ...core.util import fiscal_year, fiscal_year_by_label, parse_date, to_money

DIR = "budget"
ROOTS = ("Income", "Expenses")
ZERO = Decimal("0.00")
_LABEL = re.compile(r"^\d{4}(/\d{2})?$")


def _start_month(repo: DataRepo) -> int:
    return int(repo.settings.get("fiscal_year_start_month", 1))


def check_label(repo: DataRepo, label: str) -> str:
    """The fiscal year label as the books write it ("2026", "2025/26"), or a user error."""
    label = str(label or "").strip()
    if not _LABEL.match(label) or fiscal_year_by_label(label, _start_month(repo))[2] != label:
        raise UserError(_("Ungültiges Geschäftsjahr: %(label)s", label=label[:20]))
    return label


def filename(label: str) -> str:
    return label.replace("/", "-") + ".yaml"


def previous(repo: DataRepo, label: str) -> str:
    return fiscal_year_by_label(str(int(label[:4]) - 1), _start_month(repo))[2]


def years(repo: DataRepo, ledger: Ledger) -> list[str]:
    """Fiscal years to choose from: those of the books, the next one (to plan it) and every year with a budget."""
    start = _start_month(repo)
    labels = set(ledger.fiscal_years())
    today = fiscal_year(dt.date.today(), start)
    labels.add(fiscal_year(today[1] + dt.timedelta(days=1), start)[2])
    folder = repo.file(DIR)
    if folder.is_dir():
        for p in folder.glob("*.yaml"):
            label = p.stem.replace("-", "/")
            if _LABEL.match(label):
                labels.add(label)
    return sorted(labels, reverse=True)


def load(repo: DataRepo, label: str) -> dict[str, Decimal]:
    """The budget of one fiscal year (empty when there is none)."""
    # text=True: every value stays a string, so a hand-written 2500.10 never becomes a float
    raw = repo.read_data(DIR, filename(label), text=True) or {}
    if not isinstance(raw, dict):
        raise UserError(_("Die Budget-Datei %(file)s ist ungültig.", file=f"{DIR}/{filename(label)}"))
    return {str(k): to_money(v) for k, v in raw.items()}


def accounts(ledger: Ledger, keep: dict | None = None):
    """The accounts a budget has lines for: open top-level income and expense accounts, plus closed
    ones that the budget already names (so an old budget still adds up)."""
    keep = keep or {}
    return [a for a in ledger.accounts(list(ROOTS), include_closed=True) if not a.closed or a.name in keep]


def is_closed(repo: DataRepo, label: str) -> bool:
    """A closed fiscal year keeps the budget it had: the general assembly approved the accounts with it."""
    closed = parse_date(repo.settings.get("closed_through"))
    return bool(closed and fiscal_year_by_label(label, _start_month(repo))[1] <= closed)


def save(repo: DataRepo, ledger: Ledger, label: str, amounts: dict) -> dict[str, Decimal]:
    """Write the budget of a fiscal year (inside ``repo.write``). Empty and zero lines are left out;
    a budget without lines removes the file."""
    if is_closed(repo, label):
        raise UserError(_("Das Geschäftsjahr %(year)s ist abgeschlossen; sein Budget bleibt, wie es war.", year=label))
    old = load(repo, label)
    allowed = {a.name for a in accounts(ledger, old)}
    clean: dict[str, Decimal] = {}
    for name, value in (amounts or {}).items():
        if value is None or str(value).strip() == "":
            continue  # an empty field (also of a closed account that only last year's budget names)
        if name not in allowed:
            raise UserError(_("Kein Ertrags- oder Aufwandkonto: %(account)s", account=str(name)[:80]))
        amount = to_money(value)
        if amount < 0:
            raise UserError(_("Budgetbeträge sind positiv, auch beim Aufwand: %(account)s", account=name))
        if amount:
            clean[name] = amount
    if not clean:
        repo.remove_data(f"{DIR}/{filename(label)}")
        return clean
    head = (f"Budget {label} ({repo.settings.get('currency', 'CHF')}), Konto: Betrag. "
            "Änderungen am besten in der App vornehmen.")
    # comments written by hand in the file stay (round trip, ``core/datafile.py``)
    repo.write_data(f"{DIR}/{filename(label)}", {k: f"{v:.2f}" for k, v in sorted(clean.items())},
                    header=head, text=True)
    return clean


def copy_previous(repo: DataRepo, ledger: Ledger, label: str) -> dict[str, Decimal]:
    """Take over last year's budget as the start of this one (only into an empty budget)."""
    prev = previous(repo, label)
    source = load(repo, prev)
    if not source:
        raise UserError(_("Für %(year)s gibt es kein Budget.", year=prev))
    if load(repo, label):
        raise UserError(_("Das Budget %(year)s hat schon Beträge. Lösche sie zuerst, wenn du das Vorjahr übernehmen willst.",
                          year=label))
    open_accounts = {a.name for a in accounts(ledger)}
    return save(repo, ledger, label, {k: v for k, v in source.items() if k in open_accounts})


def totals(ledger: Ledger, amounts: dict[str, Decimal]) -> dict[str, Decimal]:
    """Sums of a budget: income, expenses and the planned result."""
    roots = {a.name: a.root for a in ledger.accounts(list(ROOTS), include_closed=True)}
    income = sum((v for k, v in amounts.items() if roots.get(k) == "Income"), ZERO)
    expenses = sum((v for k, v in amounts.items() if roots.get(k) == "Expenses"), ZERO)
    return {"sum_income": income, "sum_expenses": expenses, "result": income - expenses}


def compare(ledger: Ledger, amounts: dict[str, Decimal], statement: dict) -> dict:
    """Budget and difference (actual - budget) per account and for the sums of an income statement."""
    actual = {a.name: v for a, v in statement["income"] + statement["expenses"]}
    lines = {name: (amounts.get(name, ZERO), actual.get(name, ZERO)) for name in set(actual) | set(amounts)}
    sums = totals(ledger, amounts)
    return {"accounts": {k: {"budget": b, "diff": a - b} for k, (b, a) in lines.items()},
            **{k: {"budget": sums[k], "diff": statement[k] - sums[k]} for k in ("sum_income", "sum_expenses", "result")}}
