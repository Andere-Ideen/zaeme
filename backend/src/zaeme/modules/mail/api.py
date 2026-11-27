"""Circulars: e-mail to a filtered member list (``mail.send``: board and admin).

``GET /api/mail/recipients`` shows who a filter reaches before anything is sent (no writes);
``POST /api/mail/circulars`` logs the circular in one commit and queues one ``mail`` job per
recipient. Without the mail module the routes don't exist (404).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ...api.deps import Ctx, module, require
from ...api.schemas import KeyLabel, Out, Person
from ...core.i18n import _
from ...core.members import STATUSES
from ..groups import core as G
from . import circulars as C

router = APIRouter(prefix="/api/mail", tags=["mail"], dependencies=[Depends(module("mail"))])


class CircularIn(BaseModel):
    subject: str = ""
    body: str = ""
    statuses: list[str] = []
    categories: list[str] = []
    group: str = ""


class GroupChoice(Out):
    key: str
    name: str


class CircularFilter(Out):
    statuses: list[str]
    categories: list[str]
    group: str


class CircularRow(Out):
    id: str
    date: str
    user: str
    subject: str
    filter: CircularFilter
    recipients: int
    delivered: int
    without_email: int
    opted_out: int


class Circulars(Out):
    circulars: list[CircularRow]
    statuses: list[KeyLabel]
    default_statuses: list[str]
    categories: list[KeyLabel]
    groups: list[GroupChoice]


class Recipients(Out):
    recipients: list[Person]
    without_email: list[Person]
    opted_out: list[Person]


class CircularSent(Out):
    id: str
    message: str
    mailed: int
    without_email: int
    opted_out: int


def _group_ids(ctx: Ctx):
    """Member IDs of a group by key (None: no such group); None as a whole when groups are off."""
    if not ctx.has("groups"):
        return None
    gs = G.Groups(ctx.repo, ctx.members, ctx.users)

    def ids(key: str):
        group = gs.get(key)
        return gs.member_ids(group) if group else None
    return ids


def _split(value: str) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def _filter(ctx: Ctx, statuses, categories, group) -> tuple[C.Filter, object]:
    ids = _group_ids(ctx)
    return C.make_filter(statuses, categories, group, ctx.settings, ids), ids


@router.get("/circulars", response_model=Circulars)
def circulars(ctx: Ctx = Depends(require("mail.send"))):
    groups = []
    if ctx.has("groups"):
        groups = [{"key": g.key, "name": g.label} for g in G.Groups(ctx.repo, ctx.members, ctx.users).all()]
    return {"circulars": C.history(ctx.repo),
            "statuses": [{"key": k, "label": _(STATUSES[k])} for k in C.STATUS_CHOICES],
            "default_statuses": list(C.DEFAULT_STATUSES),
            "categories": [{"key": k, "label": _(c.get("label", k))}
                           for k, c in (ctx.settings.get("categories") or {}).items()],
            "groups": groups}


@router.get("/recipients", response_model=Recipients)
def recipients(status: str = "", category: str = "", group: str = "",
               ctx: Ctx = Depends(require("mail.send"))):
    """Who a filter reaches; ``status`` and ``category`` are comma-separated keys."""
    flt, ids = _filter(ctx, _split(status), _split(category), group)
    sel = C.select(ctx.members, flt, ids)
    return {"recipients": C.people(sel.recipients), "without_email": C.people(sel.without_email),
            "opted_out": C.people(sel.opted_out)}


@router.post("/circulars", status_code=202, response_model=CircularSent)
def circular_send(body: CircularIn, ctx: Ctx = Depends(require("mail.send"))):
    flt, ids = _filter(ctx, body.statuses, body.categories, body.group)
    subject, text = C.clean_text(body.subject, body.body)
    sel = C.select(ctx.members, flt, ids)
    if not sel.recipients:
        raise C.CircularError(_("Niemand in dieser Auswahl hat eine E-Mail-Adresse und Rundschreiben abonniert."))
    link = ctx.external("/me")   # before the write: no circular recorded that cannot be sent
    with ctx.write(f"Rundschreiben an {len(sel.recipients)} Mitglieder"):
        event = C.record(ctx.repo, ctx.user["username"], subject, flt, sel)
    mailed = C.queue(ctx.repo, event["id"], subject, text, sel.recipients, link)
    return {"id": event["id"], "mailed": mailed, "without_email": len(sel.without_email),
            "opted_out": len(sel.opted_out),
            "message": _("%(n)s E-Mails werden versandt.", n=mailed)}
