"""Public membership application (no login): the form's choices, and submitting it.

Spam protection without third parties: a hidden honeypot field, a signed form token that must be at
least a few seconds and at most a day old, and a per-IP limit.
"""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from itsdangerous import BadSignature, SignatureExpired, TimestampSigner
from pydantic import BaseModel

from ...api import serialize as S
from ...api.deps import Ctx, ctx_dep, secret_key
from ...api.schemas import Category, MessageOut, Out
from ...core import i18n
from ...core.errors import UserError
from ...core.i18n import _
from ..mail import core as mail
from . import core as applications

router = APIRouter(prefix="/api/apply", tags=["apply"])

MIN_SECONDS = 3            # humans need longer than this to fill the form
MAX_AGE = 24 * 3600
PER_IP = 5                 # applications per IP and hour


class ApplicationIn(BaseModel):
    first_name: str = ""
    last_name: str = ""
    street: str = ""
    house_no: str = ""
    postcode: str = ""
    city: str = ""
    country: str = "CH"
    email: str = ""
    phone: str = ""
    birthdate: str = ""
    language: str = ""
    category: str = ""
    message: str = ""
    consent_statutes: bool = False
    consent_privacy: bool = False
    token: str = ""
    website: str = ""      # honeypot: invisible to people, bots fill it


class ApplyForm(Out):
    open: bool
    name: str
    statutes_url: str
    privacy_url: str
    categories: list[Category]
    languages: dict[str, str]
    currency: str
    token: str


def _signer(ctx: Ctx) -> TimestampSigner:
    return TimestampSigner(secret_key(ctx.config), salt="zaeme-apply")


@router.get("", response_model=ApplyForm)
def form(ctx: Ctx = Depends(ctx_dep)):
    cfg = ctx.settings
    return {"open": applications.is_open(cfg), "name": cfg.get("name", ""),
            "statutes_url": applications.statutes_link(ctx.repo, cfg)[0], "privacy_url": cfg.get("privacy_url", ""),
            "categories": [{"key": k, "label": _(c.get("label", k)), "fee": S.money(c.get("fee", 0)),
                            "household": bool(c.get("household"))}
                           for k, c in (cfg.get("categories") or {}).items()],
            "languages": i18n.LANGUAGES, "currency": cfg.get("currency", "CHF"),
            "token": _signer(ctx).sign(b"apply").decode()}


@router.post("", status_code=201, response_model=MessageOut)
def submit(body: ApplicationIn, ctx: Ctx = Depends(ctx_dep)):
    if not applications.is_open(ctx.settings):
        raise HTTPException(422, _("Online-Anmeldungen sind zurzeit nicht möglich."))
    limiter, errors = ctx.request.app.state.apply_limiter, ctx.request.app.state.apply_error_limiter
    ip = ctx.request.client.host if ctx.request.client else "-"
    if limiter.blocked(ip) or errors.blocked(ip):
        raise HTTPException(429, _("Zu viele Anträge. Bitte später nochmals versuchen."))
    try:
        age = _signer(ctx).unsign(body.token, max_age=MAX_AGE, return_timestamp=True)[1]
    except (BadSignature, SignatureExpired):
        raise HTTPException(422, _("Das Formular ist abgelaufen. Bitte Seite neu laden.")) from None
    too_fast = (dt.datetime.now(dt.timezone.utc) - age).total_seconds() < MIN_SECONDS
    message = _("Danke! Dein Antrag ist eingegangen. Der Vorstand meldet sich bei dir.")
    if body.website or too_fast:
        return {"message": message}        # looks like a bot: pretend success, store nothing
    try:
        with ctx.repo.write("Online-Mitgliedschaftsantrag [online]"):
            m = applications.submit(ctx.repo, body.model_dump())
    except UserError:
        errors.fail(ip)  # a typo in the form doesn't use up one of the few applications per hour
        raise
    limiter.fail(ip)
    if ctx.has("mail"):
        mail.queue_application_received(ctx.repo, m)
    return {"message": message}
