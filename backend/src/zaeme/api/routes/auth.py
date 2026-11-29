"""Session, login, logout, invitations and the static vocabulary the frontend shows."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ... import __version__
from ...core import i18n, modules
from ...modules.mail.tasks import RESET_JOB
from ...modules.oidc import core as oidc
from ...core.auth import PERMISSIONS, ROLES, AuthError, RateLimiter, Users
from ...core.chart import ROOTS
from ...core.i18n import _
from ...core.ledger import INVOICE_STATUSES
from ...core.members import BOARD_FIELDS, SELF_FIELDS, STATUSES, custom_fields
from .. import serialize as S
from ..deps import Ctx, ctx_dep, reader
from ..schemas import Category, MessageOut, Out, Partial

router = APIRouter(prefix="/api", tags=["auth"])


class Login(BaseModel):
    username: str
    password: str


class Code(BaseModel):
    code: str


TOTP_PENDING_SECONDS = 300


class Forgot(BaseModel):
    login: str


class NewPassword(BaseModel):
    password: str
    password2: str


class SessionUser(Out):
    username: str
    member_id: str | None
    roles: list[str]
    name: str
    permissions: list[str]


class Association(Out):
    name: str
    language: str


class OidcLogin(Out):
    """The login page's button "Anmelden mit <label>" (module ``oidc``, a provider set up)."""
    label: str
    password_login: bool               # false: logins with a link use the provider only


class Session(Out):
    csrf: str
    language: str
    languages: dict[str, str]
    association: Association
    version: str
    modules: list[str]
    password_reset: bool     # "forgot password" works here: e-mail and a public address
    oidc: OidcLogin | None   # login with OpenID Connect is offered (module "oidc")
    user: SessionUser | None


class LoginResult(Session, Partial):
    totp_required: bool = False   # password correct, the code from the authenticator app comes next


class LogoutResult(Session, Partial):
    logout_url: str = ""          # the provider's logout (an OIDC session, RP-initiated logout): go there next


class InviteInfo(Out):
    username: str
    linked: bool             # the login signs in with the provider (module oidc): the page leads there
    provider: str            # the provider's button label; "" when the login has no link
    password_login: bool     # a password can be set and used; false: this login signs in with the provider only


class InviteRedeemed(Out):
    username: str
    message: str


class FieldDef(Out):
    key: str
    label: str
    type: str


class CustomFieldDef(Out):
    """A custom member field from the settings; the value is ``member.custom[key]``, the form name
    ``custom.<key>``."""

    key: str
    label: str
    type: str
    options: list[str]
    member_visible: bool
    member_editable: bool


class Permission(Out):
    key: str
    label: str
    roles: list[str]


class Meta(Out):
    roles: dict[str, str]
    statuses: dict[str, str]
    permissions: list[Permission]
    self_fields: list[FieldDef]
    board_fields: list[FieldDef]
    custom_fields: list[CustomFieldDef]
    categories: list[Category]
    invoice_statuses: dict[str, str]
    roots: dict[str, str]
    currency: str
    languages: dict[str, str]
    mail: bool


def reset_base(ctx: Ctx) -> str | None:
    """The address for a password-reset link, or None while "forgot password" can't work here:
    without e-mail, or without a public address (``ZAEME_BASE_URL``)."""
    return ctx.public_base() if ctx.has("mail") else None


def oidc_login(ctx: Ctx) -> dict | None:
    client = oidc.usable(ctx.repo, ctx.config) if ctx.has("oidc") else None
    return {"label": client.button, "password_login": client.password_login} if client else None


def session_info(ctx: Ctx) -> dict:
    cfg = ctx.settings
    info = {
        "csrf": ctx.csrf_token(),
        "language": i18n.get_lang(),
        "languages": i18n.LANGUAGES,
        "association": {"name": cfg.get("name", ""), "language": cfg.get("language", i18n.DEFAULT)},
        "version": __version__,
        "modules": sorted(ctx.modules),
        "password_reset": reset_base(ctx) is not None,
        "oidc": oidc_login(ctx),
        "user": None,
    }
    if ctx.user:
        info["user"] = {
            "username": ctx.user["username"], "member_id": ctx.user.get("member_id"),
            "roles": ctx.user.get("roles", []), "name": S.member(ctx.member)["name"] if ctx.member else "",
            "permissions": sorted(p for p in PERMISSIONS if ctx.can(p)),
        }
    return info


@router.get("/session", response_model=Session)
def get_session(ctx: Ctx = Depends(ctx_dep)):
    """Who is logged in, the CSRF token for writes, and the language the API answers in."""
    return session_info(ctx)


