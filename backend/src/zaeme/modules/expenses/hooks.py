"""Core hooks of the expenses module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from ...core.i18n import _
from . import core


def personal_data(ctx, member_id: str | None) -> dict:
    return {"expense_claims": core.personal_data(ctx.repo, member_id)}


def reverse_guard(ledger, txn) -> str | None:
    """The payout really left the bank: cancelling only the approval would leave the member's
    payable account in debit and hide the payment behind the status "storniert"."""
    if txn.kind != "claim" or not txn.meta.get("claim"):
        return None
    claim = str(txn.meta["claim"])
    if any(p.kind == "claim-payment" and str(p.meta.get("claim", "")) == claim and not p.reversed_by
           for p in ledger.transactions()):
        return _("Die Spesenabrechnung %(id)s ist schon ausbezahlt. Bitte zuerst die Auszahlung stornieren.", id=claim)
    return None
