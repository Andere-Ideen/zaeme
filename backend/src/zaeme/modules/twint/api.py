"""TWINT: the codes (list, enter, change, archive, QR code, poster) and the payouts.

Who may do what:

* ``twint.manage`` (treasurer, admin): every code, with its income account and project.
* The leaders of a group (module ``groups``) and who manages an event (module ``events``): the
  codes of their group or event, without choosing the account (``core.default_account``) or the
  project; the treasurer sets those.
* Seeing a code: whoever manages it, ``finance.read``, the members of its group, every login for
  an event's code, and everyone (``/api/public/twint``) for the code of a public, planned event.
* Payouts: listing needs ``finance.read``, booking ``finance.write``.
"""

from __future__ import annotations

import json
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ValidationError

from ...api import serialize as S
from ...api.deps import Ctx, ctx_dep, module, reader, require, user_dep
from ...api.schemas import Account, Date, IdMessage, MessageOut, Money, Out, Project, file
from ...core import projects as P
from ...core.errors import UserError
from ...core.i18n import _
from ...core.util import fmt_money, parse_date
from . import core as T

router = APIRouter(prefix="/api/twint", tags=["twint"], dependencies=[Depends(module("twint"))])
public_router = APIRouter(prefix="/api/public/twint", tags=["twint"], dependencies=[Depends(module("twint"))])

IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp", "pdf": "application/pdf"}


class TwintCode(Out):
    id: str
    name: str
    link: str
    has_image: bool
    image_type: str | None        # "png", "jpg", "webp", "pdf"
    group: str | None
    group_name: str | None
    event: str | None
    event_title: str | None
    account: str | None           # only for twint.manage / finance.read
    account_label: str | None
    project: str | None
    project_label: str | None
    note: str
    archived: Date | None
    can_edit: bool


class TwintChoice(Out):
    key: str
    label: str


class TwintList(Out):
    rows: list[TwintCode]
    can_manage: bool              # twint.manage: every code, accounts and projects
    can_add: bool                 # may add a code (manage, or leads a group / manages an event)
    groups: list[TwintChoice]          # the groups the user may add codes for
    events: list[TwintChoice]          # the events the user may add codes for
    income_accounts: list[Account]
    projects: list[Project]


class TwintSaved(Out):
    code: TwintCode
    message: str


class TwintPublicCode(Out):
    id: str
    name: str
    link: str
    has_image: bool
    image_type: str | None


class TwintPublicCodes(Out):
    codes: list[TwintPublicCode]


class TwintPayoutLine(BaseModel):
    code: str
    gross: str
    fee: str = "0"


class TwintPayoutRow(Out):
    txn_id: str
    date: Date
    code: str
    name: str
    gross: Money
    fee: Money
    net: Money
    reference: str
    project_label: str | None
    reversed_by: str | None
    document: str | None


class TwintPayouts(Out):
    rows: list[TwintPayoutRow]
    codes: list[TwintChoice]            # every code that is not archived, for the form
    clearing_account: str | None
    clearing_balance: Money        # booked from statements, not yet at the bank
    total_gross: Money
    total_fee: Money


class TwintBooked(Out):
    ids: list[str]
    message: str


# ---------------------------------------------------------------- helpers

def _mid(ctx: Ctx) -> str | None:
    return (ctx.member or {}).get("id")


def _groups(ctx: Ctx):
    if not ctx.has("groups"):
        return None
    from ..groups import core as G
    return G.Groups(ctx.repo, ctx.members, ctx.users)


def _event(ctx: Ctx, event_id: str) -> dict | None:
    if not event_id or not ctx.has("events"):
        return None
    from ..events import core as E
    return E.get(ctx.repo, event_id)


def _leads(ctx: Ctx, gs, key: str) -> bool:
    g = gs.get(key) if gs is not None and key else None
    me = _mid(ctx)
    return bool(g and not g.auto and me and me in gs.leader_ids(g))


