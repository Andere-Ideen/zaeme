"""Login with OpenID Connect: the routes of the module ``oidc`` (docs/ARCHITECTURE.md).

* ``POST /api/auth/oidc/start`` (CSRF): a pending login bound to this browser's session; answers
  the provider's authorization URL (never a GET with side effects).
* ``POST /api/auth/oidc/callback`` (CSRF): the SPA page ``/login/oidc`` posts the ``code`` and
  ``state`` the provider sent it (the session cookie is ``SameSite=Strict``, so the provider's
  cross-site redirect can't carry it; the page's own request does). Starts the session, asks for
  the second factor like the password login, or links the account (purpose ``link``).
* ``POST /api/auth/oidc/backchannel-logout``: the provider's logout token (server to server, no
  cookie, no CSRF token) ends the sessions it names.
* ``GET /api/me/oidc``, ``POST /api/me/oidc/link`` and ``/unlink``: the member's own link; both
  changes need the own password (and second factor, if on).
* ``GET/PUT /api/oidc/settings``, ``POST …/remove``, ``POST …/check``: the board's page
  (``settings.manage``; a change needs the own password and second factor). A client from the
  instance configuration or a hosting service is read-only there.
"""

from __future__ import annotations

import logging
import secrets
import threading
import time
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from pydantic import BaseModel

from ...api.deps import Ctx, Services, ctx_dep, module, services_dep, user_dep
from ...api.routes.auth import LoginResult, _start_session, session_info
from ...api.routes.me import check_own_code, check_own_password
from ...api.schemas import MessageOut, Out
from ...core import events
from ...core.auth import RateLimiter, Users
from ...core.i18n import _
from . import client as C
from . import core
from .core import OidcError, OidcSettingsError

log = logging.getLogger("zaeme.oidc")

router = APIRouter(tags=["oidc"], dependencies=[Depends(module("oidc"))])
PERM = "settings.manage"
# per 15 minutes; generous, since behind a proxy without forwarded addresses every browser has the
# proxy's address (the pending logins are capped anyway, core.MAX_PENDING)
STARTS_PER_IP = 120


class OidcStart(BaseModel):
    return_to: str = "/"


class OidcRedirect(Out):
    url: str                           # the provider's authorization endpoint with state, nonce and PKCE


class OidcCallback(BaseModel):
    code: str = ""
    state: str = ""
    error: str = ""                    # the provider's ``error`` (the person cancelled …)


class OidcResult(LoginResult):
    return_to: str = "/"               # where the SPA goes next
    message: str = ""                  # after linking an account


class OidcReauth(BaseModel):
    current_password: str = ""
    code: str = ""                     # the second factor, when it is on


class OidcMine(Out):
    available: bool                    # a provider is set up: linking is possible
    label: str
    linked: bool
    issuer: str
    linked_at: str | None
    by: str                            # "member", "email" or "hosting"
    has_password: bool                 # without a password the link can't be removed here
    needs_code: bool
    password_login: bool               # false: with a link the password no longer logs in


class OidcSettingsIn(OidcReauth):
    issuer: str
    client_id: str
    client_secret: str = ""            # empty: keep the stored one (same issuer and client only)
    scopes: str = ""
    label: str = ""
    password_login: bool = True
    match_email: bool = False
    token_auth: str = ""               # client_secret_basic, client_secret_post, none; "": by the secret


class OidcClientOut(Out):
    issuer: str
    client_id: str
    scopes: str
    label: str
    button: str                        # the text on the login page after "Anmelden mit"
    password_login: bool
    match_email: bool
    token_auth: str
    auth_method: str                   # what is used: token_auth, or derived from the secret
    managed: str                       # "": set here; "env": instance configuration; "hosting": hosting service
    secret_set: bool                   # never the secret itself
    secret_set_at: str | None
    secret_problem: str                # "" or "key" (enter it again)


class OidcSettingsOut(Out):
    client: OidcClientOut | None
    redirect_uri: str                  # to register at the provider
    post_logout_redirect_uri: str
    backchannel_logout_uri: str
    public_address: bool               # ZAEME_BASE_URL is set (or this is localhost): the URIs are final
    needs_code: bool
    allow_private: bool
    allow_http: bool
    linked: int                        # logins with a link to this provider


class OidcCheck(Out):
    ok: bool
    message: str


class BackchannelResult(Out):
    ok: bool


def admin_dep(ctx: Ctx = Depends(user_dep)) -> Ctx:
    ctx.require(PERM)
    return ctx


def _ip(request: Request) -> str:
    return request.client.host if request.client else "-"


_limit_lock = threading.Lock()


