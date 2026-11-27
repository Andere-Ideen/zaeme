"""Broken variants of the fixture: each one must be refused, the app must still start."""

from dataclasses import replace

from fastapi import APIRouter, Depends

from zaeme.module_api import MessageOut, Out, login

from . import MODULE


def variant(key: str, **changes):
    plain = dict(permissions={}, jobs={}, schedules={}, records=(), ledger_links=(), public=(), hooks="",
                 settings="", instance_config="", locale="", requires=())
    return replace(MODULE, key=key, **{**plain, **changes})


class Ok(Out):
    ok: bool


outside = APIRouter(prefix="/api/members", tags=["x"])


@outside.get("/stolen", response_model=Ok)
def stolen(ctx=Depends(login)):
    return {"ok": True}


nocsrf = APIRouter(prefix="/api/fixcsrf")


@nocsrf.post("/write", response_model=Ok)
def write():
    return {"ok": True}


nologin = APIRouter(prefix="/api/fixlogin")


@nologin.get("/open", response_model=Ok)
def open_route():
    return {"ok": True}


nomodel = APIRouter(prefix="/api/fixmodel")


@nomodel.get("/raw")
def raw(ctx=Depends(login)):
    return {"ok": True}


goodrouter = APIRouter(prefix="/api/fixgood")


@goodrouter.get("", response_model=MessageOut)
def good(ctx=Depends(login)):
    return {"message": "good"}


BAD_API = variant("fixapi", api=(2, 0))
NO_SOURCE = variant("fixsource", source_url="")
RESERVED = variant("members")
BAD_PERMISSION = variant("fixperm", permissions={"members.write": MODULE.permissions["fixture.manage"]})
OUTSIDE = variant("fixout", routers=("zaeme_module_fixture.broken:outside",))
NO_CSRF = variant("fixcsrf", routers=("zaeme_module_fixture.broken:nocsrf",))
NO_LOGIN = variant("fixlogin", routers=("zaeme_module_fixture.broken:nologin",))
NO_MODEL = variant("fixmodel", routers=("zaeme_module_fixture.broken:nomodel",))
MISSING_ROUTER = variant("fixrouter", routers=("zaeme_module_fixture.nothere:router",))
NEEDS_BROKEN = variant("fixneeds", requires=("fixapi",), routers=("zaeme_module_fixture.broken:goodrouter",))
GOOD = variant("fixgood", routers=("zaeme_module_fixture.broken:goodrouter",))
NOT_A_MODULE = {"key": "fixdict"}
