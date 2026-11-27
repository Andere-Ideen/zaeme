"""Cost centres / projects (Kostenstellen): an event, a section, a fund.

Projects are defined in ``settings.yaml`` (``projects``: key, label, active) and chosen when
booking. The ledger stores the project as the beancount tag ``#projekt-<key>`` on the transaction,
so the books stay readable with other beancount tools. Like every booking, the tag is never
changed: a wrong project is corrected with a reversal (which carries the same tag, so the project
nets to zero) and a new booking with the right project (``move()``, one commit).

The result per project (income, expenses, balance) comes from the income and expense postings
of the tagged bookings; what has no project is shown as its own line, so the lines add up to the
income statement.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata
from decimal import Decimal

from .errors import UserError
from .i18n import _
from .ledger import PROJECT_TAG, ZERO, Ledger, LedgerError, Txn
from .repo import DataRepo
from .settings import MAX_PROJECTS
from .util import parse_date

# bookings whose meaning other code derives from their meta: a project change by reversal and
# new booking would copy that meta (invoice number, claim …), so those are corrected by hand
MOVABLE_KINDS = ("",)


def tag(key: str) -> str:
    return PROJECT_TAG + key


def defined(settings: dict) -> list[dict]:
    """The projects of the settings, in their order: ``{"key", "label", "active"}``."""
    return [{"key": str(p.get("key", "")), "label": str(p.get("label", "")), "active": p.get("active", True) is not False}
            for p in settings.get("projects") or [] if p.get("key")]


def active(settings: dict) -> list[dict]:
    return [p for p in defined(settings) if p["active"]]


def label(settings: dict, key: str | None) -> str | None:
    """The project's label; a key no longer defined (or never, e.g. a tag typed by hand) shows as itself."""
    if not key:
        return None
    return next((p["label"] for p in defined(settings) if p["key"] == key), key)


def check(settings: dict, key: str | None) -> str:
    """The project to book on: "" for none, else an active project of the settings."""
    key = (key or "").strip()
    if not key:
        return ""
    if not any(p["key"] == key for p in active(settings)):
        raise LedgerError(_("Unbekanntes oder abgeschlossenes Projekt %(key)s", key=key))
    return key


def tags(settings: dict, key: str | None) -> list[str]:
    key = check(settings, key)
    return [tag(key)] if key else []


def in_use(ledger: Ledger) -> set[str]:
    """Project keys that have at least one booking (in any year)."""
    return {t.project for t in ledger.transactions() if t.project}


def new_key(label_text: str, taken=()) -> str:
    """A key for a new project from its label: "Sommerfest 2026" → "sommerfest-2026"."""
    text = label_text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    key = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:32].strip("-") or "projekt"
    out, n = key, 2
    while out in taken:
        out, n = f"{key}-{n}", n + 1
    return out


def save(repo: DataRepo, ledger: Ledger, rows: list[dict]) -> list[dict]:
    """Replace the project list (inside ``repo.write``). A row without key gets one from its label;
    a project with bookings can be closed (``active: false``) or renamed, but not removed."""
    out: list[dict] = []
    rows = [r for r in rows if str(r.get("label") or "").strip()]
    if len(rows) > MAX_PROJECTS:
        raise UserError(_("Höchstens %(n)s Projekte", n=MAX_PROJECTS))
    used = in_use(ledger)
    for row in rows:
        key = str(row.get("key") or "").strip()
        if not key:
            # never reuse a tag the ledger already has (typed by hand, or of an earlier project)
            key = new_key(str(row["label"]), {p["key"] for p in out} | {str(r.get("key") or "") for r in rows} | used)
        out.append({"key": key, "label": str(row["label"]).strip(), "active": row.get("active", True) is not False})
    kept = {p["key"] for p in out}
    old = {p["key"]: p["label"] for p in defined(repo.settings)}
    removed = sorted(used & (set(old) - kept))
    if removed:
        raise UserError(_("Das Projekt %(label)s hat Buchungen und kann nicht entfernt werden. Schliesse es stattdessen ab.",
                          label=old[removed[0]]))
    repo.save_settings({**repo.settings, "projects": out})
    return defined(repo.settings)


