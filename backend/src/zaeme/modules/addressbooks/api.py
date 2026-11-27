"""Address books: the member's visibility choice, vCard downloads per group, the provider's status.

* ``GET /api/address-books``: the own choice, the address books this login may download, and for
  ``settings.manage`` the provider's status.
* ``PUT /api/address-books/me``: a member changes their own visibility (only they can).
* ``GET /api/address-books/groups/{key}.vcf``: a group's address book, for those who see the group
  (its members, ``groups.manage``); full for ``members.read``, else only who shares with the group.
* ``GET /api/address-books/all.vcf``: every current member, ``members.read``.
* ``POST /api/address-books/sync``: ask the worker for a full provider sync now (``settings.manage``).

The connection to a CalDAV/CardDAV server is in ``dav_api.py``.
"""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from ...api.deps import Ctx, module, require, user_dep
from ...api.schemas import KeyLabel, MessageOut, Out, file
from ...core import provider
from ...core.i18n import _
from ..groups import core as G
from . import core as A

router = APIRouter(prefix="/api/address-books", tags=["addressbooks"],
                   dependencies=[Depends(module("addressbooks"))])
VCF = f"{A.MEDIA_TYPE}; charset=utf-8"


class SettingIn(BaseModel):
    visibility: str
    fields: list[str] = []


class AddressBookSetting(Out):
    visibility: str          # board, groups or members
    fields: list[str]        # email, phone, address


class BookRow(Out):
    key: str
    name: str
    auto: bool
    count: int               # cards in the file this login gets
    full: bool               # with everyone and all fields (members.read)
    url: str                 # the .vcf download


class ProviderStatus(Out):
    kind: str                # none, files (instance configuration) or dav (a connected CalDAV/CardDAV server)
    where: str               # the folder (files) or the server's URL (dav)
    at: str | None           # last successful sync (local time, ISO)
    checked: str | None      # last run, also when nothing had changed
    result: str
    error: str
    pending: bool            # a sync is waiting for the worker


class AddressBooks(Out):
    setting: AddressBookSetting | None     # None for a login without member record
    visibilities: list[KeyLabel]
    fields: list[KeyLabel]
    books: list[BookRow]
    provider: ProviderStatus | None        # settings.manage only


class SettingSaved(Out):
    setting: AddressBookSetting
    message: str


def _groups(ctx: Ctx) -> G.Groups:
    return G.Groups(ctx.repo, ctx.members, ctx.users)


def _vcf(text: str, name: str) -> Response:
    # an ASCII file name: category keys (auto-cat-…) may hold any letter, HTTP headers only Latin-1
    filename = re.sub(r"[^A-Za-z0-9_-]", "_", name).strip("_") or "adressbuch"
    return Response(text.encode("utf-8"), media_type=VCF,
                    headers={"Content-Disposition": f"attachment; filename={filename}.vcf", "Cache-Control": "no-store"})


def provider_status(ctx: Ctx) -> dict:
    p, rec = provider.get(ctx.config, ctx.repo), provider.last(ctx.repo)
    st = p.status()
    return {"kind": p.kind, "where": st.get("path") or st.get("url") or "", "at": rec.get("at"),
            "checked": rec.get("checked"), "result": rec.get("result", ""), "error": rec.get("error", ""),
            "pending": any(j.kind == provider.JOB for j in ctx.repo.jobs.pending())}


@router.get("", response_model=AddressBooks)
def overview(ctx: Ctx = Depends(user_dep)):
    gs = _groups(ctx)
    books = A.Books(ctx.repo, gs)
    full, me, manage = ctx.can(A.READ_ALL), (ctx.member or {}).get("id"), ctx.can("groups.manage")
    rows = []
    if full:
        rows.append({"key": A.DIRECTORY, "name": _(A.DIRECTORY_NAME), "auto": True, "count": len(gs.current),
                     "full": True, "url": "/api/address-books/all.vcf"})
    for g in gs.all():
        if not manage and not (me and me in gs.member_ids(g)):
            continue
        rows.append({"key": g.key, "name": g.label, "auto": g.auto, "count": len(books.entries(g, full)),
                     "full": full, "url": f"/api/address-books/groups/{g.key}.vcf"})
    return {"setting": A.setting(ctx.member) if ctx.member else None,
            "visibilities": [{"key": k, "label": _(v)} for k, v in A.VISIBILITY.items()],
            "fields": [{"key": k, "label": _(v)} for k, v in A.FIELDS.items()],
            "books": rows, "provider": provider_status(ctx) if ctx.can("settings.manage") else None}


@router.put("/me", response_model=SettingSaved)
def save_setting(body: SettingIn, ctx: Ctx = Depends(user_dep)):
    if not ctx.member:
        raise A.AddressBookError(_("Nur Logins mit Mitgliederdatensatz haben eine Sichtbarkeit im Adressbuch."))
    mid = ctx.member["id"]
    with ctx.write(f"Sichtbarkeit im Adressbuch geändert ({mid})"):
        m, changed = A.save(ctx.members, mid, body.visibility, body.fields)
    s = A.setting(m)
    message = {"board": _("Gespeichert: deine Kontaktdaten sieht nur der Vorstand."),
               "groups": _("Gespeichert: die Mitglieder deiner Gruppen sehen die gewählten Kontaktdaten."),
               "members": _("Gespeichert: alle Mitglieder sehen die gewählten Kontaktdaten.")}[s["visibility"]]
    return {"setting": s, "message": message if changed else _("Keine Änderung.")}


@router.get("/all.vcf", **file(A.MEDIA_TYPE))
def directory_vcf(ctx: Ctx = Depends(require(A.READ_ALL))):
    return _vcf(A.Books(ctx.repo, _groups(ctx)).directory_vcf(), "mitglieder")


@router.get("/groups/{key}.vcf", **file(A.MEDIA_TYPE))
def group_vcf(key: str, ctx: Ctx = Depends(user_dep)):
    gs = _groups(ctx)
    group = gs.get(key)
    if not group:
        raise HTTPException(404)
    view, __ = gs.access(group, (ctx.member or {}).get("id"), ctx.can("groups.manage"))
    if not view:
        raise HTTPException(403)
    return _vcf(A.Books(ctx.repo, gs).group_vcf(group, ctx.can(A.READ_ALL)), group.key)


@router.post("/sync", response_model=MessageOut)
def sync_now(ctx: Ctx = Depends(require("settings.manage"))):
    if not provider.configured(ctx.config, ctx.repo):
        raise A.AddressBookError(_("Es ist kein Kalender- und Adressbuch-Server verbunden."))
    provider.forget(ctx.repo)            # the next run hands everything over, changed or not
    ctx.repo.jobs.enqueue(provider.JOB, unique=True)
    return {"message": _("Der Abgleich läuft in den nächsten Minuten.")}