@router.post("/auth/login", response_model=LoginResult)
def login(body: Login, ctx: Ctx = Depends(ctx_dep)):
    login_name = body.username.strip().lower()
    limiter: RateLimiter = ctx.request.app.state.limiter
    ip = ctx.request.client.host if ctx.request.client else "-"
    key = f"{ip}|{login_name}"
    if limiter.blocked(key) or limiter.blocked(ip):
        raise HTTPException(429, _("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen."))
    username = login_name
    if "@" in login_name:
        m = ctx.members.by_email(login_name)
        u = ctx.users.for_member(m["id"]) if m else None
        username = u["username"] if u else login_name
    if not ctx.users.verify(username, body.password):
        limiter.fail(key)
        limiter.fail(ip)
        raise HTTPException(401, _("Benutzername oder Passwort ist falsch."))
    limiter.reset(key)
    provider = oidc.password_refused(ctx.repo, ctx.config, username) if ctx.has("oidc") else None
    if provider:   # only after the correct password, so the answer tells a stranger nothing
        raise HTTPException(403, _("Dieses Login meldet sich mit %(label)s an, nicht mit dem Passwort.", label=provider))
    if ctx.totp.enabled(username):
        # password correct; the session starts only after the code from the app
        ctx.session.clear()
        # bound to the password: a password change in between ends the half-finished login
        ctx.session["totp_pending"] = {"user": username, "at": int(time.time()),
                                       "pwv": Users.session_version(ctx.users.get(username))}
        return dict(session_info(ctx), totp_required=True)
    return _start_session(ctx, username)


def _start_session(ctx: Ctx, username: str) -> dict:
    u = ctx.users.get(username)
    ctx.session.clear()  # a new session on login (no session fixation), with a new CSRF token
    ctx.session["user"] = username
    ctx.session["pwv"] = Users.session_version(u)
    ctx.user, ctx.member = u, ctx.members.get(u.get("member_id"))
    return session_info(ctx)


@router.post("/auth/totp", response_model=Session)
def login_code(body: Code, ctx: Ctx = Depends(ctx_dep)):
    """Second step of the login: the code from the authenticator app, or a recovery code."""
    pending = ctx.session.get("totp_pending") or {}
    username = pending.get("user")
    if not username or time.time() - pending.get("at", 0) > TOTP_PENDING_SECONDS:
        ctx.session.pop("totp_pending", None)
        raise HTTPException(401, _("Bitte erneut anmelden."))
    limiter: RateLimiter = ctx.request.app.state.limiter
    key = f"totp|{username}"
    if limiter.blocked(key):
        raise HTTPException(429, _("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen."))
    u = ctx.users.get(username)
    if not u or pending.get("pwv") != Users.session_version(u):
        ctx.session.pop("totp_pending", None)
        raise HTTPException(401, _("Bitte erneut anmelden."))
    zsid = pending.get("oidc")
    if zsid and not oidc.session_alive(ctx.repo, zsid, username):
        # the provider's back-channel logout (or an unlink) ended it during this step
        ctx.session.pop("totp_pending", None)
        raise HTTPException(401, _("Bitte erneut anmelden."))
    if not u.get("active") or not ctx.totp.check(username, body.code):
        limiter.fail(key)
        raise HTTPException(401, _("Der Code stimmt nicht."))
    limiter.reset(key)
    info = _start_session(ctx, username)
    if zsid:   # the first step was the OpenID provider: the session can end by its logout
        ctx.session["oidc"] = zsid
        oidc.use_up_links(ctx.repo, ctx.config, ctx.users, username)
    return info


@router.post("/auth/forgot", response_model=MessageOut)
def forgot_password(body: Forgot, ctx: Ctx = Depends(ctx_dep)):
    """Send a short-lived link to set a new password, by e-mail to the member's address.

    The answer is the same whether the login exists or not, so nobody can find out who is a member.
    It also takes the same time: a known and an unknown login take the same steps here and
    queue one job each; the worker makes the link (a commit) and queues the mail, and does nothing
    for a request without a login to answer. Without e-mail the board creates the link (member page).
    The link never comes from the request's Host header (the sender's choice): without
    ``ZAEME_BASE_URL`` (and not on this computer) the board creates the link here too.
    """
    base = reset_base(ctx)
    if base is None:
        raise HTTPException(404, _("Bitte wende dich an den Vorstand: er kann dir einen Link für ein neues Passwort erstellen."))
    limiter: RateLimiter = ctx.request.app.state.reset_limiter
    login_name = body.login.strip().lower()
    ip = ctx.request.client.host if ctx.request.client else "-"
    if limiter.blocked(ip) or limiter.blocked(login_name):
        raise HTTPException(429, _("Zu viele Anfragen. Bitte später erneut versuchen."))
    limiter.fail(ip)
    limiter.fail(login_name)
    member = ctx.members.by_email(login_name) if "@" in login_name else None
    user = ctx.users.for_member(member["id"]) if member else ctx.users.get(login_name)
    # the account itself is limited too (username and e-mail address are two ways to name it);
    # when it is used up, nothing is sent, with the same answer (never a 429 that would reveal it).
    # An unknown login gets a budget under its own name, so both take the same steps.
    account = f"user|{user['username']}" if user else f"login|{login_name}"
    allowed = not limiter.blocked(account)
    if allowed:
        limiter.fail(account)
    send = bool(user and user.get("active") and allowed)
    ctx.repo.jobs.enqueue(RESET_JOB, {"username": user["username"] if send else "", "link": base + "/invite/"})
    return {"message": _("Falls es dazu ein Login mit E-Mail-Adresse gibt, ist ein Link unterwegs. "
                         "Bitte schau in dein Postfach (auch im Spam-Ordner).")}


