"""Request context and dependencies shared by all API routers."""

from __future__ import annotations

import contextlib
import ipaddress
import logging
import secrets
from pathlib import Path

from fastapi import Depends, HTTPException, Request

from ..config import Config
from ..core import modules
from ..core.auth import Users, has_perm
from ..core.errors import UserError
from ..core.i18n import _
from ..core.ledger import Ledger
from ..core.members import EXTERNAL, Members, full_name
from ..core.repo import DataRepo, RepoError, secret_file
from ..core.totp import Totp
from ..modules.oidc import core as oidc
from ..modules.tokens import core as tokens

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_HEADER = "x-csrf-token"


class Services:
    """The data directory and the objects working on it (one set per app)."""

    def __init__(self, repo: DataRepo):
        self.repo = repo
        self.ledger = Ledger(repo)
        self.members = Members(repo)
        self.users = Users(repo)
        self.totp = Totp(repo)
        self.tokens = tokens.Tokens(repo)


def get_services(app) -> Services | None:
    """Services for the data directory, or None while the instance is not provisioned yet."""
    st = app.state
    if st.services is None:
        cfg: Config = st.config
        if DataRepo.is_data_dir(cfg.data_dir):
            st.services = Services(DataRepo(cfg.data_dir))
    return st.services


def secret_key(cfg: Config) -> str:
    """The session signing key: from the configuration, else generated once next to the data."""
    if cfg.secret_key:
        return cfg.secret_key
    return secret_file(Path(cfg.data_dir) / ".zaeme" / "secret_key")


