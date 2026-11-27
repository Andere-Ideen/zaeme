"""Households: list, create, rename, contact, link and unlink members (board).

The fee run (``modules/invoices/api.py``) asks ``ctx.has("households")`` and then invoices per
household; the member page shows the household through ``brief()``.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ...api import serialize as S
from ...api.deps import Ctx, module, require
from ...api.schemas import Commit, Date, Invoice, Out, Person
from ...core.i18n import _
from ...core.members import STATUSES, full_name
from . import core as households

router = APIRouter(prefix="/api/households", tags=["households"], dependencies=[Depends(module("households"))])


class HouseholdIn(BaseModel):
    name: str
    members: list[str] = []
    contact: str = ""


class HouseholdChange(BaseModel):
    name: str | None = None
    contact: str | None = None


class LinkIn(BaseModel):
    member: str


class HouseholdLink(Out):
    id: str
    name: str            # "" when the member's data was deleted
    category_label: str
    status_label: str
    since: Date
    until: Date | None   # set once the member was taken out of the household


class Household(Out):
    id: str
    name: str
    contact: str
    contact_name: str
    members: list[HouseholdLink]   # current members, in the order they were linked
    former: list[HouseholdLink]


class HouseholdList(Out):
    rows: list[Household]


class HouseholdView(Out):
    household: Household
    invoices: list[Invoice]   # fee invoices to this household (finance.read only)
    history: list[Commit]


class HouseholdSaved(Out):
    household: Household
    message: str


class HouseholdBrief(Out):
    """The household a member belongs to, for the member page."""
    id: str
    name: str
    contact: str
    contact_name: str
    members: list[Person]


def out(ctx: Ctx, h: dict, people: dict | None = None) -> dict:
    if people is None:   # one household: only its people's files
        people = ctx.members.some([x["id"] for x in h.get("members", [])] + [h.get("contact", "")])
    cats = ctx.settings.get("categories") or {}

    def link(x: dict) -> dict:
        m = people.get(x["id"]) or {}
        cat = m.get("category", "")
        return {"id": x["id"], "name": full_name(m), "since": x.get("since") or None, "until": x.get("until") or None,
                "category_label": _(cats.get(cat, {}).get("label", cat)) if cat else "",
                "status_label": _(STATUSES[m["status"]]) if m.get("status") in STATUSES else ""}

    links = h.get("members", [])
    return {"id": h["id"], "name": h.get("name", ""), "contact": h.get("contact", ""),
            "contact_name": full_name(people.get(h.get("contact", ""))),
            "members": [link(x) for x in links if not x.get("until")],
            "former": [link(x) for x in links if x.get("until")]}


def brief(ctx: Ctx, member_id: str) -> dict | None:
    h = households.of_member(ctx.repo, member_id)
    if not h:
        return None
    return {"id": h["id"], "name": h.get("name", ""), "contact": h.get("contact", ""),
            "contact_name": full_name(ctx.members.get(h.get("contact", ""))),
            "members": [{"id": mid, "name": full_name(ctx.members.get(mid))} for mid in households.current(h)]}


def covering_invoices(ctx: Ctx, member_id: str = "", household_id: str = "") -> list:
    """Household invoices that cover the member (not addressed to them) or that went to the household."""
    numbers = [t.meta.get("invoice") for t in ctx.ledger.transactions(kind="invoice")
               if t.meta.get("household") and not t.reversed_by
               and (member_id and member_id in str(t.meta.get("covers") or "").split() and t.meta.get("member") != member_id
                    or household_id and t.meta.get("household") == household_id)]
    return [i for n in numbers if (i := ctx.ledger.invoice(n))]


def household_or_404(ctx: Ctx, household_id: str) -> dict:
    h = households.get(ctx.repo, household_id)
    if not h:
        raise HTTPException(404)
    return h


@router.get("", response_model=HouseholdList)
def household_list(ctx: Ctx = Depends(require("members.read"))):
    people = {m["id"]: m for m in ctx.members.all()}
    return {"rows": [out(ctx, h, people) for h in households.records(ctx.repo)]}


@router.post("", status_code=201, response_model=HouseholdSaved)
def household_create(body: HouseholdIn, ctx: Ctx = Depends(require("members.write"))):
    with ctx.write("Haushalt erfasst"):
        h = households.create(ctx.repo, ctx.members, body.name, body.members, body.contact.strip())
    return {"household": out(ctx, h), "message": _("Haushalt %(name)s erfasst.", name=h["name"])}


@router.get("/{household_id}", response_model=HouseholdView)
def household_view(household_id: str, ctx: Ctx = Depends(require("members.read"))):
    h = household_or_404(ctx, household_id)
    invoices = covering_invoices(ctx, household_id=h["id"]) if ctx.can("finance.read") else []
    names = {k: full_name(m) for k, m in ctx.members.some(i.member_id for i in invoices).items()}
    return {"household": out(ctx, h),
            "invoices": [S.invoice(i, names) for i in invoices],
            "history": ctx.repo.history(20, f"{households.DIR}/{h['id']}.yaml")}


@router.put("/{household_id}", response_model=HouseholdSaved)
def household_update(household_id: str, body: HouseholdChange, ctx: Ctx = Depends(require("members.write"))):
    household_or_404(ctx, household_id)
    with ctx.write(f"Haushalt {household_id} geändert"):              # read again under the lock: no lost update
        h = households.update(ctx.repo, household_or_404(ctx, household_id), body.name, body.contact)
    return {"household": out(ctx, h), "message": _("Gespeichert.")}


@router.post("/{household_id}/members", response_model=HouseholdSaved)
def household_link(household_id: str, body: LinkIn, ctx: Ctx = Depends(require("members.write"))):
    household_or_404(ctx, household_id)
    mid = body.member.strip()
    with ctx.write(f"{mid} zum Haushalt {household_id} hinzugefügt"):
        h = households.link(ctx.repo, ctx.members, household_or_404(ctx, household_id), mid)
    return {"household": out(ctx, h),
            "message": _("%(name)s gehört jetzt zum Haushalt.", name=full_name(ctx.members.get(mid)))}


@router.post("/{household_id}/members/{member_id}/unlink", response_model=HouseholdSaved)
def household_unlink(household_id: str, member_id: str, ctx: Ctx = Depends(require("members.write"))):
    household_or_404(ctx, household_id)
    with ctx.write(f"{member_id} aus dem Haushalt {household_id} gelöst"):
        h = households.unlink(ctx.repo, household_or_404(ctx, household_id), member_id)
    return {"household": out(ctx, h),
            "message": _("%(name)s gehört nicht mehr zum Haushalt; die Verbindung bleibt in der Geschichte.",
                         name=full_name(ctx.members.get(member_id)) or member_id)}
