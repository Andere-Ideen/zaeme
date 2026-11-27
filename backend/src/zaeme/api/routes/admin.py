"""Administration: logins and roles, association settings, data repository (git) and backups."""

from __future__ import annotations

import contextlib
import datetime as dt
import os
import re
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from ...core import modules as M
from ...core import events, i18n, qr
from ...core.auth import has_perm
from ...core.errors import UserError
from ...core.i18n import _
from ...core.members import custom_fields, field_key, full_name
from ...core.repo import RepoError
from ...core.settings import STATUTES_DOCUMENT
from ...core.util import to_money
from ...modules.assembly import core as assembly
from ...modules.donations import core as donations
from ...modules.groups import core as G
from ...modules.mail import core as mail
from ...modules.oidc import core as oidc
from ...modules.reminders import core as reminders
from .. import serialize as S
from ..deps import Ctx, require
from .auth import CUSTOM_DEFAULTS
from ..schemas import Category, Commit, Job, KeyLabel, MailEvent, MessageOut, Out, User, file

router = APIRouter(prefix="/api/admin", tags=["admin"])

ADDRESS_KEYS = ("name", "street", "house_no", "postcode", "city", "country", "email")


class Roles(BaseModel):
    roles: list[str] = []
    active: bool = True


class CategoryIn(BaseModel):
    key: str
    label: str
    fee: str = "0"
    household: bool | None = None   # fee per household; None: keep the stored value (module off)


class MemberFieldIn(BaseModel):
    key: str = ""          # empty: a new field, the key is made from the label
    label: str = ""        # empty: the field is removed (stored values stay in the member files)
    type: str = "text"
    options: list[str] = []
    member_visible: bool = False
    member_editable: bool = False


class ReminderLevelIn(BaseModel):
    after_days: int = 0
    fee: str = "0"
    title: str = ""
    text: str = ""


class RemindersIn(BaseModel):
    pay_days: int = 20
    levels: list[ReminderLevelIn] = []


class SettingsIn(BaseModel):
    name: str = ""
    street: str = ""
    house_no: str = ""
    postcode: str = ""
    city: str = ""
    country: str = "CH"
    email: str = ""
    iban: str = ""
    fiscal_year_start_month: int = 1
    resignation_notice_months: int = 6
    member_retention_years: int = 5
    commercial_register: bool = False
    envelope_window: str = "right"
    statutes_url: str = ""
    privacy_url: str = ""
    reminders: RemindersIn | None = None
    language: str = "de"
    categories: list[CategoryIn] = []
    member_fields: list[MemberFieldIn] | None = None   # None: keep the stored ones
    assembly_notice_days: int | None = None            # general assembly; None: keep the stored value
    assembly_majority: str | None = None
    donation_exemption: str | None = None              # donation receipts; None: keep the stored value
    donation_signer: str | None = None
    event_signup_retention_days: int | None = None     # module "events"; None: keep the stored value


class Remote(BaseModel):
    remote: str = ""
    auto_push: bool = False


class UserRow(User):
    name: str
    totp: bool


class Users(Out):
    users: list[UserRow]


class UserSaved(Out):
    user: User
    message: str


class ReminderLevel(Out):
    after_days: int
    fee: str
    title: str
    text: str


class ReminderSettings(Out):
    pay_days: int
    levels: list[ReminderLevel]


class MemberFieldOut(Out):
    key: str
    label: str
    type: str
    options: list[str]
    member_visible: bool
    member_editable: bool


class Settings(Out):
    """The settings form (a value missing in ``settings.yaml`` comes as its default)."""

    name: str
    street: str
    house_no: str
    postcode: str
    city: str
    country: str
    email: str
    iban: str
    fiscal_year_start_month: int
    resignation_notice_months: int
    member_retention_years: int
    commercial_register: bool
    envelope_window: str
    statutes_url: str
    privacy_url: str
    language: str
    reminders: ReminderSettings
    categories: list[Category]
    member_fields: list[MemberFieldOut]
    assembly_notice_days: int
    assembly_majority: str
    donation_exemption: str
    donation_signer: str
    event_signup_retention_days: int
    majorities: dict[str, str]
    languages: dict[str, str]
    qr_problem: str | None


class Jobs(Out):
    pending: list[Job]
    failed: list[Job]


class DataInfo(Out):
    history: list[Commit]
    tags: list[str]
    dirty: bool
    push_error: str | None
    path: str
    remote: str
    auto_push: bool
    can_configure: bool
    jobs: Jobs


