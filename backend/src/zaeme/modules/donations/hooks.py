"""Core hooks of the donations module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from . import core


def personal_data(ctx, member_id: str | None) -> dict:
    return {"donations": core.personal_data(ctx.ledger, member_id)}
