"""Dashboard and self service: every logged-in member sees and edits only their own data."""

from __future__ import annotations

import datetime as dt
import json
import logging
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from ...core import events, modules, totp
from ...core.auth import AuthError, RateLimiter, Users
from ...core.errors import UserError
from ...core.i18n import _
from ...core.members import STATUSES, custom_fields, full_name, resignation_effective
from ...core.util import fmt_date
from ...modules.assembly import api as assembly_api
from ...modules.donations import api as donations_api
from ...modules.documents import api as documents_api
from ...modules.expenses import api as expenses_api
from ...modules.households import api as households_api
from ...modules.inventory import api as inventory_api
from .. import serialize as S
from ..deps import Ctx, user_dep
from ..schemas import AccountBalance, Date, Invoice, MeIn, Member, MessageOut, Money, Out, Partial, file

router = APIRouter(prefix="/api", tags=["me"])


class PasswordChange(BaseModel):
    old: str
    new: str
    new2: str


class ResignConfirm(BaseModel):
    confirm: bool = False


class CategoryCount(Out):
    key: str
    label: str
    count: int


class DashboardMembers(Out):
    counts: dict[str, int]
    resigning: list[Member]
    applicants: list[Member]
    by_category: list[CategoryCount]


class DashboardFinance(Out):
    fy: str
    money: list[AccountBalance]
    result: Money
    open_total: Money
    open_count: int
    errors: list[str]


class Dashboard(Partial):
    """``members`` and ``finance`` only for those who may read them."""

    me: Member | None
    my_invoices: list[Invoice]
    household_invoices: list[Invoice] = []   # open invoices to the household's contact covering me (read-only)
    members: DashboardMembers | None = None
    finance: DashboardFinance | None = None
    assembly: assembly_api.AssemblySmall | None = None   # the next general assembly (module "assembly")
    expenses: expenses_api.DashboardClaims | None = None  # open claims, for finance.write (module "expenses")
    my_loans: list[inventory_api.MemberLoan] = []          # what I have borrowed now (module "inventory")
    inventory: inventory_api.DashboardInventory | None = None  # lent out now, for members.read (module "inventory")
    documents: list[documents_api.DocumentOut] = []        # the newest documents I may see (module "documents")


class Me(Out):
    member: Member
    invoices: list[Invoice]
    # invoices to another member of the household (the contact) that cover this member: shown read-only,
    # member_name is the payer (module "households")
    household_invoices: list[Invoice]
    household: households_api.HouseholdBrief | None   # the member's household (module "households")
    donations: list[donations_api.DonationYear]       # own donations per year, newest first (module "donations")
    loans: list[inventory_api.MemberLoan]             # what the member borrowed, current first (module "inventory")
    documents: list[documents_api.DocumentOut]        # the association's documents for all members (module "documents")


class MeUpdated(Out):
    member: Member
    changed: list[str]
    message: str


class TotpState(Out):
    enabled: bool
    recovery_left: int


class TotpSetup(Out):
    secret: str
    uri: str
    qr_svg: str


class TotpEnabled(Out):
    recovery_codes: list[str]
    message: str


class ResignInfo(Out):
    effective: Date | None
    status: str | None
    notice_months: int
    fiscal_year_start_month: int


class Resigned(Out):
    member: Member
    message: str