class ModuleInfo(Out):
    key: str
    label: str
    description: str
    requires: list[KeyLabel]
    required_by: list[KeyLabel]
    chosen: bool
    enabled: bool
    available: bool
    unavailable_reason: str
    external: bool                     # a module installed from outside Zäme (an extension)
    broken: bool                       # it failed to load: off, no switch (the reason above)
    package: str                       # external: the Python package and its version
    version: str
    source_url: str                    # external: where its source is (AGPL §13)
    permissions: list[str]             # external: the permissions it adds (labels)


class Modules(Out):
    modules: list[ModuleInfo]
    missing: list[str]                 # switched on, but no longer installed (their data stays)


class ModulesSaved(Out):
    modules: list[ModuleInfo]
    missing: list[str]
    message: str


class MailStatus(Out):
    enabled: bool
    module: bool
    dry_run: bool
    host: str
    port: int
    sender: str
    queued: int
    failed: list[Job]
    recent: list[MailEvent]


class Verified(Out):
    ok: bool
    problems: list[str]
    message: str


@router.get("/users", response_model=Users)
def users(ctx: Ctx = Depends(require("users.manage"))):
    names = {m["id"]: full_name(m) for m in ctx.members.all()}
    with_totp = ctx.totp.users()
    return {"users": [dict(S.user(n, u), name=names.get(u.get("member_id"), ""), totp=n in with_totp)
                      for n, u in sorted(ctx.users.all().items())]}


@router.post("/users/{username}/totp/reset", response_model=MessageOut)
def reset_totp(username: str, ctx: Ctx = Depends(require("users.manage"))):
    """For someone who lost the phone and the recovery codes: next login with the password alone."""
    if not ctx.users.get(username):
        raise HTTPException(404)
    if username == ctx.user["username"]:
        # one's own second factor goes off only with a code (``me_totp_disable``): otherwise a stolen
        # administrator session would get around it here, without even the password
        raise UserError(_("Deine eigene Zwei-Faktor-Anmeldung schaltest du unter «Passwort ändern» aus."))
    with ctx.write(f"Zwei-Faktor-Anmeldung zurückgesetzt [{username}]"):
        events.append(ctx.repo, "totp-reset", ctx.user["username"], login=username)
    ctx.totp.remove(username)   # local file, outside the commit: only once the event is committed
    return {"message": _("Zwei-Faktor-Anmeldung von %(username)s zurückgesetzt.", username=username)}


@router.put("/users/{username}", response_model=UserSaved)
def set_roles(username: str, body: Roles, ctx: Ctx = Depends(require("users.manage"))):
    if not ctx.users.get(username):
        raise HTTPException(404)
    with ctx.write(f"Rollen von {username} geändert"):
        ctx.users.set_roles(username, body.roles, active=body.active)
        if not body.active or not has_perm(body.roles, "tokens.manage"):
            # inside the write: should the commit fail, the tokens have ended anyway (never the other way)
            ctx.tokens.end_user(username)
    member_id = ctx.users.get(username).get("member_id")
    if not body.active and member_id:
        G.remove_token(ctx.repo, member_id)  # a deactivated login keeps no calendar feed
    return {"user": S.user(username, ctx.users.get(username)), "message": _("Gespeichert.")}


def member_fields(rows: list[MemberFieldIn]) -> list[dict]:
    """The custom member fields from the settings form (checked by ``core/settings.py`` on saving)."""
    out: list[dict] = []
    for row in rows:
        if not row.label.strip():
            continue
        key = row.key.strip() or field_key(row.label, {f["key"] for f in out} | {r.key for r in rows})
        options = [o for o in row.options if o.strip()] if row.type == "choice" else []
        out.append({"key": key, "label": row.label.strip(), "type": row.type, "options": options,
                    "member_visible": row.member_visible or row.member_editable,
                    "member_editable": row.member_editable})
    return out


