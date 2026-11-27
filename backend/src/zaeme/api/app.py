"""FastAPI application: a JSON API under /api, a login with a cookie session, nothing rendered.

The single-page frontend (``frontend/``) is served by its own container on the same origin and
proxies ``/api`` here, so the session cookie is ``SameSite=Strict`` and no CORS is needed.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from .. import __version__
from ..config import Config, load_config
from ..core import i18n, modules
from ..core.auth import RateLimiter
from ..core.errors import UserError
from ..core.i18n import _
from ..core.repo import migrate_at_start, settings_scope
from .deps import get_services, secret_key
from .module_routes import include_modules
from .routes import admin, auth, finance, instance, me, members, projects
from .routes.finance import MAX_UPLOAD


def _status_text(code: int) -> str:
    # literal _() calls so the catalog check finds every message
    texts = {400: _("Ungültige Anfrage."), 401: _("Bitte anmelden."), 403: _("Dafür fehlt dir die Berechtigung."),
             404: _("Nicht gefunden."), 405: _("Diese Aktion ist hier nicht möglich."),
             409: _("Konflikt mit dem aktuellen Stand."), 413: _("Datei zu gross (max. 15 MB)"),
             422: _("Die Eingaben sind unvollständig oder ungültig."),
             429: _("Zu viele Anfragen. Bitte später erneut versuchen."),
             503: _("Der Dienst ist im Moment nicht verfügbar.")}
    return texts.get(code, "")


def create_app(config: Config | None = None, *, external: bool = True, entry_points=None, **overrides) -> FastAPI:
    """The app. ``external=False``: the built-in modules only (the OpenAPI schema of core, which
    must not depend on what is installed); ``entry_points`` replaces the discovered ones (tests)."""
    config = config or load_config(**overrides)
    modules.activate(config if external else None, entry_points if external else ())
    # the Swagger UI loads its scripts from a CDN, which neither the CSP nor the no-CDN rule allow:
    # only for development
    app = FastAPI(title="Zäme API", version=__version__, redoc_url=None,
                  docs_url="/api/docs" if config.api_docs else None,
                  openapi_url="/api/openapi.json" if config.api_docs else None)
    app.state.config = config
    app.state.services = None
    app.state.limiter = RateLimiter()
    app.state.reset_limiter = RateLimiter(limit=5, window=3600)   # "forgot password" requests
    from ..modules.applications.api import PER_IP as APPLY_PER_IP
    from ..modules.events.api import PER_IP as EVENT_PER_IP

    app.state.apply_limiter = RateLimiter(limit=APPLY_PER_IP, window=3600)          # stored applications
    app.state.apply_error_limiter = RateLimiter(limit=APPLY_PER_IP * 6, window=3600)  # rejected ones
    app.state.event_limiter = RateLimiter(limit=EVENT_PER_IP, window=3600)        # public event sign-ups
    app.state.event_error_limiter = RateLimiter(limit=EVENT_PER_IP * 3, window=3600)  # refused ones, bad links
    services = get_services(app)
    if services is not None:   # at start, never in a request: JSON records of an older version → YAML
        migrate_at_start(services.repo, logging.getLogger("zaeme"))

    def default_language():
        services = app.state.services
        try:
            return services.repo.settings.get("language") if services else i18n.DEFAULT
        except UserError:   # settings.yaml broken by a hand edit: the route then says which line (422)
            return i18n.DEFAULT

    # order matters: the innermost middleware is added first. BodyLimit runs inside the language
    # middleware, so its messages are translated.
    app.add_middleware(BodyLimit, limit=MAX_UPLOAD + 64 * 1024)
    app.add_middleware(i18n.LanguageMiddleware, default=default_language)
    app.add_middleware(SessionMiddleware, secret_key=secret_key(config), session_cookie="zaeme",
                       max_age=config.session_max_age, same_site="strict", https_only=config.secure_cookies)
    app.add_middleware(SettingsScope)  # outside the language middleware, which reads the default language

    @app.middleware("http")
    async def guard(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; frame-ancestors 'self'")
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        detail = exc.detail if isinstance(exc.detail, str) and exc.detail and exc.detail != _http_phrase(exc.status_code) \
            else _status_text(exc.status_code)
        return JSONResponse({"message": detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        fields = [".".join(str(p) for p in e.get("loc", ())[1:]) for e in exc.errors()]
        return JSONResponse({"message": _status_text(422), "fields": [f for f in fields if f]}, status_code=422)

    # only errors meant for the user; anything else (a bug, git failing …) is a 500 and gets logged
    app.add_exception_handler(UserError, _user_error)

    # core first, so no module can shadow a core path; then every module's routers (registry order)
    for module in (instance, auth, me, members, finance, projects, admin):
        app.include_router(module.router)
    include_modules(app)

    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"], include_in_schema=False)
    def not_found(path: str):
        raise StarletteHTTPException(404)

    return app


class SettingsScope:
    """``settings.yaml`` is read once per request, not once per module check and helper."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":  # not the lifespan: a copy kept for the app's whole life would go stale
            return await self.app(scope, receive, send)
        with settings_scope():
            await self.app(scope, receive, send)


class BodyTooLarge(HTTPException):
    def __init__(self):
        super().__init__(413)


class BodyLimit:
    """Caps the request body at ``limit`` bytes: by Content-Length up front, and by counting the
    bytes as they arrive, which also covers bodies without a length (chunked, HTTP/2 via a proxy)."""

    def __init__(self, app, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        length = dict(scope["headers"]).get(b"content-length")
        if length is not None and not length.strip().isdigit():
            return await _reply(scope, receive, send, 400)
        if length is not None and int(length) > self.limit:
            return await _reply(scope, receive, send, 413)
        received = 0

        async def counted():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.limit:
                    raise BodyTooLarge()   # becomes a 413 answer like any HTTPException
            return message

        await self.app(scope, counted, send)


async def _reply(scope, receive, send, code: int):
    await JSONResponse({"message": _status_text(code)}, status_code=code)(scope, receive, send)


async def _user_error(request: Request, exc: Exception):
    """Errors a user can fix (wrong input, closed period …): 422 with the translated message."""
    return JSONResponse({"message": str(exc)}, status_code=422)


def _http_phrase(code: int) -> str:
    from http import HTTPStatus

    try:
        return HTTPStatus(code).phrase
    except ValueError:
        return ""