def _manages_event(ctx: Ctx, gs, event_id: str) -> bool:
    ev = _event(ctx, event_id)
    if not ev or gs is None:
        return False
    from ..events import api as events_api
    return events_api.can_manage(ctx, gs, ev)


def can_edit(ctx: Ctx, gs, code: dict) -> bool:
    if ctx.can("twint.manage"):
        return True
    return bool(code.get("group") and _leads(ctx, gs, code["group"])
                or code.get("event") and _manages_event(ctx, gs, code["event"]))


def can_view(ctx: Ctx, gs, code: dict) -> bool:
    if ctx.can("twint.manage") or ctx.can("finance.read") or can_edit(ctx, gs, code):
        return True
    if code.get("archived"):
        return False
    me = _mid(ctx)
    # the people of its group, external people too (a handmade group holds them on purpose)
    if code.get("group") and gs is not None and me:
        g = gs.get(code["group"])
        if g and me in gs.member_ids(g):
            return True
    # an event's code for whoever sees the event (a members' event not for every external person)
    ev = _event(ctx, code.get("event") or "")
    if not ev or gs is None:
        return False
    from ..events import api as events_api
    return events_api.visible(ctx, gs, ev)


def _image_type(code: dict) -> str | None:
    return code["image"].rsplit(".", 1)[-1] if code.get("image") else None


def _out(ctx: Ctx, gs, code: dict) -> dict:
    books = ctx.can("twint.manage") or ctx.can("finance.read")
    g = gs.get(code["group"]) if gs is not None and code.get("group") else None
    ev = _event(ctx, code.get("event") or "")
    acc = code.get("account") if books else None
    return {"id": code["id"], "name": code.get("name", ""), "link": code.get("link", ""),
            "has_image": bool(code.get("image")), "image_type": _image_type(code),
            "group": code.get("group") or None, "group_name": g.label if g else None,
            "event": code.get("event") or None, "event_title": ev.get("title") if ev else None,
            "account": acc or None, "account_label": ctx.ledger.label(acc) if acc else None,
            "project": (code.get("project") or None) if books else None,
            "project_label": P.label(ctx.settings, code.get("project")) if books else None,
            "note": code.get("note", "") if books or can_edit(ctx, gs, code) else "",
            "archived": code.get("archived") or None, "can_edit": can_edit(ctx, gs, code)}


def _code_or_404(ctx: Ctx, code_id: str, gs=None, edit: bool = False) -> dict:
    code = T.get(ctx.repo, code_id)
    if not code or not (can_edit(ctx, gs, code) if edit else can_view(ctx, gs, code)):
        raise HTTPException(404)
    return code


def _choices(ctx: Ctx, gs) -> tuple[list[dict], list[dict]]:
    groups, events = [], []
    if gs is not None:
        groups = [{"key": g.key, "label": g.label} for g in gs.handmade()
                  if ctx.can("twint.manage") or _leads(ctx, gs, g.key)]
    if ctx.has("events") and gs is not None:
        from ..events import api as events_api
        from ..events import core as E
        upcoming, __ = E.split(E.records(ctx.repo))
        events = [{"key": ev["id"], "label": ev.get("title", ev["id"])} for ev in upcoming
                  if events_api.can_manage(ctx, gs, ev)]
    return groups, events


