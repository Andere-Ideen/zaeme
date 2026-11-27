"""Turn core objects into JSON-ready dicts.

Money is sent as a string with two decimals ("1234.50") so no amount ever passes through a
float. Dates are ISO strings. Labels (statuses, roles, accounts) are translated into the
request's language here, so the frontend does not need to know the German source texts.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from ..core.i18n import _
from ..core.ledger import Account, Invoice, Txn
from ..core.members import CUSTOM, STATUSES, full_name

META_KEYS = ("user", "invoice", "member", "bank_ref", "reverses", "replaces", "reason", "period", "kind", "document",
             "claim", "payslip")


def money(value) -> str:
    return f"{Decimal(value or 0):.2f}"


def date(value) -> str | None:
    return value.isoformat() if isinstance(value, (dt.date, dt.datetime)) else (value or None)


def account(a: Account) -> dict:
    return {"name": a.name, "label": _(a.label), "display": a.display, "root": a.root, "number": a.number,
            "role": a.role, "parent": a.parent}


def txn(t: Txn, label=None) -> dict:
    label = label or (lambda name: name)
    return {
        "id": t.id, "date": date(t.date), "narration": t.narration, "payee": t.payee,
        "amount": money(t.amount), "kind": t.kind, "document": t.document, "reversed_by": t.reversed_by,
        "postings": [{"account": p.account, "label": label(p.account), "amount": money(p.amount)} for p in t.postings],
        "meta": {k: str(t.meta[k]) for k in META_KEYS if k in t.meta},
        "source": f"{str(t.filename).split('/ledger/')[-1]}:{t.lineno}" if t.filename else None,
        "project": t.project,
    }


def invoice(inv: Invoice, names: dict[str, str] | None = None) -> dict:
    return {
        "number": inv.number, "member_id": inv.member_id, "member_name": (names or {}).get(inv.member_id, ""),
        "date": date(inv.date), "due": date(inv.due), "text": inv.text, "amount": money(inv.amount),
        # the invoiced amount without later reminder fees (``amount`` includes them)
        "base_amount": money(inv.amount - sum((c.amount for c in inv.charges), Decimal(0))),
        "paid": money(inv.paid), "open": money(inv.open_amount), "status": inv.status,
        "status_label": _(inv.status), "reference": inv.reference, "txn_id": inv.txn_id, "cancelled": inv.cancelled,
        "payments": [{"id": p.id, "date": date(p.date), "amount": money(p.amount), "reversed_by": p.reversed_by}
                     for p in inv.payments],
        "charges": [{"id": c.txn_id, "date": date(c.date), "text": c.text, "amount": money(c.amount)}
                    for c in inv.charges],
    }


# what a member sees about themselves: everything except the board's working notes
BOARD_ONLY = ("notes", "no_reminders")
# what someone without members.read (e.g. the auditors) sees about the addressee of an invoice
ADDRESS = ("id", "first_name", "last_name", "street", "house_no", "postcode", "city", "country", "category",
           "status")


def member(m: dict, categories: dict | None = None, scope: str = "board", visible=()) -> dict:
    """A member record for the API. ``scope``: "board" (members.read: the full record), "self" (the
    member's own record, without the board's notes; of the custom fields only the keys in
    ``visible``) or "address" (name and postal address only)."""
    # custom field values as strings (a hand-edited member file may hold numbers)
    custom = {k: str(v) for k, v in (m.get(CUSTOM) or {}).items() if v is not None}
    if scope == "board":
        out = dict(m)
        out.pop(CUSTOM, None)
        if custom:
            out[CUSTOM] = custom
    elif scope == "self":
        out = {k: v for k, v in m.items() if k not in BOARD_ONLY}
        custom = {k: v for k, v in custom.items() if k in set(visible)}
        out.pop(CUSTOM, None)
        if custom:
            out[CUSTOM] = custom
        if isinstance(out.get("application"), dict):
            out["application"] = {k: v for k, v in out["application"].items() if k != "duplicate_email"}
    elif scope == "address":
        out = {k: m[k] for k in ADDRESS if k in m}
    else:
        raise ValueError(f"unknown scope {scope!r}")
    cat = (categories or {}).get(m.get("category", ""), {})
    out["name"] = full_name(m)
    out["status_label"] = _(STATUSES.get(m.get("status", ""), m.get("status", "")))
    out["category_label"] = _(cat.get("label", "")) if cat else m.get("category", "")
    return out


def user(username: str, u: dict) -> dict:
    return {"username": username, "member_id": u.get("member_id"), "roles": u.get("roles", []),
            "active": bool(u.get("active")), "created": u.get("created"),
            "has_password": bool(u.get("password_hash")), "invited": bool(u.get("invite"))}
