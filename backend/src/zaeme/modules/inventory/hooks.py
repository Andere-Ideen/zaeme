"""Core hooks of the inventory module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from ...core.members import full_name
from . import core


def personal_data(ctx, member_id: str | None) -> dict:
    return {"inventory_loans": core.personal_data(ctx.repo, member_id)}


def delete_blockers(ctx, member_id: str) -> list[str]:
    """Not while the member still has an item of the association (the files count, module on or off)."""
    try:
        core.ensure_returned(ctx.repo, member_id, full_name(ctx.members.get(member_id)))
    except core.InventoryError as exc:
        return [str(exc)]
    return []


def forget_member(ctx, member_id: str) -> None:
    core.forget_member(ctx.repo, member_id)
