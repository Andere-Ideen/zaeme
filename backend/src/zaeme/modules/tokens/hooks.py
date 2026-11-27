"""Core hooks of the tokens module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from . import core


def personal_data(ctx, member_id: str | None) -> dict:
    return {"api_tokens": core.personal_data(ctx.tokens, ctx.user["username"])}
