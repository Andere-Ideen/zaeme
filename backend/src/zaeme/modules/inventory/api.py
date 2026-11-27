"""Inventory: list, enter, change and retire items; lend them to members and take them back.

Reading needs ``members.read`` (the list says who has what), changing ``inventory.manage``
(board). A member sees their own loans through ``/api/me`` (``loans_for()``) and the export.
"""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from ...api.deps import Ctx, module, require
from ...api.schemas import Commit, Date, Money, Out, Person, file
from ...core.i18n import _
from ...core.members import full_name
from ...core.util import csv_cell
from . import core as inventory

router = APIRouter(prefix="/api/inventory", tags=["inventory"], dependencies=[Depends(module("inventory"))])


class InventoryItemIn(BaseModel):
    name: str
    category: str = ""
    serial: str = ""
    value: str = ""
    location: str = ""
    notes: str = ""


class InventoryItemChange(BaseModel):
    name: str | None = None
    category: str | None = None
    serial: str | None = None
    value: str | None = None
    location: str | None = None
    notes: str | None = None
    retired: bool | None = None   # true: retire (sold, broken, lost), false: take back into the inventory


class InventoryLendIn(BaseModel):
    member: str
    since: str = ""   # default today
    note: str = ""


class InventoryReturnIn(BaseModel):
    date: str = ""    # default today


class InventoryItem(Out):
    id: str
    name: str
    category: str
    serial: str
    value: Money | None   # null when unknown
    location: str
    notes: str
    retired: Date | None
    holder: Person | None   # the member who has it now
    since: Date | None      # since when they have it


class InventoryList(Out):
    rows: list[InventoryItem]
    categories: list[str]   # in use, for the category field
    total_value: Money      # of the items not retired
    lent: int               # items lent out now


class InventoryLoan(Out):
    member: str
    name: str               # "" when the member's data was deleted
    since: Date
    until: Date | None      # null while the member still has it
    note: str


class InventoryView(Out):
    item: InventoryItem
    loans: list[InventoryLoan]       # newest first
    history: list[Commit]


class InventorySaved(Out):
    item: InventoryItem
    message: str


class MemberLoan(Out):
    """A loan of one member: on their own page ("My data") and on the member page for the board."""
    item: str
    name: str
    category: str
    serial: str
    since: Date
    until: Date | None
    note: str


def out(item: dict, names: dict[str, str]) -> dict:
    loan = inventory.current_loan(item)
    value = inventory.value(item)
    return {"id": item["id"], "name": item.get("name", ""), "category": item.get("category", ""),
            "serial": item.get("serial", ""), "value": f"{value:.2f}" if value is not None else None,
            "location": item.get("location", ""), "notes": item.get("notes", ""), "retired": item.get("retired") or None,
            "holder": {"id": loan["member"], "name": names.get(loan["member"], "")} if loan else None,
            "since": loan["since"] if loan else None}


def names(ctx: Ctx, items: list[dict] | None = None) -> dict[str, str]:
    """Member names by ID: of everyone, or (``items``) only of those the items were lent to."""
    found = ctx.members.all() if items is None else \
        ctx.members.some(x.get("member") for i in items for x in i.get("loans") or []).values()
    return {m["id"]: full_name(m) for m in found}


class DashboardInventory(Out):
    """For the board's dashboard: what is lent out now, the longest out first."""
    lent: int
    items: int                      # in the inventory (not retired)
    rows: list[InventoryItem]       # at most five


def dashboard(ctx: Ctx) -> dict | None:
    """The inventory card (``members.read``, module ``inventory``), None without items."""
    if not (ctx.has("inventory") and ctx.can("members.read")):
        return None
    items = [i for i in inventory.records(ctx.repo) if not i.get("retired")]
    if not items:
        return None
    lent = sorted((i for i in items if inventory.current_loan(i)), key=lambda i: (inventory.current_loan(i)["since"], i["id"]))
    people = names(ctx, lent[:5]) if lent else {}
    return {"lent": len(lent), "items": len(items), "rows": [out(i, people) for i in lent[:5]]}


def loans_for(ctx: Ctx, member_id: str) -> list[dict]:
    """The member's loans (current first) for /api/me and the member page."""
    return [{**x, "until": x["until"] or None} for x in inventory.loans_of(ctx.repo, member_id)]