# ---------------------------------------------------------------- results
def _amounts(t: Txn) -> tuple[Decimal, Decimal]:
    income = -sum((p.amount for p in t.postings if p.account.split(":")[0] == "Income"), ZERO)
    expenses = sum((p.amount for p in t.postings if p.account.split(":")[0] == "Expenses"), ZERO)
    return income, expenses


def _line(key: str | None, label_text: str, active_flag: bool, income: Decimal, expenses: Decimal, count: int) -> dict:
    return {"key": key, "label": label_text, "active": active_flag, "income": income, "expenses": expenses,
            "result": income - expenses, "count": count}


def results(ledger: Ledger, settings: dict, start: dt.date, end: dt.date) -> dict:
    """Income, expenses and result per project between ``start`` and ``end``.

    ``projects``: the defined projects (active ones always, closed ones only with bookings in the
    period), then project tags found in the ledger that the settings no longer define;
    ``none``: bookings without project; ``total``: everything (equals the income statement).
    """
    sums: dict[str | None, list] = {}
    for t in ledger.transactions(start, end):
        income, expenses = _amounts(t)
        if not income and not expenses:
            continue   # a payment, a transfer: no effect on the result
        s = sums.setdefault(t.project, [ZERO, ZERO, 0])
        s[0] += income
        s[1] += expenses
        s[2] += 1
    lines = []
    known = defined(settings)
    for p in known:
        s = sums.get(p["key"])
        if s or p["active"]:
            s = s or [ZERO, ZERO, 0]
            lines.append(_line(p["key"], p["label"], p["active"], *s))
    names = {p["key"] for p in known}
    for key in sorted(k for k in sums if k and k not in names):
        lines.append(_line(key, key, False, *sums[key]))
    none = sums.get(None, [ZERO, ZERO, 0])
    total_income = sum((s[0] for s in sums.values()), ZERO)
    total_expenses = sum((s[1] for s in sums.values()), ZERO)
    return {"start": start, "end": end, "projects": lines,
            "none": _line(None, _("Ohne Projekt"), True, *none),
            "total": _line(None, _("Total"), True, total_income, total_expenses, sum(s[2] for s in sums.values()))}


# ---------------------------------------------------------------- correcting
def movable(t: Txn) -> bool:
    return t.kind in MOVABLE_KINDS and not t.reversed_by


def move(ledger: Ledger, settings: dict, txn_id: str, project: str | None, date=None, reason: str = "",
         user: str = "") -> tuple[str, str]:
    """Put a booking on another project (or on none): reversal plus the same booking with the new
    tag, both on ``date`` (default: the booking's own date while its period is open, else today).
    Must be called inside ``repo.write``. Returns the ids of the reversal and the new booking."""
    t = ledger.txn(txn_id)
    if not t:
        raise LedgerError(_("Buchung %(id)s nicht gefunden", id=txn_id))
    if t.kind not in MOVABLE_KINDS:
        raise LedgerError(_("Das Projekt dieser Buchung kann nicht hier geändert werden: storniere sie und buche neu."))
    key = check(settings, project)
    if (key or None) == t.project:
        raise LedgerError(_("Die Buchung gehört bereits zu diesem Projekt."))
    day = parse_date(date) if date else None
    if not day:
        closed = parse_date(settings.get("closed_through"))
        day = t.date if not closed or t.date > closed else dt.date.today()
    note = reason.strip() or _("Projekt geändert")
    meta = {k: v for k, v in t.meta.items() if k not in ("id", "user")}
    meta.update({"replaces": txn_id, "user": user})
    keep = [x for x in sorted(t.tags) if not x.startswith(PROJECT_TAG)]
    with ledger.batch():
        storno = ledger.reverse(txn_id, day, note, user)
        new = ledger.book(day, t.narration, [(p.account, p.amount) for p in t.postings], payee=t.payee,
                          meta=meta, tags=keep + ([tag(key)] if key else []))
    return storno, new
