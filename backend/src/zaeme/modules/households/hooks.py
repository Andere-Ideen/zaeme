"""Core hooks of the households module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from . import core


def personal_data(ctx, member_id: str | None) -> dict:
    return {"households": core.personal_data(ctx.repo, member_id)}


def forget_member(ctx, member_id: str) -> None:
    core.forget_member(ctx.repo, member_id)