def _limiter(request: Request, name: str, limit: int) -> RateLimiter:
    state = request.app.state
    with _limit_lock:
        if not hasattr(state, name):
            setattr(state, name, RateLimiter(limit=limit, window=900))
        return getattr(state, name)


def _client(ctx: Ctx) -> core.Client:
    client = core.usable(ctx.repo, ctx.config)
    if client is None:
        raise OidcError(_("Die Anmeldung mit OpenID Connect ist auf diesem Server nicht eingerichtet."), "not-configured")
    return client


def _base(ctx: Ctx) -> str:
    base = ctx.public_base()
    if base is None:
        raise OidcError(_("Für die Anmeldung mit OpenID Connect braucht diese Instanz ihre öffentliche Adresse "
                          "(ZAEME_BASE_URL). Bitte melde das der Person, die Zäme betreibt."), "no-base-url")
    return base


def _bind(ctx: Ctx) -> str:
    if not ctx.session.get("oidc_bind"):
        ctx.session["oidc_bind"] = secrets.token_urlsafe(24)
    return ctx.session["oidc_bind"]


def _failed(reason: str, request: Request) -> None:
    log.warning("OIDC-Anmeldung abgelehnt (%s) von %s", reason, _ip(request))


# ---------------------------------------------------------------- login
@router.post("/api/auth/oidc/start", response_model=OidcRedirect)
def start(body: OidcStart, ctx: Ctx = Depends(ctx_dep)):
    limiter = _limiter(ctx.request, "oidc_start_limiter", STARTS_PER_IP)
    ip = _ip(ctx.request)
    if limiter.blocked(ip):
        raise HTTPException(429, _("Zu viele Anfragen. Bitte später erneut versuchen."))
    limiter.fail(ip)
    client, base = _client(ctx), _base(ctx)
    return {"url": core.begin(ctx.repo, ctx.config, client, _bind(ctx), core.redirect_uri(base),
                              return_to=body.return_to)}


@router.post("/api/auth/oidc/callback", response_model=OidcResult)
def callback(body: OidcCallback, ctx: Ctx = Depends(ctx_dep)):
    limiter: RateLimiter = ctx.request.app.state.limiter
    key = f"oidc|{_ip(ctx.request)}"
    if limiter.blocked(key):
        raise HTTPException(429, _("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen."))
    try:
        entry = core.take(ctx.repo, body.state, ctx.session.get("oidc_bind"))
        if body.error:
            raise OidcError(_("Die Anmeldung beim Anmeldedienst wurde abgebrochen."), "provider-error")
        client = _client(ctx)
        if client.issuer != entry.get("issuer"):
            raise OidcError(_("Die Anmeldung ist abgelaufen oder ungültig. Bitte erneut anmelden."), "issuer-changed")
        doc = core.discovery(ctx.repo, ctx.config, client)
        tokens = core.exchange(ctx.repo, ctx.config, client, doc, body.code, entry["verifier"], entry["redirect"])
        claims = core.verify_id_token(ctx.repo, ctx.config, client, doc, tokens["id_token"], entry["nonce"], entry["at"])
    except OidcError as exc:
        limiter.fail(key)
        _failed(exc.reason, ctx.request)
        raise
    if entry.get("purpose") == "link":
        return _finish_link(ctx, client, entry, claims)
    name, by_email = core.login_for(ctx.repo, ctx.users, ctx.members, client, claims)
    if name is None:
        limiter.fail(key)
        _failed("unknown-account", ctx.request)
        raise HTTPException(403, core.refused_message())
    if by_email:
        u = ctx.users.get(name)
        with ctx.repo.write(f"Anmeldung mit OpenID Connect verknüpft (E-Mail-Adresse) [{name}]"):
            events.append(ctx.repo, "oidc-linked", name, member=u.get("member_id"), by="email", issuer=client.host)
            core.set_link(ctx.repo, name, u.get("member_id"), client.issuer, claims["sub"], "email")
    zsid = core.register_session(ctx.repo, ctx.config, name, claims, tokens["id_token"])
    return_to = entry.get("return_to") or "/"
    if ctx.totp.enabled(name):
        # the provider said who it is; the code from the app comes next, as after a password
        ctx.session.clear()
        ctx.session["totp_pending"] = {"user": name, "at": int(time.time()),
                                       "pwv": Users.session_version(ctx.users.get(name)), "oidc": zsid}
        return dict(session_info(ctx), totp_required=True, return_to=return_to)
    _start_session(ctx, name)
    ctx.session["oidc"] = zsid
    core.use_up_links(ctx.repo, ctx.config, ctx.users, name)
    return dict(session_info(ctx), return_to=return_to)