def _fields(ctx: Ctx, gs, name, link, group, event, account, project: str | None, note, current: dict | None = None) -> dict:
    """The form's fields the user may set. Without ``twint.manage`` only for a group they lead or
    an event they manage, and never the account or the project. A project not sent (``None``: the
    form did not show the field) stays as it is."""
    data = {"name": name, "link": link, "note": note}
    manage = ctx.can("twint.manage")
    group, event = (group or "").strip(), (event or "").strip()
    if group and (gs is None or not gs.get(group) or gs.get(group).auto):
        raise UserError(_("Unbekannte Gruppe: %(value)s", value=group))
    if event and not _event(ctx, event):
        raise UserError(_("Anlass %(id)s nicht gefunden", id=event[:20]))
    if not manage:
        cur = current or {}
        # each target on its own: a group they lead (or the code's own), an event they manage (or
        # the code's own); a leader never takes a code away from where it is (it would be gone for them)
        group = group or cur.get("group", "")
        event = event or cur.get("event", "")
        if group and group != cur.get("group") and not _leads(ctx, gs, group):
            raise HTTPException(403)
        if event and event != cur.get("event") and not _manages_event(ctx, gs, event):
            raise HTTPException(403)
        if not (group and _leads(ctx, gs, group) or event and _manages_event(ctx, gs, event)):
            raise HTTPException(403)
    data.update(group=group, event=event)
    if manage:
        if account:
            data["account"] = account
        if project is not None:
            data["project"] = project
    return data


async def _upload(upload: UploadFile | None) -> tuple[str, bytes]:
    if upload is None or not upload.filename:
        return "", b""
    if upload.size is not None and upload.size > T.MAX_IMAGE:
        raise UserError(_("Datei zu gross (max. 5 MB)"))
    return upload.filename, await upload.read(T.MAX_IMAGE + 1)


# ---------------------------------------------------------------- codes

def _booking_choices(ctx: Ctx) -> dict:
    """The income accounts and the active projects for the form, only for ``twint.manage``."""
    manage = ctx.can("twint.manage")
    return {"income_accounts": [S.account(a) for a in ctx.ledger.accounts(["Income"], include_children=True)] if manage else [],
            "projects": P.active(ctx.settings) if manage else []}


@router.get("", response_model=TwintList)
def codes(ctx: Ctx = Depends(reader("finance.read"))):
    gs = _groups(ctx)
    groups, events = _choices(ctx, gs)
    manage = ctx.can("twint.manage")
    return {"rows": [_out(ctx, gs, c) for c in T.records(ctx.repo) if can_view(ctx, gs, c)],
            "can_manage": manage, "can_add": bool(manage or groups or events), "groups": groups, "events": events,
            **_booking_choices(ctx)}


@router.get("/attached", response_model=TwintList)
def attached(group: str = "", event: str = "", ctx: Ctx = Depends(user_dep)):
    """The codes shown on a group's or an event's page."""
    gs = _groups(ctx)
    rows = (T.for_group(ctx.repo, group) if group else []) + (T.for_event(ctx.repo, event) if event else [])
    may_add = (group and (ctx.can("twint.manage") or _leads(ctx, gs, group))
               or event and (ctx.can("twint.manage") or _manages_event(ctx, gs, event)))
    return {"rows": [_out(ctx, gs, c) for c in rows if can_view(ctx, gs, c)], "can_manage": ctx.can("twint.manage"),
            "can_add": bool(may_add), "groups": [], "events": [], **_booking_choices(ctx)}


@router.post("", status_code=201, response_model=TwintSaved, operation_id="twint_create")
async def create(name: str = Form(""), link: str = Form(""), group: str = Form(""), event: str = Form(""),
                 account: str = Form(""), project: str = Form(""), note: str = Form(""),
                 image: UploadFile | None = File(None), ctx: Ctx = Depends(user_dep)):
    gs = _groups(ctx)
    data = _fields(ctx, gs, name, link, group, event, account, project, note)
    filename, blob = await _upload(image)
    if filename:
        T.check_image(filename, blob)
    with ctx.write(f"TWINT-Code angelegt: {' '.join(name.split())[:60]}"):
        code = T.create(ctx.repo, ctx.ledger, data, user=ctx.user["username"], filename=filename, image=blob)
    return {"code": _out(ctx, gs, code), "message": _("TWINT-Code %(name)s angelegt.", name=code["name"])}