@router.get("/settings", response_model=Settings)
def get_settings(ctx: Ctx = Depends(require("settings.manage"))):
    cfg = ctx.repo.settings
    defaults = SettingsIn().model_dump()
    out = {k: defaults[k] if cfg.get(k) is None else cfg[k] for k in defaults
           if k not in ("categories", "reminders", "member_fields", "assembly_notice_days", "assembly_majority",
                        "donation_exemption", "donation_signer", "event_signup_retention_days")}
    out["event_signup_retention_days"] = int(cfg.get("event_signup_retention_days", 30))
    out["donation_exemption"] = str(cfg.get("donation_exemption") or "")
    out["donation_signer"] = str(cfg.get("donation_signer") or "")
    out["assembly_notice_days"] = assembly.notice_days(cfg)
    out["assembly_majority"] = assembly.default_majority(cfg)
    out["majorities"] = {k: _(v) for k, v in assembly.MAJORITIES.items()}
    out["member_fields"] = [{k: f.get(k, d) for k, d in CUSTOM_DEFAULTS.items()} for f in custom_fields(cfg)]
    out["reminders"] = reminders.config(cfg)
    out["categories"] = [{"key": k, "label": c.get("label", ""), "fee": S.money(c.get("fee", 0)),
                          "household": bool(c.get("household"))}
                         for k, c in (cfg.get("categories") or {}).items()]
    out["languages"] = i18n.LANGUAGES
    out["qr_problem"] = qr.problem(cfg)
    return out


@router.put("/settings", response_model=MessageOut)
def put_settings(body: SettingsIn, ctx: Ctx = Depends(require("settings.manage"))):
    # read, change and save under the write lock: keys the form does not edit (closed_through,
    # modules, bank_accounts, git_remote …) may have been saved by another writer meanwhile
    with ctx.write("Einstellungen geändert"):
        new = dict(ctx.repo.settings)
        for k in ADDRESS_KEYS:
            new[k] = getattr(body, k).strip()
        new["country"] = new["country"].upper() or "CH"   # the QR bill and the payment file need the ISO code
        if not re.fullmatch(r"[A-Z]{2}", new["country"]):
            raise UserError(_("Land bitte als zweistelligen Code angeben (z.B. CH, DE, FR)"))
        iban = body.iban.replace(" ", "").upper()
        if iban:
            qr.validate_iban(iban)
        new["iban"] = iban
        new["fiscal_year_start_month"] = max(1, min(12, body.fiscal_year_start_month))
        new["resignation_notice_months"] = max(0, min(6, body.resignation_notice_months))
        new["member_retention_years"] = max(0, body.member_retention_years)
        new["commercial_register"] = body.commercial_register
        if body.reminders is not None:
            levels = [{"after_days": max(0, lv.after_days), "fee": str(to_money(lv.fee or 0)),
                       **({"title": lv.title.strip()} if lv.title.strip() else {}),
                       **({"text": lv.text.strip()} if lv.text.strip() else {})}
                      for lv in body.reminders.levels][:6]
            if any(to_money(lv["fee"]) < 0 for lv in levels):
                raise UserError(_("Gebühren dürfen nicht negativ sein"))
            new["reminders"] = {"pay_days": max(1, min(90, body.reminders.pay_days)), "levels": levels}
        for key in ("statutes_url", "privacy_url"):
            url = getattr(body, key).strip()
            if key == "statutes_url" and url == STATUTES_DOCUMENT:   # the current statutes of module "documents"
                if "documents" not in M.enabled(new, ctx.config) and new.get("statutes_url") != url:   # kept while off
                    raise UserError(_("Das Modul Dokumente ist ausgeschaltet (Einstellungen → Module)."))
            elif url and not url.startswith(("https://", "http://")):
                raise UserError(_("Links müssen mit https:// beginnen"))
            new[key] = url
        new["envelope_window"] = body.envelope_window if body.envelope_window in ("right", "left") else "right"
        new["language"] = i18n.normalize(body.language) or i18n.DEFAULT
        cats = {}
        old_cats = ctx.repo.settings.get("categories") or {}
        for c in body.categories:
            key = "".join(ch for ch in c.key.strip().lower() if ch.isalnum())
            if key and c.label.strip():
                cats[key] = {"label": c.label.strip(), "fee": str(to_money(c.fee or 0))}
                if c.household or c.household is None and (old_cats.get(key) or {}).get("household"):
                    cats[key]["household"] = True
        if not cats:
            raise UserError(_("Mindestens eine Mitgliederkategorie ist nötig"))
        new["categories"] = cats
        if body.member_fields is not None:
            new["member_fields"] = member_fields(body.member_fields)
        if body.assembly_notice_days is not None:
            new["assembly_notice_days"] = max(0, min(180, body.assembly_notice_days))
        if body.assembly_majority is not None:
            new["assembly_majority"] = body.assembly_majority
        if body.donation_exemption is not None or body.donation_signer is not None:
            text, signer = donations.check_settings(
                body.donation_exemption if body.donation_exemption is not None else new.get("donation_exemption", ""),
                body.donation_signer if body.donation_signer is not None else new.get("donation_signer", ""))
            new["donation_exemption"], new["donation_signer"] = text, signer
        if body.event_signup_retention_days is not None:
            new["event_signup_retention_days"] = max(0, min(365, body.event_signup_retention_days))
        ctx.repo.save_settings(new)
    return {"message": _("Einstellungen gespeichert.")}


