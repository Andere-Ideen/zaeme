"""Budget: one fiscal year's budget per account, edited by the treasurer; copy last year's budget.

Budget and difference columns in the annual accounts come from ``report_column()`` (used by
``GET /api/finance/reports`` while the module is on).
"""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ...api import serialize as S
from ...api.deps import Ctx, module, require
from ...api.schemas import Account, Money, Out
from ...core.i18n import _
from ...core.util import fiscal_year, fiscal_year_by_label
from . import core as budget

router = APIRouter(prefix="/api/budget", tags=["budget"], dependencies=[Depends(module("budget"))])


class BudgetIn(BaseModel):
    fy: str
    amounts: dict[str, str]


class BudgetCopyIn(BaseModel):
    fy: str


class BudgetLine(Out):
    account: Account
    amount: Money | None
    prev_budget: Money | None
    prev_actual: Money


class BudgetSums(Out):
    sum_income: Money
    sum_expenses: Money
    result: Money


class BudgetView(Out):
    fy: str
    fys: list[str]
    prev_label: str
    closed: bool
    empty: bool
    prev_empty: bool
    income: list[BudgetLine]
    expenses: list[BudgetLine]
    sums: BudgetSums
    prev_sums: BudgetSums
    prev_actual_sums: BudgetSums


class BudgetSaved(Out):
    fy: str
    lines: int
    message: str


class BudgetCell(Out):
    budget: Money
    diff: Money


class ReportBudget(Out):
    """Budget and difference (actual - budget) next to the income statement."""
    empty: bool
    accounts: dict[str, BudgetCell]
    sum_income: BudgetCell
    sum_expenses: BudgetCell
    result: BudgetCell


def _cell(c: dict) -> dict:
    return {"budget": S.money(c["budget"]), "diff": S.money(c["diff"])}


def report_column(ctx: Ctx, label: str, statement: dict) -> dict:
    amounts = budget.load(ctx.repo, label)
    cmp = budget.compare(ctx.ledger, amounts, statement)
    return {"empty": not amounts, "accounts": {k: _cell(v) for k, v in cmp["accounts"].items()},
            **{k: _cell(cmp[k]) for k in ("sum_income", "sum_expenses", "result")}}


def _label(ctx: Ctx, fy: str | None) -> str:
    if fy:
        return budget.check_label(ctx.repo, fy)
    return fiscal_year(dt.date.today(), int(ctx.settings.get("fiscal_year_start_month", 1)))[2]


@router.get("", response_model=BudgetView)
def view(fy: str | None = None, ctx: Ctx = Depends(require("finance.read"))):
    """The budget of a fiscal year, with last year's budget and actual figures for comparison."""
    label = _label(ctx, fy)
    prev = budget.previous(ctx.repo, label)
    amounts, prev_amounts = budget.load(ctx.repo, label), budget.load(ctx.repo, prev)
    start, end, __ = fiscal_year_by_label(prev, int(ctx.settings.get("fiscal_year_start_month", 1)))
    stmt = ctx.ledger.income_statement(start, end)
    actual = {a.name: v for a, v in stmt["income"] + stmt["expenses"]}
    lines = {"Income": [], "Expenses": []}
    for a in budget.accounts(ctx.ledger, {**amounts, **prev_amounts}):
        lines[a.root].append({"account": S.account(a), "amount": S.money(amounts[a.name]) if a.name in amounts else None,
                              "prev_budget": S.money(prev_amounts[a.name]) if a.name in prev_amounts else None,
                              "prev_actual": S.money(actual.get(a.name, 0))})
    return {"fy": label, "fys": budget.years(ctx.repo, ctx.ledger), "prev_label": prev,
            "closed": budget.is_closed(ctx.repo, label), "empty": not amounts, "prev_empty": not prev_amounts,
            "income": lines["Income"], "expenses": lines["Expenses"],
            "sums": _sums(budget.totals(ctx.ledger, amounts)), "prev_sums": _sums(budget.totals(ctx.ledger, prev_amounts)),
            "prev_actual_sums": _sums(stmt)}


def _sums(s: dict) -> dict:
    return {k: S.money(s[k]) for k in ("sum_income", "sum_expenses", "result")}


@router.put("", response_model=BudgetSaved)
def save(body: BudgetIn, ctx: Ctx = Depends(require("finance.write"))):
    label = budget.check_label(ctx.repo, body.fy)
    with ctx.write(f"Budget {label} gespeichert"):
        saved = budget.save(ctx.repo, ctx.ledger, label, body.amounts)
    return {"fy": label, "lines": len(saved), "message": _("Budget %(year)s gespeichert.", year=label)}


@router.post("/copy", response_model=BudgetSaved)
def copy(body: BudgetCopyIn, ctx: Ctx = Depends(require("finance.write"))):
    """Last year's budget as the start of this one (only into an empty budget)."""
    label = budget.check_label(ctx.repo, body.fy)
    prev = budget.previous(ctx.repo, label)
    with ctx.write(f"Budget {prev} nach {label} übernommen"):
        saved = budget.copy_previous(ctx.repo, ctx.ledger, label)
    return {"fy": label, "lines": len(saved),
            "message": _("Budget %(prev)s übernommen. Passe die Beträge an und speichere.", prev=prev)}