def _finish_link(ctx: Ctx, client: core.Client, entry: dict, claims: dict) -> dict:
    name = entry.get("user")
    if not ctx.user or ctx.user["username"] != name:
        raise OidcError(_("Bitte mit dem Login anmelden, das du verknüpfen willst, und es erneut versuchen."), "link-other-user")
    other = core.find(ctx.repo, client.issuer, claims["sub"])
    if other and other != name:
        raise core.OidcLinkTaken(other)
    mid = ctx.user.get("member_id")
    with ctx.write("Anmeldung mit OpenID Connect verknüpft"):
        events.append(ctx.repo, "oidc-linked", name, member=mid, by="member", issuer=client.host)
        core.set_link(ctx.repo, name, mid, client.issuer, claims["sub"], "member", keep=ctx.session.get("oidc"))
    return dict(session_info(ctx), return_to="/me",
                message=_("Verknüpft. Du kannst dich jetzt mit %(label)s anmelden.", label=client.button))


@router.post("/api/auth/oidc/backchannel-logout", response_model=BackchannelResult)
def backchannel_logout(request: Request, logout_token: str = Form(""), services: Services = Depends(services_dep)):
    """OIDC Back-Channel Logout 1.0: the provider ends the sessions of a login (``sid`` or ``sub``)."""
    limiter: RateLimiter = request.app.state.limiter
    key = f"oidc-logout|{_ip(request)}"
    if limiter.blocked(key):
        raise HTTPException(429)
    client = core.usable(services.repo, request.app.state.config)
    try:
        if client is None or not logout_token or len(logout_token) > 16_384:
            raise OidcError("logout token", "logout-missing")
        ended = core.backchannel_logout(services.repo, request.app.state.config, client, logout_token)
    except OidcError as exc:
        limiter.fail(key)
        log.warning("OIDC-Back-Channel-Logout abgelehnt (%s) von %s", exc.reason, _ip(request))
        raise HTTPException(400, _("Ungültige Anfrage.")) from None
    log.info("OIDC-Back-Channel-Logout: %s Sitzung(en) beendet", ended)
    return {"ok": True}


# ---------------------------------------------------------------- the member's own link
@router.get("/api/me/oidc", response_model=OidcMine)
def mine(ctx: Ctx = Depends(user_dep)):
    client = core.usable(ctx.repo, ctx.config)
    name = ctx.user["username"]
    ln = core.link_of(ctx.repo, name)
    linked = bool(ln and client and ln.get("issuer") == client.issuer)
    return {"available": client is not None, "label": client.button if client else "", "linked": linked,
            "issuer": ln.get("issuer", "") if ln else "", "linked_at": ln.get("at") if ln else None,
            "by": ln.get("by", "") if ln else "", "has_password": bool(ctx.users.get(name).get("password_hash")),
            "needs_code": ctx.totp.enabled(name), "password_login": client.password_login if client else True}


def _reauth(ctx: Ctx, body: OidcReauth) -> None:
    if not ctx.users.get(ctx.user["username"]).get("password_hash"):
        raise OidcSettingsError(_("Dein Login hat kein Passwort. Der Vorstand kann dir einen Link erstellen, mit dem du eines festlegst."))
    check_own_password(ctx, body.current_password, _("Dein Passwort stimmt nicht."))
    check_own_code(ctx, body.code)


@router.post("/api/me/oidc/link", response_model=OidcRedirect)
def link(body: OidcReauth, ctx: Ctx = Depends(user_dep)):
    client, base = _client(ctx), _base(ctx)
    _reauth(ctx, body)
    return {"url": core.begin(ctx.repo, ctx.config, client, _bind(ctx), core.redirect_uri(base), purpose="link",
                              return_to="/me", user=ctx.user["username"])}


@router.post("/api/me/oidc/unlink", response_model=MessageOut)
def unlink(body: OidcReauth, ctx: Ctx = Depends(user_dep)):
    name = ctx.user["username"]
    if not core.link_of(ctx.repo, name):
        raise OidcSettingsError(_("Dein Login ist mit keinem Konto verknüpft."))
    _reauth(ctx, body)
    with ctx.write("Anmeldung mit OpenID Connect gelöst"):
        events.append(ctx.repo, "oidc-unlinked", name, member=ctx.user.get("member_id"), by="member")
        core.remove_link(ctx.repo, name)
    ctx.session.pop("oidc", None)
    return {"message": _("Die Verknüpfung ist gelöst. Melde dich ab jetzt mit Benutzername und Passwort an.")}