class Ctx:
    """Everything a request handler needs: services, the logged-in user and a few helpers."""

    def __init__(self, request: Request, services: Services):
        self.request = request
        self.config: Config = request.app.state.config
        self.repo, self.ledger = services.repo, services.ledger
        self.members, self.users = services.members, services.users
        self.totp, self.tokens = services.totp, services.tokens
        self._module_state: tuple[set[str], set[str]] | None = None   # (on, hidden permissions)
        self.session = request.session
        self.user: dict | None = None
        self.member: dict | None = None
        # an API token (module "tokens") stands for its creator's login, limited to its scope; the
        # session cookie of the same request is ignored then. It works only while the creator's
        # login is active, keeps tokens.manage and has the password and two-factor state it had
        # when the token was made (``tokens.state()``)
        self.bearer = bearer_token(request)
        self.token: dict | None = None
        if self.bearer is not None:
            entry = self.tokens.find(self.bearer) if self.has("tokens") else None
            u = self.users.get(entry["user"]) if entry else None
            if entry and tokens.state(entry, u, self.totp) == "active":
                self.user, self.token = u, entry
                self.member = self.members.get(u.get("member_id"))
            return
        name = self.session.get("user")
        if name:
            u = self.users.get(name)
            # a session from a login with OpenID Connect ends with the provider's back-channel logout
            zsid = self.session.get("oidc")
            if (u and u.get("active") and self.session.get("pwv") == Users.session_version(u)
                    and (not zsid or oidc.session_alive(self.repo, zsid, name))):
                self.user = u
                self.member = self.members.get(u.get("member_id"))
            else:
                csrf = self.session.get("csrf")
                self.session.clear()
                if csrf:
                    self.session["csrf"] = csrf

    @property
    def settings(self) -> dict:
        """``settings.yaml``, read once per request (``DataRepo.settings``); a fresh copy each time."""
        return self.repo.settings

    def _modules_now(self) -> tuple[set[str], set[str]]:
        """Worked out once per request, and again after ``write()``."""
        if self._module_state is None:
            cfg = self.settings
            self._module_state = (modules.enabled(cfg, self.config), modules.hidden_permissions(cfg, self.config))
        return self._module_state

    @property
    def modules(self) -> set[str]:
        """The modules that are on."""
        return self._modules_now()[0]

    @property
    def args(self):
        return self.request.query_params

    def can(self, perm: str) -> bool:
        if self.token is not None and perm not in tokens.granted(self.token):
            return False   # a token: its scope, and of that only what the creator's role still allows
        return bool(self.user) and perm not in self.hidden_perms and has_perm(self.user.get("roles", []), perm)

    @property
    def hidden_perms(self) -> set[str]:
        """Permissions of the modules that are off: nobody has them."""
        return self._modules_now()[1]

    @property
    def outsider(self) -> bool:
        """The login belongs to an external person (status ``external``): not a member, so nothing
        that is only for members (assemblies, the members' documents); roles still count."""
        return bool(self.member and self.member.get("status") == EXTERNAL)

    def has(self, module: str) -> bool:
        """Is the optional module switched on (and can it run on this instance)?"""
        return module in self.modules

    def require(self, perm: str) -> None:
        if not self.can(perm):
            raise HTTPException(403)

    def author(self) -> tuple[str, str]:
        m = self.member or {}
        name = full_name(m) or self.user["username"]
        return name, m.get("email") or f"{self.user['username']}@zaeme.local"

    @contextlib.contextmanager
    def write(self, message: str):
        """One change = one commit, authored by the logged-in user (see ``DataRepo.write``).

        After the commit each switched-on module's ``after_write`` hook runs (e.g. ``addressbooks``:
        the provider gets the new state soon). A failing hook is logged: the commit stands."""
        who = self.user["username"] if self.user else "system"
        try:
            with self.repo.write(f"{message} [{who}]", self.author() if self.user else None) as repo:
                yield repo
        finally:
            self._module_state = None  # the settings may have changed
        for m, fn in modules.hooks("after_write", self.modules):
            try:
                fn(self.repo, self.config)
            except Exception:  # noqa: BLE001
                if not m.external:
                    raise
                logging.getLogger("zaeme.modules").exception("Modul %s: after_write fehlgeschlagen", m.key)

    def csrf_token(self) -> str:
        if "csrf" not in self.session:
            self.session["csrf"] = secrets.token_urlsafe(24)
        return self.session["csrf"]

    def public_base(self) -> str | None:
        """The address of this instance for links that go to other people (e-mails), or None.

        ``ZAEME_BASE_URL``; without it the request's own address only on this computer (``zaeme serve``,
        the dev server). Anywhere else the Host header is the sender's choice, so a link built from it
        could point to a foreign site (say, a password-reset link with a real token).
        """
        if self.config.base_url:
            return self.config.base_url.rstrip("/")
        return str(self.request.base_url).rstrip("/") if is_local_host(self.request.url.hostname) else None

    def external(self, path: str) -> str:
        """An absolute link for an e-mail to someone else; a UserError while the instance has no public address.

        Call it (or ``public_base()``) before the write whose e-mails carry the link.
        """
        base = self.public_base()
        if base is None:
            raise UserError(no_base_url_message())
        return base + path

    def shown_link(self, path: str) -> str:
        """An absolute link shown only to the person asking (a page, a calendar file they download)."""
        return (self.config.base_url or str(self.request.base_url)).rstrip("/") + path


def no_base_url_message() -> str:
    return _("Für Links in E-Mails braucht diese Instanz ihre öffentliche Adresse (ZAEME_BASE_URL). "
             "Bitte melde das der Person, die Zäme betreibt.")


def is_local_host(host: str | None) -> bool:
    """localhost, *.localhost or a loopback address: a request that comes from this computer."""
    host = (host or "").lower().strip("[]")
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def services_dep(request: Request) -> Services:
    services = get_services(request.app)
    if services is None:
        raise HTTPException(503, _("Diese Instanz ist noch nicht eingerichtet."))
    return services


def check_csrf(request: Request) -> None:
    """Every state-changing request must echo the session's CSRF token in a header.

    The header can't be set cross-origin without CORS (which the API never allows), and the token
    also has to match the session, so a foreign page can't post on behalf of a logged-in user.
    """
    if request.method in SAFE_METHODS:
        return
    token = request.headers.get(CSRF_HEADER, "")
    expected = request.session.get("csrf", "")
    if not token or not expected or not secrets.compare_digest(token, expected):
        raise HTTPException(403, _("Ungültiges Formular-Token. Bitte Seite neu laden."))