@router.get("/dashboard", response_model=Dashboard)
def dashboard(ctx: Ctx = Depends(user_dep)):
    L = ctx.ledger
    data: dict = {"me": own(ctx, ctx.member) if ctx.member else None,
                  "my_invoices": [S.invoice(i) for i in L.invoices(ctx.user["member_id"]) if i.open_amount > 0]
                  if ctx.has("invoices") else []}
    if ctx.member and ctx.has("invoices"):
        data["household_invoices"] = household_invoices(ctx, ctx.member["id"], only_open=True)
    next_assembly = assembly_api.upcoming_for(ctx)
    if next_assembly:
        data["assembly"] = next_assembly
    claims = expenses_api.dashboard(ctx)
    if claims:
        data["expenses"] = claims
    if ctx.member and ctx.has("inventory"):
        data["my_loans"] = [x for x in inventory_api.loans_for(ctx, ctx.member["id"]) if not x["until"]]
    lent = inventory_api.dashboard(ctx)
    if lent:
        data["inventory"] = lent
    if ctx.has("documents"):
        data["documents"] = documents_api.newest(ctx)
    if ctx.can("members.read"):
        allm = ctx.members.all()
        cats = ctx.settings.get("categories", {})
        by_cat: dict[str, int] = {}
        for m in allm:
            if m.get("status") in ("active", "resigning"):
                by_cat[m.get("category", "")] = by_cat.get(m.get("category", ""), 0) + 1
        data["members"] = {
            "counts": {s: sum(1 for m in allm if m.get("status") == s) for s in STATUSES},
            "resigning": [S.member(m, cats) for m in allm if m.get("status") == "resigning"],
            "applicants": [S.member(m, cats) for m in allm if m.get("status") == "applicant"],
            "by_category": [{"key": k, "label": _(cats.get(k, {}).get("label", k)), "count": n}
                            for k, n in by_cat.items()],
        }
    if ctx.can("finance.read"):
        start, end, label = L.fiscal_year()
        invs = L.invoices() if ctx.has("invoices") else []
        data["finance"] = {
            "fy": label,
            "money": [{"account": S.account(a), "balance": S.money(L.account_balance(a.name))}
                      for a in L.money_accounts()],
            "result": S.money(L.income_statement(start, end)["result"]),
            "open_total": S.money(sum((i.open_amount for i in invs), Decimal(0))),
            "open_count": sum(1 for i in invs if i.open_amount > 0),
            "errors": L.errors(),
        }
    return data


def own(ctx: Ctx, m: dict) -> dict:
    """The member's own record as they see it (custom fields: only those visible to members)."""
    return S.member(m, ctx.settings.get("categories"), "self",
                    visible=[f["key"] for f in custom_fields(ctx.settings, "self")])


def household_invoices(ctx: Ctx, member_id: str, only_open: bool = False) -> list[dict]:
    """Household invoices that went to another member (the contact) and cover this one, newest
    first, with the payer's name. Only for showing: the invoice itself stays the contact's."""
    if not ctx.has("households"):
        return []
    invoices = sorted((i for i in households_api.covering_invoices(ctx, member_id=member_id)
                       if not only_open or i.open_amount > 0), key=lambda i: (i.date, i.number), reverse=True)
    names = {i.member_id: full_name(ctx.members.get(i.member_id)) for i in invoices}
    return [S.invoice(i, names) for i in invoices]


def own_member(ctx: Ctx) -> dict:
    if not ctx.member:
        raise HTTPException(404, _("Zu diesem Login gibt es keinen Mitgliederdatensatz."))
    return ctx.member


@router.get("/me", response_model=Me)
def me(ctx: Ctx = Depends(user_dep)):
    m = own_member(ctx)
    return {"member": own(ctx, m),
            "invoices": [S.invoice(i) for i in ctx.ledger.invoices(m["id"])] if ctx.has("invoices") else [],
            "household_invoices": household_invoices(ctx, m["id"]) if ctx.has("invoices") else [],
            "household": households_api.brief(ctx, m["id"]) if ctx.has("households") else None,
            "donations": donations_api.for_member(ctx, m["id"]) if ctx.has("donations") else [],
            "loans": inventory_api.loans_for(ctx, m["id"]) if ctx.has("inventory") else [],
            "documents": documents_api.for_members(ctx) if ctx.has("documents") else []}


@router.put("/me", response_model=MeUpdated)
def me_update(body: MeIn, ctx: Ctx = Depends(user_dep)):
    m = own_member(ctx)
    with ctx.write(f"Eigene Daten geändert ({m['id']})"):
        m, changed = ctx.members.update(m["id"], body.given(), board=False)
    return {"member": own(ctx, m), "changed": changed,
            "message": _("Gespeichert.") if changed else _("Keine Änderungen.")}


def check_own_password(ctx: Ctx, password: str, message: str) -> None:
    """The password of the logged-in user, throttled like the login: a stolen session cookie must
    not be enough to guess the password (and then switch off 2FA or take over the login)."""
    limiter: RateLimiter = ctx.request.app.state.limiter
    key = f"pw|{ctx.user['username']}"
    if limiter.blocked(key):
        raise HTTPException(429, _("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen."))
    if not ctx.users.verify(ctx.user["username"], password):
        limiter.fail(key)
        raise AuthError(message)
    limiter.reset(key)