@router.put("/{code_id}", response_model=TwintSaved, operation_id="twint_change")
async def change(code_id: str, request: Request, name: str = Form(""), link: str = Form(""), group: str = Form(""),
                 event: str = Form(""), account: str = Form(""), project: str = Form(""), note: str = Form(""),
                 archived: bool = Form(False), image: UploadFile | None = File(None), ctx: Ctx = Depends(user_dep)):
    """Change a code (all fields of the form; an image only when a new one is sent)."""
    gs = _groups(ctx)
    code = _code_or_404(ctx, code_id, gs, edit=True)
    # the project only when the field is sent: a form that does not show it keeps the code's project
    # ("" and absent look the same in the parameter; the parsed form is cached)
    sent = "project" in await request.form()
    data = _fields(ctx, gs, name, link, group, event, account, project if sent else None, note, current=code)
    data["archived"] = archived
    if code.get("archived") and archived:
        data.pop("archived")       # keeps the date it was archived
    filename, blob = await _upload(image)
    if filename:
        T.check_image(filename, blob)
    with ctx.write(f"TWINT-Code {code['id']} geändert"):
        code = T.update(ctx.repo, ctx.ledger, T.get(ctx.repo, code["id"]) or code, data, filename=filename, image=blob)
    return {"code": _out(ctx, gs, code), "message": _("TWINT-Code %(name)s gespeichert.", name=code["name"])}


def _image_response(ctx: Ctx, code: dict, download: bool):
    if not code.get("image"):
        raise HTTPException(404)
    path = ctx.repo.file(code["image"])
    if ctx.repo.file(T.IMAGES) not in path.parents or not path.is_file():
        raise HTTPException(404)
    ext = _image_type(code) or ""
    return FileResponse(path, media_type=IMAGE_TYPES.get(ext, "application/octet-stream"),
                        filename=f"twint-{code['id']}.{ext}", content_disposition_type="attachment" if download else "inline")


def _svg(code: dict) -> Response:
    if not code.get("link"):
        raise HTTPException(404)
    return Response(T.qr_svg(code["link"]), media_type="image/svg+xml",
                    headers={"Content-Disposition": f"inline; filename=twint-{code['id']}.svg"})


@router.get("/{code_id}/qr.svg", **file("image/svg+xml"))
def qr(code_id: str, ctx: Ctx = Depends(user_dep)):
    return _svg(_code_or_404(ctx, code_id, _groups(ctx)))


@router.get("/{code_id}/image", **file("application/octet-stream"))
def image(code_id: str, download: bool = False, ctx: Ctx = Depends(user_dep)):
    return _image_response(ctx, _code_or_404(ctx, code_id, _groups(ctx)), download)


@router.get("/{code_id}/poster.pdf", **file("application/pdf"))
def poster(code_id: str, ctx: Ctx = Depends(user_dep)):
    """An A4 page with the QR code to print (for a code with only a PDF sticker: that file)."""
    code = _code_or_404(ctx, code_id, _groups(ctx))
    if not code.get("link") and _image_type(code) == "pdf":
        return _image_response(ctx, code, True)
    path = None
    if code.get("image"):
        path = ctx.repo.file(code["image"])
        if ctx.repo.file(T.IMAGES) not in path.parents or not path.is_file():
            raise HTTPException(404)
    data = T.poster(ctx.settings, code, path)
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=twint-{code['id']}.pdf"})


# ---------------------------------------------------------------- public (a public event's code)

def _public_code(ctx: Ctx, code_id: str) -> dict:
    code = T.get(ctx.repo, code_id)
    ev = _event(ctx, (code or {}).get("event") or "")
    if not code or code.get("archived") or not ev or not ev.get("public") or ev.get("status") != "planned":
        raise HTTPException(404)
    return code


