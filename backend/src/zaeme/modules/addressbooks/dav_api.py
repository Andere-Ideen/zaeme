"""The connection to a CalDAV / CardDAV server (page *Kalender und Adressbücher*, administrators).

* ``GET /api/address-books/server``: the connection without its password (only whether one is set
  and since when), the last connection test, the collections it found, per group the address book
  and calendar chosen and the status of the last sync.
* ``PUT /api/address-books/server``: set or change the connection. Needs the administrator's own
  password (and second factor, if on), like switching off two-factor login: a stolen session must
  not be enough to send the members' data to another server. An empty password keeps the stored
  one, but only for the same server and user. Event ``dav-connection-set`` (the server's host, no
  secret); a connection test is queued.
* ``POST /api/address-books/server/remove``: forget the connection (same check), event
  ``dav-connection-removed``. The server keeps what Zäme wrote there.
* ``POST /api/address-books/server/check``: queue a connection test (worker job ``dav-check``).
* ``PUT /api/address-books/server/collections``: per group which address book and calendar.

A connection from the instance configuration or the hosting service is read-only here.
Every route needs ``settings.manage`` and a session (no API token); the network is the worker's.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ...api.deps import Ctx, module, user_dep
from ...api.routes.me import check_own_code, check_own_password
from ...api.schemas import MessageOut, Out
from ...core import dav, events, provider
from ...core.davclient import normal
from ...core.i18n import _
from ..groups import core as G
from . import core as A
from .api import ProviderStatus, provider_status

router = APIRouter(prefix="/api/address-books/server", tags=["addressbooks"],
                   dependencies=[Depends(module("addressbooks"))])
PERM = "settings.manage"


def admin_dep(ctx: Ctx = Depends(user_dep)) -> Ctx:
    ctx.require(PERM)
    return ctx


class Reauth(BaseModel):
    current_password: str = ""
    code: str = ""                 # the second factor, when the administrator has it on


class DavIn(Reauth):
    url: str
    carddav_url: str = ""
    username: str
    password: str = ""             # empty: keep the stored one (same server and user only)
    enabled: bool = True
    auto_create: bool = False


class MappingIn(BaseModel):
    addressbook: dict[str, str] = {}
    calendar: dict[str, str] = {}


class DavConnection(Out):
    url: str
    carddav_url: str
    username: str
    enabled: bool
    auto_create: bool
    managed: str                   # "": set here; "env": instance configuration; "hosting": hosting service
    password_set: bool             # never the password itself
    password_set_at: str | None
    password_problem: str          # "", "missing" or "key" (enter it again)


class DavCheck(Out):
    at: str | None
    ok: bool
    errors: list[str]
    caldav: bool                   # a calendar home was found
    carddav: bool                  # an address book home was found
    current: bool                  # made with the connection as it is now


class DavCollection(Out):
    kind: str                      # addressbook or calendar
    href: str
    name: str


class DavStatus(Out):
    href: str
    at: str | None
    ok: bool
    count: int
    conflicts: int
    error: str


class DavGroup(Out):
    key: str
    name: str
    auto: bool
    calendar_possible: bool        # the board's book of all members has no calendar
    addressbook: str               # "", "new" or a collection URL
    calendar: str
    addressbook_status: DavStatus | None
    calendar_status: DavStatus | None


class DavServer(Out):
    connection: DavConnection | None
    files_instead: bool            # the operator chose provider.kind files: nothing goes to a server
    allow_private: bool
    allow_http: bool
    needs_code: bool               # changing the connection asks for the second factor
    check: DavCheck | None
    check_pending: bool
    collections: list[DavCollection]
    groups: list[DavGroup]
    sync: ProviderStatus


def _connection(conn: dav.Connection | None) -> dict | None:
    if conn is None:
        return None
    return {"url": conn.url, "carddav_url": conn.carddav_url, "username": conn.username, "enabled": conn.enabled,
            "auto_create": conn.auto_create, "managed": conn.managed, "password_set": conn.problem != "missing",
            "password_set_at": conn.password_set_at or None, "password_problem": conn.problem}


def _status(entry: tuple[str, dict] | None) -> dict | None:
    if not entry:
        return None
    href, col = entry
    st = col.get("status") or {}
    return {"href": href, "at": st.get("at"), "ok": bool(st.get("ok")), "count": int(st.get("count") or 0),
            "conflicts": int(st.get("conflicts") or 0), "error": st.get("error", "")}


@router.get("", response_model=DavServer)
def server(ctx: Ctx = Depends(admin_dep)):
    conn = dav.load(ctx.repo, ctx.config)
    check = dav.last_check(ctx.repo)
    cols = (dav.tracked(ctx.repo).get("collections") or {}).items()
    gs = G.Groups(ctx.repo, ctx.members, ctx.users)
    rows = [(A.DIRECTORY, _(A.DIRECTORY_NAME), True, False)] + [(g.key, g.label, g.auto, True) for g in gs.all()]
    groups = []
    for key, name, auto, has_calendar in rows:
        where = {k: dav.target(ctx.repo, conn, k, key) if conn else "" for k in dav.KINDS}
        status = {k: next(((h, c) for h, c in cols if c.get("kind") == k and c.get("key") == key
                           and (where[k] in ("", dav.NEW) or normal(h) == normal(where[k]))), None) for k in dav.KINDS}
        groups.append({"key": key, "name": name, "auto": auto, "calendar_possible": has_calendar,
                       "addressbook": where["addressbook"], "calendar": where["calendar"] if has_calendar else "",
                       "addressbook_status": _status(status["addressbook"]),
                       "calendar_status": _status(status["calendar"]) if has_calendar else None})
    pending = ctx.repo.jobs.pending()
    return {
        "connection": _connection(conn),
        "files_instead": provider.kind(ctx.config, ctx.repo) == "files",
        "allow_private": ctx.config.dav.allow_private, "allow_http": ctx.config.dav.allow_http,
        "needs_code": ctx.totp.enabled(ctx.user["username"]),
        "check": {"at": check.get("at"), "ok": bool(check.get("ok")), "errors": check.get("errors") or [],
                  "caldav": bool(check.get("caldav")), "carddav": bool(check.get("carddav")),
                  "current": bool(conn) and check.get("fingerprint") == conn.fingerprint()} if check else None,
        "check_pending": any(j.kind == dav.CHECK_JOB for j in pending),
        "collections": [{"kind": c["kind"], "href": c["href"], "name": c.get("name", "")}
                        for c in check.get("collections") or []],
        "groups": groups,
        "sync": provider_status(ctx),
    }


def _reauth(ctx: Ctx, body: Reauth) -> None:
    check_own_password(ctx, body.current_password, _("Dein Passwort stimmt nicht."))
    check_own_code(ctx, body.code)


def _not_managed(ctx: Ctx) -> None:
    conn = dav.load(ctx.repo, ctx.config, decrypt=False)
    if conn and conn.managed:
        raise dav.DavSettingsError(_("Diese Verbindung richtet der Hosting-Dienst ein; sie lässt sich hier nicht ändern."))


def _after_change(ctx: Ctx) -> None:
    provider.forget(ctx.repo)
    ctx.repo.jobs.enqueue(dav.CHECK_JOB, unique=True)
    provider.request(ctx.repo, ctx.config)


@router.put("", response_model=MessageOut)
def save(body: DavIn, ctx: Ctx = Depends(admin_dep)):
    _not_managed(ctx)
    url, __, __ = dav.validate(ctx.config, body.url, body.carddav_url, body.username, body.password or None)
    _reauth(ctx, body)
    host = dav.load(ctx.repo, ctx.config, decrypt=False)
    with ctx.write("Kalender- und Adressbuch-Server eingerichtet"):
        _not_managed(ctx)   # again under the lock: the hosting service may have connected it meanwhile
        events.append(ctx.repo, "dav-connection-set", ctx.user["username"],
                      server=urlsplit(url).hostname or "",
                      password_changed=bool(body.password), enabled=body.enabled)
        changed = dav.save(ctx.repo, ctx.config, body.url, body.carddav_url, body.username, body.password or None,
                           enabled=body.enabled, auto_create=body.auto_create)
    _after_change(ctx)
    if host is None:
        return {"message": _("Gespeichert. Die Verbindung wird jetzt getestet.")}
    if changed:
        return {"message": _("Gespeichert. Anderer Server: bitte nach dem Test die Sammlungen neu wählen.")}
    return {"message": _("Gespeichert.")}


@router.post("/remove", response_model=MessageOut)
def remove(body: Reauth, ctx: Ctx = Depends(admin_dep)):
    _not_managed(ctx)
    if dav.load(ctx.repo, ctx.config, decrypt=False) is None:
        raise dav.DavSettingsError(_("Es ist kein Server eingerichtet."))
    _reauth(ctx, body)
    with ctx.write("Kalender- und Adressbuch-Server entfernt"):
        _not_managed(ctx)   # again under the lock: the hosting service may have connected it meanwhile
        events.append(ctx.repo, "dav-connection-removed", ctx.user["username"])
        dav.remove(ctx.repo)
    provider.forget(ctx.repo)
    return {"message": _("Die Verbindung ist entfernt. Was Zäme auf den Server geschrieben hat, bleibt dort.")}


@router.post("/check", response_model=MessageOut)
def check(ctx: Ctx = Depends(admin_dep)):
    if dav.load(ctx.repo, ctx.config, decrypt=False) is None:
        raise dav.DavSettingsError(_("Es ist kein Server eingerichtet."))
    ctx.repo.jobs.enqueue(dav.CHECK_JOB, unique=True)
    return {"message": _("Der Test läuft im Hintergrund; das Ergebnis erscheint gleich hier.")}


@router.put("/collections", response_model=MessageOut)
def collections(body: MappingIn, ctx: Ctx = Depends(admin_dep)):
    if dav.load(ctx.repo, ctx.config, decrypt=False) is None:
        raise dav.DavSettingsError(_("Zuerst einen Server einrichten."))
    gs = G.Groups(ctx.repo, ctx.members, ctx.users)
    keys = {A.DIRECTORY} | {g.key for g in gs.all()}
    if set(body.addressbook) - keys or set(body.calendar) - (keys - {A.DIRECTORY}):
        raise dav.DavSettingsError(_("Unbekannte Gruppe."))
    dav.set_mapping(ctx.repo, ctx.config, {"addressbook": body.addressbook, "calendar": body.calendar})
    provider.forget(ctx.repo)
    provider.request(ctx.repo, ctx.config, delay=0)
    return {"message": _("Gespeichert. Der Abgleich läuft in den nächsten Minuten.")}