def check_own_code(ctx: Ctx, code: str) -> None:
    """The second factor of the logged-in user when it is on, after ``check_own_password()``:
    throttled under the login's own key ``totp|<user>`` (the same secret is guessed there), never
    the password's, which a correct password resets on every try."""
    name = ctx.user["username"]
    if not ctx.totp.enabled(name):
        return
    limiter: RateLimiter = ctx.request.app.state.limiter
    key = f"totp|{name}"
    if limiter.blocked(key):
        raise HTTPException(429, _("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen."))
    if not ctx.totp.check(name, code):
        limiter.fail(key)
        raise AuthError(_("Der Code stimmt nicht. Bitte den aktuellen Code aus der App eingeben."))
    limiter.reset(key)


@router.post("/me/password", response_model=MessageOut)
def me_password(body: PasswordChange, ctx: Ctx = Depends(user_dep)):
    if body.new != body.new2:
        raise AuthError(_("Die neuen Passwörter stimmen nicht überein"))
    check_own_password(ctx, body.old, _("Das bisherige Passwort ist falsch"))
    with ctx.write("Passwort geändert"):
        ctx.users.set_password(ctx.user["username"], body.old, body.new)
    ctx.session["pwv"] = Users.session_version(ctx.users.get(ctx.user["username"]))
    return {"message": _("Passwort geändert.")}


class TotpCode(BaseModel):
    code: str


class TotpOff(BaseModel):
    password: str
    code: str = ""      # a current code or a recovery code: the password alone is not enough


@router.get("/me/totp", response_model=TotpState)
def me_totp(ctx: Ctx = Depends(user_dep)):
    name = ctx.user["username"]
    return {"enabled": ctx.totp.enabled(name), "recovery_left": ctx.totp.recovery_left(name)}


@router.post("/me/totp/start", response_model=TotpSetup)
def me_totp_start(ctx: Ctx = Depends(user_dep)):
    """A new secret for the authenticator app (as QR code and as text for typing in)."""
    name = ctx.user["username"]
    if ctx.totp.enabled(name):
        raise UserError(_("Die Zwei-Faktor-Anmeldung ist bereits eingeschaltet."))
    secret = ctx.totp.start(name)
    link = totp.uri(secret, name, ctx.settings.get("name") or "Zäme")
    return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), "uri": link,
            "qr_svg": totp.qr_svg(link)}


@router.post("/me/totp/confirm", response_model=TotpEnabled)
def me_totp_confirm(body: TotpCode, ctx: Ctx = Depends(user_dep)):
    name = ctx.user["username"]
    wrong = _("Der Code stimmt nicht. Bitte den aktuellen Code aus der App eingeben.")
    checked = ctx.totp.check_pending(name, body.code)
    if checked is None:
        raise AuthError(wrong)
    # .zaeme/totp.json is not part of the commit (nor of its rollback): it changes only once the
    # event is committed, so the audit trail and the 2FA state never disagree
    with ctx.write(f"Zwei-Faktor-Anmeldung eingeschaltet [{name}]"):
        events.append(ctx.repo, "totp-enabled", name)
    codes = ctx.totp.enable(name, *checked)
    if codes is None:   # set up anew in another tab meanwhile
        raise AuthError(wrong)
    return {"recovery_codes": codes,
            "message": _("Zwei-Faktor-Anmeldung eingeschaltet. Bewahre die Ersatzcodes sicher auf.")}


@router.post("/me/totp/disable", response_model=MessageOut)
def me_totp_disable(body: TotpOff, ctx: Ctx = Depends(user_dep)):
    name = ctx.user["username"]
    check_own_password(ctx, body.password, _("Das Passwort stimmt nicht."))
    # the second factor too: a stolen session plus the password must not switch it off and with it
    # the code check of every other route (DAV, OIDC) and of the login
    check_own_code(ctx, body.code)
    with ctx.write(f"Zwei-Faktor-Anmeldung ausgeschaltet [{name}]"):
        events.append(ctx.repo, "totp-disabled", name)
    ctx.totp.remove(name)   # after the commit (see me_totp_confirm)
    return {"message": _("Zwei-Faktor-Anmeldung ausgeschaltet.")}


