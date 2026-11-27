"""The routers of the modules, from the registry (``core/modules.py``), included after core's.

An external module's router is checked before it is included; any of these makes the module
*broken* (shown on the *Module* page, off) instead of failing the app: it doesn't import, a route
lies outside ``/api/<key>``, a write doesn't reach the CSRF check, a route without a login is not
listed in ``public``, or a JSON route has no ``response_model``. These are safety nets for honest
mistakes, not a security boundary: a module is trusted code (docs/MODULES-AUTHORS.md).
Core adds the module gate itself (404 while it is off), so an external module can't forget it.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, FastAPI
from fastapi.datastructures import DefaultPlaceholder
from fastapi.routing import APIRoute
from starlette.responses import JSONResponse

from ..core import modules
from ..core.i18n import N_
from . import deps

log = logging.getLogger("zaeme.modules")

SAFE = {"GET", "HEAD", "OPTIONS"}


def _calls(dependant) -> set:
    out, todo = set(), [dependant]
    while todo:
        d = todo.pop()
        for sub in d.dependencies:
            out.add(getattr(sub.call, "__wrapped__", sub.call))
            todo.append(sub)
    return out


def check_router(m: modules.Module, router: APIRouter) -> str | None:
    """What is wrong with an external module's router, or None."""
    if not isinstance(router, APIRouter):
        return f"{router!r} ist kein APIRouter"
    for route in router.routes:
        if not isinstance(route, APIRoute):
            return f"{getattr(route, 'path', route)!r}: nur API-Routen erlaubt"
        path = route.path
        if not modules._under(path, m.key):
            return f"{path}: ausserhalb von /api/{m.key}"
        calls = _calls(route.dependant)
        writes = set(route.methods or ()) - SAFE
        if writes and not calls & {deps.ctx_dep, deps.login_dep}:
            return f"{path}: {'/'.join(sorted(writes))} ohne CSRF-Prüfung (ctx_dep, login, require)"
        if deps.login_dep not in calls and not any(path == p or path.startswith(p.rstrip("/") + "/") for p in m.public):
            return f"{path}: ohne Anmeldung, aber nicht in public"
        rc = route.response_class
        rc = rc.value if isinstance(rc, DefaultPlaceholder) else rc
        if route.response_model is None and issubclass(rc, JSONResponse):   # file routes: schemas.file()
            return f"{path}: ohne response_model"
    return None


def include_modules(app: FastAPI) -> None:
    for m in list(modules.MODULES.values()):
        if m.broken:
            continue
        routers = []
        try:
            routers = [modules.resolve(spec) for spec in m.routers]
        except Exception as exc:  # noqa: BLE001 - a broken module must not stop the app
            if not m.external:
                raise
            log.exception("Modul %s: Router nicht ladbar", m.key)
            modules.mark_broken(m.key, N_("Das Modul lässt sich nicht laden."), f"{type(exc).__name__}: {exc}")
            continue
        if m.external:
            problem = next((p for r in routers if (p := check_router(m, r))), None)
            if problem:
                modules.mark_broken(m.key, N_("Das Modul hält sich nicht an die Regeln für Module."), problem)
                continue
        for router in routers:
            # the gate on every route of an external module (built-in routers carry their own)
            app.include_router(router, dependencies=[Depends(deps.module(m.key))] if m.external else None)
