"""Core hooks of the events module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from . import core


def personal_data(ctx, member_id: str | None) -> dict:
    return {"event_signups": core.personal_data(ctx.repo, member_id)}
