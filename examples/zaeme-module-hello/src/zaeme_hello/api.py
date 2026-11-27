"""Routes of the hello module, all under /api/hello. Core adds the module gate (404 while off)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from zaeme.module_api import MessageOut, Out, login, module_settings, require, save_module_settings, translator

from . import core

_, N_ = translator("hello")

router = APIRouter(prefix="/api/hello", tags=["hello"])


class Greeting(Out):
    greeting: str
    until: str
    read: bool                  # has the logged-in member said they read it?


class GreetingIn(BaseModel):
    greeting: str
    until: str = ""


class Card(Out):
    greeting: str
    read: bool
    readers: int | None         # how many have read it: only for hello.manage


@router.get("", response_model=Greeting)
def get_greeting(ctx=Depends(login)):
    s = module_settings(ctx, "hello")
    mid = ctx.user.get("member_id") or ""
    return {"greeting": s.greeting, "until": s.until, "read": mid in core.marks(ctx.repo)}


@router.put("", response_model=MessageOut)
def put_greeting(body: GreetingIn, ctx=Depends(require("hello.manage"))):
    save_module_settings(ctx, "hello", core.Settings(greeting=body.greeting.strip(), until=body.until))
    return {"message": core.saved_message()}


@router.post("/read", response_model=MessageOut)
def post_read(ctx=Depends(login)):
    mid = ctx.user.get("member_id")
    if mid:
        with ctx.write(f"Gruss gelesen: {mid}"):
            core.mark_read(ctx.repo, mid)
    return {"message": _("Danke fürs Lesen.")}


@router.get("/dashboard", response_model=Card)
def dashboard(ctx=Depends(login)):
    s = module_settings(ctx, "hello")
    marks = core.marks(ctx.repo)
    return {"greeting": core.current(s), "read": (ctx.user.get("member_id") or "") in marks,
            "readers": len(marks) if ctx.can("hello.manage") else None}
