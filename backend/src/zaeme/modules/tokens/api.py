"""API tokens: list, create (shown once), revoke.

``tokens.manage`` (board, treasurer, admin) creates tokens for its own login and sees and revokes
them; ``users.manage`` (admin) sees and revokes everyone's. How a token is checked on a request:
``api/deps.py`` (``login_dep``, ``require``).
"""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ...api.deps import Ctx, module, require
from ...api.schemas import Date, KeyLabel, MessageOut, Out
from ...core import events
from ...core.auth import PERMISSION_LABELS
from ...core.i18n import _
from ...core.members import full_name
from . import core as tokens

router = APIRouter(prefix="/api/tokens", tags=["tokens"], dependencies=[Depends(module("tokens"))])
MANAGE = tokens.MANAGE
DEFAULT_DAYS = 90


class TokenIn(BaseModel):
    name: str
    scope: list[str]
    expires: str           # ISO date, at most MAX_DAYS ahead


class TokenOut(Out):
    id: str
    name: str
    user: str               # the login it acts for
    by: str                 # that login's member name (else the login)
    scope: list[KeyLabel]
    created: str            # ISO timestamp
    expires: Date
    last_used: str | None   # ISO timestamp, at most a minute behind
    state: str              # "active", "expired", "inactive" (the login is off or deleted) or "ended"
                            # (new password, two-factor changed, tokens.manage taken away)
    mine: bool


class TokenList(Out):
    rows: list[TokenOut]    # newest first
    scopes: list[KeyLabel]  # what a new token of this login may read
    all: bool               # the list has every login's tokens (users.manage)
    max_days: int
    default_expires: Date


class TokenCreated(Out):
    token: TokenOut
    secret: str             # the token itself: shown once, never again
    message: str


def scope_labels(scope) -> list[dict]:
    return [{"key": p, "label": _(PERMISSION_LABELS[p])} for p in tokens.SCOPES if p in scope]


def out(ctx: Ctx, e: dict) -> dict:
    u = ctx.users.get(e.get("user", ""))
    m = ctx.members.get(u.get("member_id")) if u else None
    state = tokens.state(e, u, ctx.totp)
    return {"id": e["id"], "name": e.get("name", ""), "user": e.get("user", ""),
            "by": full_name(m) if m else e.get("user", ""), "scope": scope_labels(e.get("scope") or ()),
            "created": e.get("created", ""), "expires": e.get("expires", ""), "last_used": e.get("last_used"),
            "state": state, "mine": e.get("user") == ctx.user["username"]}


def own_scopes(ctx: Ctx) -> set[str]:
    return {p for p in tokens.SCOPES if ctx.can(p)}


@router.get("", response_model=TokenList)
def token_list(ctx: Ctx = Depends(require(MANAGE))):
    everyone = ctx.can("users.manage")
    rows = ctx.tokens.all() if everyone else ctx.tokens.of(ctx.user["username"])
    return {"rows": [out(ctx, e) for e in rows], "scopes": scope_labels(own_scopes(ctx)), "all": everyone,
            "max_days": tokens.MAX_DAYS,
            "default_expires": (dt.date.today() + dt.timedelta(days=DEFAULT_DAYS)).isoformat()}


@router.post("", status_code=201, response_model=TokenCreated)
def token_create(body: TokenIn, ctx: Ctx = Depends(require(MANAGE))):
    username = ctx.user["username"]
    name, scope, expires = tokens.check_new(body.name, body.scope, body.expires, own_scopes(ctx))
    ctx.tokens.check_room(username, sum(1 for e in ctx.tokens.of(username)
                                        if tokens.state(e, ctx.user, ctx.totp) == "active"))
    tid = ctx.tokens.new_id()
    # .zaeme/tokens.json is not part of the commit (nor of its rollback): the token is stored once
    # the event is committed, so the audit trail never misses a token that works
    with ctx.write(f"API-Token {tid} erstellt"):
        events.append(ctx.repo, tokens.EVENT_CREATED, username, token=tid, name=name, scope=scope, expires=expires)
    secret, entry = ctx.tokens.add(tid, username, name, scope, expires, tokens.binding(ctx.user, ctx.totp))
    return {"token": out(ctx, entry), "secret": secret,
            "message": _("Token «%(name)s» erstellt. Kopiere es jetzt: es wird nur dieses eine Mal angezeigt.", name=name)}


@router.delete("/{token_id}", response_model=MessageOut)
def token_revoke(token_id: str, ctx: Ctx = Depends(require(MANAGE))):
    e = ctx.tokens.get(token_id)
    if not e or (e.get("user") != ctx.user["username"] and not ctx.can("users.manage")):
        raise HTTPException(404)
    with ctx.write(f"API-Token {token_id} widerrufen"):
        # again under the write lock: a concurrent revocation or a deleted login may have removed it,
        # and the event log must not get a second entry; the exception rolls the write back
        e = ctx.tokens.get(token_id)
        if not e or (e.get("user") != ctx.user["username"] and not ctx.can("users.manage")):
            raise HTTPException(404)
        events.append(ctx.repo, tokens.EVENT_REVOKED, ctx.user["username"], token=token_id, name=e.get("name", ""),
                      owner=e.get("user", ""))
        # inside the write, before the commit: should the commit fail, the token is gone anyway
        # (a revocation must never leave a working token behind)
        ctx.tokens.remove(token_id)
    return {"message": _("Token «%(name)s» widerrufen. Es funktioniert ab sofort nicht mehr.", name=e.get("name", ""))}