def item_or_404(ctx: Ctx, item_id: str) -> dict:
    item = inventory.get(ctx.repo, item_id)
    if not item:
        raise HTTPException(404)
    return item


def saved(ctx: Ctx, item: dict, message: str) -> dict:
    return {"item": out(item, names(ctx, [item])), "message": message}


@router.get("", response_model=InventoryList)
def item_list(ctx: Ctx = Depends(require("members.read"))):
    items, people = inventory.records(ctx.repo), names(ctx)
    return {"rows": [out(i, people) for i in items], "categories": inventory.categories(items),
            "total_value": f"{inventory.total_value(items):.2f}",
            "lent": sum(1 for i in items if inventory.current_loan(i))}


@router.get("/export.csv", **file("text/csv"))
def item_export(ctx: Ctx = Depends(require("members.read"))):
    """The inventory as a spreadsheet (e.g. for the insurance), retired items included."""
    people = names(ctx)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([_("Nummer"), _("Bezeichnung"), _("Kategorie"), _("Seriennummer"), _("Wert"), _("Standort"),
                _("Ausgeliehen an"), _("Seit"), _("Ausgemustert"), _("Bemerkungen")])
    for i in inventory.records(ctx.repo):
        row = out(i, people)
        holder = row["holder"]
        w.writerow([csv_cell(v) for v in (row["id"], row["name"], row["category"], row["serial"], row["value"] or "",
                                           row["location"], holder and (holder["name"] or holder["id"]) or "",
                                           row["since"] or "", row["retired"] or "", row["notes"])])
    return Response("﻿" + buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=inventar.csv"})


@router.post("", status_code=201, response_model=InventorySaved)
def item_create(body: InventoryItemIn, ctx: Ctx = Depends(require("inventory.manage"))):
    with ctx.write("Inventar erfasst"):
        item = inventory.create(ctx.repo, body.model_dump())
    return saved(ctx, item, _("%(name)s ist als %(id)s im Inventar.", name=item["name"], id=item["id"]))


@router.get("/{item_id}", response_model=InventoryView)
def item_view(item_id: str, ctx: Ctx = Depends(require("members.read"))):
    item = item_or_404(ctx, item_id)
    people = names(ctx, [item])
    loans = [{"member": x["member"], "name": people.get(x["member"], ""), "since": x["since"],
              "until": x.get("until") or None, "note": x.get("note", "")} for x in reversed(item.get("loans", []))]
    return {"item": out(item, people), "loans": loans,
            "history": ctx.repo.history(20, f"{inventory.DIR}/{item['id']}.yaml")}


@router.put("/{item_id}", response_model=InventorySaved)
def item_update(item_id: str, body: InventoryItemChange, ctx: Ctx = Depends(require("inventory.manage"))):
    item_or_404(ctx, item_id)
    data = body.model_dump(exclude={"retired"})
    with ctx.write(f"Inventar {item_id} geändert"):        # read again under the lock: no lost update
        item = inventory.update(ctx.repo, item_or_404(ctx, item_id), data, body.retired)
    if body.retired:
        return saved(ctx, item, _("%(name)s ist ausgemustert; der Eintrag und seine Geschichte bleiben.", name=item["name"]))
    return saved(ctx, item, _("Gespeichert."))


@router.post("/{item_id}/lend", response_model=InventorySaved)
def item_lend(item_id: str, body: InventoryLendIn, ctx: Ctx = Depends(require("inventory.manage"))):
    item_or_404(ctx, item_id)
    mid = body.member.strip()
    with ctx.write(f"{item_id} an {mid} ausgeliehen"):
        item = inventory.lend(ctx.repo, ctx.members, item_or_404(ctx, item_id), mid, body.since, body.note)
    return saved(ctx, item, _("%(item)s ist an %(name)s ausgeliehen.", item=item["name"],
                              name=full_name(ctx.members.get(mid))))


@router.post("/{item_id}/return", response_model=InventorySaved)
def item_return(item_id: str, body: InventoryReturnIn, ctx: Ctx = Depends(require("inventory.manage"))):
    item_or_404(ctx, item_id)
    with ctx.write(f"{item_id} zurückgegeben"):
        item = inventory.give_back(ctx.repo, item_or_404(ctx, item_id), body.date)
    return saved(ctx, item, _("%(item)s ist zurück; die Ausleihe bleibt in der Geschichte.", item=item["name"]))
