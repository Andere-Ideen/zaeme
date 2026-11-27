"""Core hooks of the employment module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

import datetime as dt

from ...core import pain001
from ...core.i18n import _
from . import core as C


def personal_data(ctx, member_id: str | None) -> dict:
    """The member's employments, payslips and entries (Art. 25 DSG), also while the module is off."""
    data = C.personal_data(ctx.repo, member_id)
    data.pop("person", None)
    return {"employment": data}


def keep_until(ctx, member_id: str) -> dt.date | None:
    """Payslips are vouchers: 10 years after the end of the year of the last one (Art. 958f OR)."""
    return C.keep_until(ctx.repo, member_id)


def delete_blockers(ctx, member_id: str) -> list[str]:
    today = dt.date.today()
    if any(C.active(e, today, dt.date.max) for e in C.employments(ctx.repo, member_id)):
        return [_("Die Person hat eine laufende Anstellung.")]
    return []


def forget_member(ctx, member_id: str) -> None:
    C.forget(ctx.repo, member_id)


def reverse_guard(ledger, txn) -> str | None:
    """The wage was paid out: cancelling only the payslip's booking would leave the person's account
    in debit and hide the payment behind the status "storniert"."""
    if txn.kind != C.WAGE or not txn.meta.get("payslip"):
        return None
    number = str(txn.meta["payslip"])
    if any(p.kind == C.PAYMENT and str(p.meta.get("payslip", "")) == number and not p.reversed_by
           for p in ledger.transactions()):
        return _("Die Lohnabrechnung %(number)s ist schon ausbezahlt. Bitte zuerst die Auszahlung stornieren.",
                 number=number)
    return None


def bank_candidates(ctx) -> list:
    """The payslips the bank import may recognise in a statement (open or already paid)."""
    from ..bank import core as bank   # only called by the bank module

    out = []
    employments = {e["id"]: e for e in C.employments(ctx.repo)}
    for ps in C.payslips(ctx.repo, ctx.ledger):
        if ps.status not in (C.BOOKED, C.PAID) or ps.payout <= 0:
            continue
        e = employments.get(ps.record["employment"]) or {}
        iban = str(e.get("iban") or "")
        out.append(bank.Due(ps.number, ps.payout, pain001.normalize_iban(iban) if pain001.iban_ok(iban) else "",
                            C.person_name(ctx.repo, ctx.members, ps.record["person"]), ps.payment_id,
                            module="employment"))
    return out


def bank_pay(ctx, ledger, number: str, *, date, money_account: str, user: str, meta: dict) -> list[str]:
    """Book a payout the bank import recognised."""
    return C.pay(ledger, [C.payslip(ctx.repo, ledger, number)], date=date, money_account=money_account, user=user,
                 meta=meta)