@router.get("/me/export.json", **file("application/json"))
def me_export(ctx: Ctx = Depends(user_dep)):
    """Right of access (Art. 25 DSG): all data stored about the logged-in member."""
    mid = ctx.user.get("member_id") or None   # a login without a member record has no bookings
    login_info = {k: v for k, v in ctx.user.items() if k not in ("password_hash", "invite", "reset")}
    bookings = [{"id": t.id, "date": t.date.isoformat(), "text": t.narration,
                 "postings": [{"account": p.account, "amount": str(p.amount)} for p in t.postings]}
                for t in ctx.ledger.transactions() if mid and t.meta.get("member") == mid]
    payload = {"exported": dt.datetime.now().isoformat(timespec="seconds"),
               "association": ctx.settings.get("name"), "member": ctx.members.get(mid),
               # what the custom fields in "member" are (values of removed fields stay in the record)
               "custom_fields": {f["key"]: f["label"] for f in custom_fields(ctx.settings)},
               "login": login_info, "bookings": bookings,
               "events": events.query(ctx.repo, member=mid) if mid else [],
               # circulars addressed to the member (also when the delivery failed); no other recipients
               "circulars": [{"id": e["id"], "ts": e.get("ts", ""), "subject": e.get("subject", "")}
                             for e in events.query(ctx.repo, "circular") if mid and mid in (e.get("recipients") or [])],
               **module_data(ctx, mid),
               "two_factor_login": ctx.totp.enabled(ctx.user["username"]),
               "note": _("Auskunft nach Art. 25 DSG. Buchungen werden nach Art. 958f OR 10 Jahre aufbewahrt.")}
    return Response(json.dumps(payload, ensure_ascii=False, indent=2, default=str), media_type="application/json",
                    headers={"Content-Disposition": f"attachment; filename=meine-daten-{mid or ctx.user['username']}.json"})


def module_data(ctx: Ctx, mid: str | None) -> dict:
    """Each module's part of the export (hook ``personal_data``), also of modules that are off:
    switching off never hides data from the export. A built-in module's part keeps its own keys
    (``expense_claims`` …), an external one's goes under ``modules.<key>``. A module whose part
    can't be read (it raises, failed to load, or is no longer installed but left data) is named
    in ``incomplete``: the export is still delivered, a legal right is never blocked by a module."""
    out: dict = {}
    external: dict = {}
    incomplete: list[str] = []
    for m, fn in modules.hooks("personal_data"):
        try:
            part = fn(ctx, mid)
        except Exception:  # noqa: BLE001
            if not m.external:
                raise
            logging.getLogger("zaeme.modules").exception("Modul %s: personal_data fehlgeschlagen", m.key)
            incomplete.append(m.key)
            continue
        if m.external:
            external[m.key] = part
        else:
            out.update(part or {})
    incomplete += [k for k in modules.unreadable(ctx.repo, ctx.settings) if k not in incomplete]
    if external:
        out["modules"] = external
    if incomplete:
        out["incomplete"] = sorted(incomplete)
        out["incomplete_note"] = _("Die Daten dieser Module fehlen in der Auskunft: %(modules)s. Bitte melde das dem Vorstand.",
                                   modules=", ".join(sorted(incomplete)))
    return out


def effective_resignation(ctx: Ctx) -> dt.date:
    start_month = int(ctx.settings.get("fiscal_year_start_month", 1))
    return resignation_effective(dt.date.today(), int(ctx.settings.get("resignation_notice_months", 6)),
                                 12 if start_month == 1 else start_month - 1)


@router.get("/me/resign", response_model=ResignInfo)
def me_resign_info(ctx: Ctx = Depends(user_dep)):
    m = own_member(ctx)
    return {"effective": S.date(effective_resignation(ctx)), "status": m.get("status"),
            "notice_months": int(ctx.settings.get("resignation_notice_months", 6)),
            "fiscal_year_start_month": int(ctx.settings.get("fiscal_year_start_month", 1))}


@router.post("/me/resign", response_model=Resigned)
def me_resign(body: ResignConfirm, ctx: Ctx = Depends(user_dep)):
    m = own_member(ctx)
    if not body.confirm:
        raise UserError(_("Bitte bestätigen."))
    with ctx.write(f"Austritt erklärt ({m['id']})"):
        m = ctx.members.declare_resignation(m["id"])
    return {"member": own(ctx, m),
            "message": _("Dein Austritt ist erfasst und wird per %(date)s wirksam.", date=fmt_date(m["left"]))}