@public_router.get("", response_model=TwintPublicCodes)
def public_codes(event: str = "", ctx: Ctx = Depends(ctx_dep)):
    ev = _event(ctx, event)
    if not ev or not ev.get("public") or ev.get("status") != "planned":
        return {"codes": []}
    return {"codes": [{"id": c["id"], "name": c.get("name", ""), "link": c.get("link", ""),
                       "has_image": bool(c.get("image")), "image_type": _image_type(c)}
                      for c in T.for_event(ctx.repo, event)]}


@public_router.get("/{code_id}/qr.svg", **file("image/svg+xml"))
def public_qr(code_id: str, ctx: Ctx = Depends(ctx_dep)):
    return _svg(_public_code(ctx, code_id))


@public_router.get("/{code_id}/image", **file("application/octet-stream"))
def public_image(code_id: str, ctx: Ctx = Depends(ctx_dep)):
    return _image_response(ctx, _public_code(ctx, code_id), False)


# ---------------------------------------------------------------- payouts

@router.get("/payouts", response_model=TwintPayouts)
def payout_list(ctx: Ctx = Depends(require("finance.read"))):
    names = {c["id"]: c.get("name", "") for c in T.records(ctx.repo)}
    rows, total_gross, total_fee = [], Decimal("0"), Decimal("0")
    for t in T.payouts(ctx.ledger):
        gross, fee = T.gross_and_fee(t)
        if not t.reversed_by:
            total_gross, total_fee = total_gross + gross, total_fee + fee
        code = str(t.meta.get("twint", ""))
        rows.append({"txn_id": t.id, "date": S.date(t.date), "code": code, "name": names.get(code, code),
                     "gross": S.money(gross), "fee": S.money(fee), "net": S.money(gross - fee),
                     "reference": str(t.meta.get("twint_payout", "")), "project_label": P.label(ctx.settings, t.project),
                     "reversed_by": t.reversed_by or None, "document": t.document or None})
    return {"rows": rows, "codes": [{"key": c["id"], "label": c.get("name", "")} for c in T.records(ctx.repo)
                                    if not c.get("archived")],
            "clearing_account": T.clearing_account(ctx.ledger, create=False),
            "clearing_balance": S.money(T.clearing_balance(ctx.ledger)),
            "total_gross": S.money(total_gross), "total_fee": S.money(total_fee)}


@router.post("/payouts", status_code=201, response_model=TwintBooked, operation_id="twint_payout")
async def payout_book(date: str = Form(""), reference: str = Form(""), lines: str = Form("[]"),
                      statement: UploadFile | None = File(None), ctx: Ctx = Depends(require("finance.write"))):
    """Book a payout from TWINT's statement: per code the gross amount and the fee (``lines``, JSON
    ``[{"code", "gross", "fee"}]``), the statement as voucher of every booking."""
    try:
        raw = [TwintPayoutLine.model_validate(x).model_dump() for x in json.loads(lines or "[]")]
    except (ValueError, TypeError, ValidationError):
        raise UserError(_("Die Beträge sind ungültig.")) from None
    day = parse_date(date)
    if not day:
        raise UserError(_("Datum fehlt"))
    filename, blob = "", b""
    if statement is not None and statement.filename:
        if statement.size is not None and statement.size > T.MAX_VOUCHER:
            raise UserError(_("Datei zu gross (max. 15 MB)"))
        filename, blob = statement.filename, await statement.read(T.MAX_VOUCHER + 1)
    with ctx.write(f"TWINT-Auszahlung {day.isoformat()} gebucht"):
        items = T.payout_lines(ctx.repo, raw)
        document = T.store_voucher(ctx.repo, day, filename, blob) if filename else ""
        ids = T.book_payout(ctx.ledger, ctx.settings, items, date=day, user=ctx.user["username"],
                            document=document, reference=reference)
    total = sum((x.gross for x in items), Decimal("0"))
    return {"ids": ids, "message": _("%(n)s TWINT-Buchungen erfasst (%(total)s brutto).", n=len(ids),
                                     total=fmt_money(total, ctx.settings.get("currency", "CHF")))}