@router.get("/data", response_model=DataInfo)
def data(ctx: Ctx = Depends(require("repo.manage"))):
    cfg = ctx.repo.settings
    jobs = ctx.repo.jobs
    return {"history": ctx.repo.history(40), "tags": ctx.repo.tags(), "dirty": ctx.repo.is_dirty(),
            "push_error": ctx.repo.last_push_error, "path": str(ctx.repo.path),
            "remote": cfg.get("git_remote", ""), "auto_push": bool(cfg.get("git_auto_push")),
            "can_configure": ctx.can("settings.manage"),
            "jobs": {"pending": [_job(j) for j in jobs.pending()],
                     "failed": [_job(j) for j in jobs.failed(5)]}}


def _job(job) -> dict:
    """A job for display; mail jobs without body and address (they may hold invitation links)."""
    out = job.as_dict()
    if job.kind == "mail":
        out["payload"] = {k: job.payload.get(k) for k in ("member", "subject")}
    return out


class TestMail(BaseModel):
    to: str = ""


class ModulesIn(BaseModel):
    modules: dict[str, bool]


@router.get("/modules", response_model=Modules)
def get_modules(ctx: Ctx = Depends(require("settings.manage"))):
    return {"modules": M.describe(ctx.settings, ctx.config), "missing": M.missing(ctx.settings)}


@router.put("/modules", response_model=ModulesSaved)
def put_modules(body: ModulesIn, ctx: Ctx = Depends(require("settings.manage"))):
    """Switch modules on and off. Nothing is deleted: a module's data waits until it is on again."""
    unknown = set(body.modules) - set(M.MODULES)
    if unknown:
        raise UserError(_("Unbekanntes Modul: %(key)s", key=", ".join(sorted(unknown))))
    # everything from here reads the file under the write lock: a module switched, the year closed or
    # the sign-in set up by the hosting service meanwhile is not written back from a stale copy
    with ctx.write("Module geändert") as repo:
        cfg = ctx.repo.settings
        before = M.chosen(cfg)
        # a module that failed to load has no switch: it keeps the board's choice
        after = {k for k, m in M.MODULES.items() if (k in before if m.broken else body.modules.get(k, k in before))}
        M.check_change(after)
        if "oidc" in before - after and oidc.managed(ctx.repo, ctx.config):
            # the hosting service or the operator signs people in this way: some have no password at all
            raise UserError(_("Die Anmeldung mit OpenID Connect richtet der Betreiber oder Hosting-Dienst ein; "
                              "das Modul lässt sich hier nicht ausschalten."))
        if after == before and cfg.get("modules") is not None:
            return {"modules": M.describe(cfg, ctx.config), "missing": M.missing(cfg), "message": _("Keine Änderung.")}
        change = " ".join([*(f"+{k}" for k in sorted(after - before)), *(f"-{k}" for k in sorted(before - after))])
        repo.pending_message = f"Module geändert: {change or 'festgelegt'} [{ctx.user['username']}]"
        # keys of modules that are not installed now stay: the board's choice is back with the package
        cfg["modules"] = {**(cfg.get("modules") or {}), **{k: k in after for k in M.MODULES}}
        ctx.repo.save_settings(cfg)
    return {"modules": M.describe(ctx.repo.settings, ctx.config), "missing": M.missing(ctx.repo.settings),
            "message": _("Module gespeichert.")}


@router.get("/mail", response_model=MailStatus)
def mail_status(ctx: Ctx = Depends(require("settings.manage"))):
    smtp = ctx.config.smtp
    jobs = ctx.repo.jobs
    return {"enabled": mail.enabled(smtp), "module": ctx.has("mail"), "dry_run": smtp.dry_run, "host": smtp.host, "port": smtp.port,
            "sender": smtp.sender or ctx.settings.get("email", ""),
            "queued": sum(1 for j in jobs.pending() if j.kind == "mail"),
            "failed": [_job(j) for j in jobs.failed(20) if j.kind == "mail"][:5],
            "recent": list(reversed(mail.sent_log(ctx.repo)))[:20]}


