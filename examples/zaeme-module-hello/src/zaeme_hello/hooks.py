"""Core hooks: what the module stores about a member is in the member's export (Art. 25 DSG) and
goes when the member's data is deleted. Both run also while the module is switched off."""

from __future__ import annotations

from . import core


def personal_data(ctx, member_id: str | None) -> dict:
    return {"read": core.marks(ctx.repo).get(member_id) if member_id else None}


def forget_member(ctx, member_id: str) -> None:
    core.forget(ctx.repo, member_id)