# ---------------------------------------------------------------- the board's page
def _client_out(c: core.Client | None) -> dict | None:
    if c is None:
        return None
    return {"issuer": c.issuer, "client_id": c.client_id, "scopes": c.scopes, "label": c.label, "button": c.button,
            "password_login": c.password_login, "match_email": c.match_email, "token_auth": c.token_auth,
            "auth_method": c.auth_method, "managed": c.managed, "secret_set": c.secret_set,
            "secret_set_at": c.secret_set_at or None, "secret_problem": c.problem}


def uris(base: str) -> dict:
    base = base.rstrip("/")
    return {"redirect_uri": core.redirect_uri(base), "post_logout_redirect_uri": base + "/",
            "backchannel_logout_uri": base + core.BACKCHANNEL_PATH}


@router.get("/api/oidc/settings", response_model=OidcSettingsOut)
def settings(ctx: Ctx = Depends(admin_dep)):
    c = core.load(ctx.repo, ctx.config)
    base = ctx.public_base()
    return {"client": _client_out(c), **uris(base or ctx.shown_link("")), "public_address": base is not None,
            "needs_code": ctx.totp.enabled(ctx.user["username"]), "allow_private": ctx.config.oidc.allow_private,
            "allow_http": ctx.config.oidc.allow_http,
            "linked": sum(1 for ln in core.links(ctx.repo).values() if c and ln.get("issuer") == c.issuer)}


def _not_managed(ctx: Ctx) -> None:
    if core.managed(ctx.repo, ctx.config):
        raise OidcSettingsError(_("Diese Anmeldung richtet der Betreiber oder Hosting-Dienst ein; sie lässt sich hier nicht ändern."))


def _board_reauth(ctx: Ctx, body: OidcReauth) -> None:
    check_own_password(ctx, body.current_password, _("Dein Passwort stimmt nicht."))
    check_own_code(ctx, body.code)


@router.put("/api/oidc/settings", response_model=MessageOut)
def save(body: OidcSettingsIn, ctx: Ctx = Depends(admin_dep)):
    _not_managed(ctx)
    issuer, __, __, __, __ = core.validate(ctx.config, body.issuer, body.client_id, body.scopes, body.label,
                                           body.token_auth, body.client_secret or None)
    _board_reauth(ctx, body)
    C.discover(issuer, C.options(ctx.config))      # a typo in the address is reported now, not at the first login
    with ctx.write("Anmeldung mit OpenID Connect eingerichtet"):
        _not_managed(ctx)   # again under the lock: the hosting service may have set it up meanwhile
        events.append(ctx.repo, "oidc-configured", ctx.user["username"], issuer=urlsplit(issuer).hostname or "",
                      secret_changed=bool(body.client_secret))
        core.save(ctx.repo, ctx.config, issuer=body.issuer, client_id=body.client_id,
                  client_secret=body.client_secret or None, scopes=body.scopes, label=body.label,
                  password_login=body.password_login, match_email=body.match_email, token_auth=body.token_auth)
    return {"message": _("Gespeichert. Der Anmeldedienst antwortet.")}


@router.post("/api/oidc/settings/remove", response_model=MessageOut)
def remove(body: OidcReauth, ctx: Ctx = Depends(admin_dep)):
    _not_managed(ctx)
    if core.load(ctx.repo, ctx.config, decrypt=False) is None:
        raise OidcSettingsError(_("Es ist kein Anmeldedienst eingerichtet."))
    _board_reauth(ctx, body)
    with ctx.write("Anmeldung mit OpenID Connect entfernt"):
        _not_managed(ctx)   # again under the lock: the hosting service may have set it up meanwhile
        events.append(ctx.repo, "oidc-removed", ctx.user["username"])
        core.remove(ctx.repo)
    return {"message": _("Entfernt. Die Verknüpfungen bleiben gespeichert, falls der Anmeldedienst wieder eingerichtet wird.")}


@router.post("/api/oidc/settings/check", response_model=OidcCheck)
def check(ctx: Ctx = Depends(admin_dep)):
    c = core.load(ctx.repo, ctx.config)
    if c is None:
        raise OidcSettingsError(_("Es ist kein Anmeldedienst eingerichtet."))
    try:
        doc = core.discovery(ctx.repo, ctx.config, c, fresh=True)
        keys = C.jwks(doc["jwks_uri"], C.options(ctx.config))["keys"]
    except OidcError as exc:
        return {"ok": False, "message": str(exc)}
    if core.usable(ctx.repo, ctx.config) is None:
        return {"ok": False, "message": _("Der Anmeldedienst antwortet, aber das Client-Secret fehlt oder lässt sich nicht mehr lesen.")}
    return {"ok": True, "message": _("Der Anmeldedienst antwortet (%(n)s Schlüssel).", n=len(keys))}