@router.post("/mail/test", status_code=202, response_model=MessageOut)
def mail_test(body: TestMail, ctx: Ctx = Depends(require("settings.manage"))):
    if not mail.enabled(ctx.config.smtp):
        raise HTTPException(422, _("E-Mail-Versand ist nicht eingerichtet (SMTP in der Server-Konfiguration)."))
    if not ctx.has("mail"):
        raise HTTPException(422, _("Das Modul E-Mail ist ausgeschaltet (Einstellungen → Module)."))
    me = ctx.members.get(ctx.user.get("member_id") or "") or {}
    to = body.to.strip() or me.get("email", "")
    if "@" not in to:
        raise HTTPException(422, _("Bitte eine E-Mail-Adresse angeben."))
    mail.queue_test(ctx.repo, to, full_name(me) if me else "")
    return {"message": _("Test-E-Mail an %(to)s in die Warteschlange gestellt.", to=to)}


@router.put("/data/remote", response_model=MessageOut)
def set_remote(body: Remote, ctx: Ctx = Depends(require("repo.manage"))):
    ctx.require("settings.manage")
    url = body.remote.strip()
    if url and not (url.startswith(("git@", "ssh://", "https://")) or Path(url).is_absolute()):
        raise UserError(_("Remote muss mit git@, ssh:// oder https:// beginnen (oder ein absoluter Pfad sein)"))
    # https: any user info is a secret (user:password, or a token alone); ssh: only with a password
    # (ssh://git@host/… is just the user name)
    if re.match(r"https://[^/@]+@", url, re.I) or re.match(r"ssh://[^/@]*:[^/@]*@", url, re.I):
        # settings.yaml is committed and pushed: no passwords or tokens in it
        raise UserError(_("Bitte kein Passwort oder Token in der Remote-Adresse; SSH-Schlüssel oder einen Credential-Helper verwenden."))
    with _git_errors(), ctx.write("git-Remote konfiguriert"):
        ctx.repo.set_remote(url)  # before the commit, which may already queue a push
        cfg = ctx.repo.settings
        cfg["git_remote"] = url
        cfg["git_auto_push"] = body.auto_push
        ctx.repo.save_settings(cfg)
    return {"message": _("Remote gespeichert.")}


@contextlib.contextmanager
def _git_errors():
    """On the git routes, git's own message is what the admin needs (no access, remote ahead …)."""
    try:
        yield
    except RepoError as exc:
        raise UserError(str(exc)) from exc


@router.post("/data/push", response_model=MessageOut)
def push(ctx: Ctx = Depends(require("repo.manage"))):
    with _git_errors():
        return {"message": f"Push: {ctx.repo.push().strip() or 'OK'}"}


@router.post("/data/pull", response_model=MessageOut)
def pull(ctx: Ctx = Depends(require("repo.manage"))):
    with _git_errors():
        return {"message": f"Pull: {ctx.repo.pull().strip() or 'OK'}"}


@router.post("/data/verify", response_model=Verified)
def verify(ctx: Ctx = Depends(require("repo.manage"))):
    problems = ctx.repo.verify() + ctx.ledger.errors()
    return {"ok": not problems, "problems": problems,
            "message": _("Integritätsprüfung OK.") if not problems else _("Probleme: %(list)s", list="; ".join(problems))}


@router.get("/data/backup.bundle", **file("application/octet-stream"))
def backup(ctx: Ctx = Depends(require("repo.manage"))):
    """Full backup incl. history as a single git bundle file (restore: git clone file.bundle)."""
    fd, name = tempfile.mkstemp(prefix="backup-", suffix=".bundle", dir=ctx.repo.local)
    os.close(fd)
    out = Path(name)
    try:
        with ctx.repo.locked():  # a consistent state, not one in the middle of a write
            ctx.repo.git("bundle", "create", str(out), "--all", timeout=300)
    except BaseException:
        out.unlink(missing_ok=True)
        raise
    # every download has its own file, removed once it is sent
    return FileResponse(out, filename=f"zaeme-backup-{dt.date.today().isoformat()}.bundle",
                        media_type="application/octet-stream", background=BackgroundTask(out.unlink, missing_ok=True))