@router.post("/auth/logout", response_model=LogoutResult)
def logout(ctx: Ctx = Depends(ctx_dep)):
    """End the session; after a login with OpenID Connect also ``logout_url``, the provider's
    logout page (RP-initiated logout), when it has one."""
    zsid = ctx.session.get("oidc")
    url = oidc.logout(ctx.repo, ctx.config, zsid, ctx.public_base()) if zsid else ""
    ctx.session.clear()
    ctx.user = ctx.member = None
    return dict(session_info(ctx), logout_url=url) if url else session_info(ctx)


@router.get("/auth/invite/{token}", response_model=InviteInfo)
def invite_info(token: str, ctx: Ctx = Depends(ctx_dep)):
    username = ctx.users.find_invite(token)
    if not username:
        raise HTTPException(404, _("Der Link ist ungültig oder abgelaufen"))
    user = ctx.users.get(username)
    member = ctx.members.get(user.get("member_id")) if user and user.get("member_id") else None
    # linked: the provider's sign-in can start here (it needs the instance's public address)
    client = (oidc.provider_for(ctx.repo, ctx.config, user, member)
              if ctx.has("oidc") and ctx.public_base() is not None else None)
    # neither linked nor a password (the client or the link can't be used, password login off):
    # the page sends the person to the board, the same dead end the sign-in page has
    refused = oidc.password_refused(ctx.repo, ctx.config, username) if ctx.has("oidc") else None
    return {"username": username, "linked": client is not None, "provider": client.button if client else refused or "",
            "password_login": refused is None}


@router.post("/auth/invite/{token}", response_model=InviteRedeemed)
def invite_redeem(token: str, body: NewPassword, ctx: Ctx = Depends(ctx_dep)):
    username = ctx.users.find_invite(token)
    if not username:
        raise HTTPException(404, _("Der Link ist ungültig oder abgelaufen"))
    provider = oidc.password_refused(ctx.repo, ctx.config, username) if ctx.has("oidc") else None
    if provider:   # the password could never sign in: don't store one
        raise HTTPException(409, _("Dieses Login meldet sich mit %(label)s an. Ein Passwort für Zäme lässt sich "
                                   "dafür nicht festlegen.", label=provider))
    if body.password != body.password2:
        raise AuthError(_("Die Passwörter stimmen nicht überein"))
    with ctx.repo.write(f"Passwort gesetzt (Einladung) [{username}]"):
        ctx.users.redeem_invite(token, body.password)
    return {"username": username, "message": _("Passwort gesetzt. Bitte jetzt anmelden.")}


CUSTOM_DEFAULTS = {"key": "", "label": "", "type": "text", "options": [], "member_visible": False,
                   "member_editable": False}


OPTIONAL_SELF_FIELDS = {"iban"}    # shown only while a module that uses it is on (Module.member_fields_used)


def fields(defs) -> list[dict]:
    return [{"key": k, "label": _(label), "type": typ} for k, label, typ in defs]


@router.get("/meta", response_model=Meta)
def meta(ctx: Ctx = Depends(reader("members.read", "finance.read"))):
    """Labels and choices in the request's language: roles, statuses, fields, categories …"""
    cats = ctx.settings.get("categories", {})
    hidden = ctx.hidden_perms
    return {
        "roles": {k: _(v) for k, v in ROLES.items()},
        "statuses": {k: _(v) for k, v in STATUSES.items()},
        "permissions": [{"key": k, "label": modules.permission_label(k), "roles": sorted(PERMISSIONS[k])}
                        for k in PERMISSIONS if k not in hidden],
        # a field only a module needs (the IBAN for expense payouts) is asked for while that module is on
        "self_fields": fields(f for f in SELF_FIELDS if f[0] not in OPTIONAL_SELF_FIELDS
                              or f[0] in modules.member_fields_used(ctx.modules)),
        "board_fields": fields(BOARD_FIELDS),
        # the board sees every field, a member only those visible to members
        "custom_fields": [{k: f.get(k, d) for k, d in CUSTOM_DEFAULTS.items()}
                          for f in custom_fields(ctx.settings, "board" if ctx.can("members.read") else "self")],
        "categories": [{"key": k, "label": _(c.get("label", k)), "fee": S.money(c.get("fee", 0)),
                        "household": bool(c.get("household"))}
                       for k, c in cats.items()],
        "invoice_statuses": {s: _(s) for s in INVOICE_STATUSES},
        "roots": {k: _(v) for k, v in ROOTS.items()},
        "currency": ctx.settings.get("currency", "CHF"),
        "languages": i18n.LANGUAGES,
        "mail": ctx.has("mail"),
    }
