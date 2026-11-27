"""Core hooks of the groups module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from . import core as G


def personal_data(ctx, member_id: str | None) -> dict:
    groups = G.Groups(ctx.repo, ctx.members, ctx.users).personal_data(member_id) if member_id else {}
    return {**groups, "calendar_feed": G.has_token(ctx.repo, member_id)}


def forget_member(ctx, member_id: str):
    """The calendar token is in .zaeme/, outside the commit: it goes only once the deletion is
    committed (``members.member_delete`` runs what this returns), never on its rollback."""
    repo = ctx.repo
    return lambda: G.remove_token(repo, member_id)
