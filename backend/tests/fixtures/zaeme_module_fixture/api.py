"""Routes of the fixture module: one GET for members, one POST for the board, one public GET."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from zaeme.module_api import (MessageOut, Out, ctx_dep, login, module_config, module_settings, require,
                              save_module_settings)

from . import core

router = APIRouter(prefix="/api/fixture", tags=["fixture"])


class Note(Out):
    text: str
    greeting: str
    hello: str
    shared: str


class NoteIn(BaseModel):
    text: str


class Public(Out):
    url: str


@router.get("", response_model=Note)
def get_note(ctx=Depends(login)):
    n = core.note(ctx.repo, ctx.user.get("member_id") or "") or {}
    return {"text": n.get("text", ""), "greeting": module_settings(ctx, "fixture").greeting,
            "hello": core.hello(), "shared": core.shared()}


@router.post("/{member_id}", response_model=MessageOut)
def put_note(member_id: str, body: NoteIn, ctx=Depends(require("fixture.manage"))):
    with ctx.write(f"Notiz {member_id}"):
        ctx.repo.write_data(core.path(member_id), {"member": member_id, "text": body.text})
    return {"message": "ok"}


@router.put("/settings", response_model=MessageOut)
def put_settings(body: dict, ctx=Depends(require("settings.manage"))):
    save_module_settings(ctx, "fixture", body)
    return {"message": "ok"}


@router.get("/public", response_model=Public)
def public(ctx=Depends(ctx_dep)):
    return {"url": module_config(ctx.config, "fixture").url}
