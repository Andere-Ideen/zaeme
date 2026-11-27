"""Core hooks of the oidc module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from . import core


def personal_data(ctx, member_id: str | None) -> dict:
    """The DSG export: which provider account the login is linked to (issuer and ``sub``)."""
    return {"oidc_link": core.personal_data(ctx.repo, ctx.user["username"] if ctx.user else None)}


def forget_member(ctx, member_id: str):
    """The link and the sessions live in .zaeme/, outside the commit: they go only once the deletion
    is committed (``members.member_delete`` runs what this returns), never on its rollback.
    The links are found by member ID, so this still works with the login gone."""
    repo = ctx.repo
    return lambda: core.forget_member(repo, member_id)