def bearer_token(request: Request) -> str | None:
    """The API token of ``Authorization: Bearer <token>``, or None without one."""
    scheme, __, value = request.headers.get("authorization", "").partition(" ")
    return value.strip() if scheme.lower() == "bearer" else None


def refuse_token(request: Request) -> None:
    """An API token only reads (GET) what a permission of its scope allows: never a write (no
    CSRF bypass), never a route that only asks for a login (own data, public routes), unless the
    route declares the scope it reads (``reader()``)."""
    if bearer_token(request) is not None:
        raise HTTPException(403, _("Ein API-Token kann nur Daten lesen, für die es freigegeben ist."))


def ctx_dep(request: Request, services: Services = Depends(services_dep)) -> Ctx:
    refuse_token(request)
    check_csrf(request)
    return Ctx(request, services)


def login_dep(request: Request, services: Services = Depends(services_dep)) -> Ctx:
    """A logged-in user, or a valid API token on a GET request (``require()`` decides what it may
    read). Checked before the CSRF token: after the session has expired, a write must get 401
    (the app shows the login) rather than 403 for the token that went with the session."""
    if bearer_token(request) is not None and request.method != "GET":
        refuse_token(request)
    ctx = Ctx(request, services)
    if ctx.bearer is not None:
        limiter = request.app.state.limiter
        key = f"api-token|{request.client.host if request.client else '-'}"
        if limiter.blocked(key):
            raise HTTPException(429)
        if not ctx.user:
            limiter.fail(key)
            raise HTTPException(401, _("Das API-Token ist ungültig, abgelaufen oder widerrufen."),
                                headers={"WWW-Authenticate": "Bearer"})
        return ctx   # GET only, so no CSRF token
    if not ctx.user:
        raise HTTPException(401, _("Bitte anmelden."))
    check_csrf(request)
    return ctx


def user_dep(ctx: Ctx = Depends(login_dep)) -> Ctx:
    """A logged-in user (a session, never an API token)."""
    if ctx.token is not None:
        refuse_token(ctx.request)
    return ctx


def module(key: str):
    """Router dependency: the routes of a module that is switched off don't exist (404)."""
    assert key in modules.MODULES, key

    def dep(request: Request, services: Services = Depends(services_dep)) -> None:
        if key not in modules.enabled(services.repo.settings, request.app.state.config):
            raise HTTPException(404, _("Dieses Modul ist ausgeschaltet."))
    return dep


def reader(*scope: str):
    """For a GET route that only needs a login and applies its own rules (own data, visibility):
    a logged-in user, or also an API token whose scope holds one of ``scope``.

    With a token the route's rules stay the same as for the creator's session, but ``ctx.can()``
    knows only the token's permissions (``tokens.SCOPES``, limited by the creator's current role),
    never a managing one: a token reads what its creator would see without the board's rights."""
    assert scope and set(scope) <= set(tokens.SCOPES), scope

    def dep(ctx: Ctx = Depends(login_dep)) -> Ctx:
        if ctx.token is not None:
            if not any(ctx.can(p) for p in scope):
                raise HTTPException(403, _("Ein API-Token kann nur Daten lesen, für die es freigegeben ist."))
            ctx.tokens.touch(ctx.token["id"])
        return ctx
    return dep


def require(perm: str):
    """A login with the permission; also an API token whose scope has it (GET only, see ``login_dep``)."""
    def dep(ctx: Ctx = Depends(login_dep)) -> Ctx:
        ctx.require(perm)
        if ctx.token is not None:
            ctx.tokens.touch(ctx.token["id"])
        return ctx
    return dep


__all__ = ["Ctx", "Services", "RepoError", "ctx_dep", "login_dep", "user_dep", "reader", "require", "module", "get_services", "secret_key"]
