"""Inventory: what the association owns (instruments, costumes, equipment) and who has it.

One YAML file per item, ``inventory/I0001.yaml``::

    id: I0001
    name: Trompete
    category: Instrument
    serial: YTR-2330-0815
    value: '850.00'
    location: Probelokal
    notes: ''
    loans:
      - member: M0004
        since: '2026-09-01'
        until: '2026-11-20'
      - member: M0005
        since: '2026-11-25'
        note: mit Koffer

A loan without ``until`` is the current one, at most one per item. Giving an item back sets
``until`` and keeps the loan, so the history stays readable without git. An item that is gone
(sold, broken, lost) is retired (``retired``: the date) instead of deleted and cannot be lent.
``value`` is a money string ("" when unknown), e.g. for the insurance; the inventory is no part
of the bookkeeping. Loans store member IDs only, like the event log.
"""

from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

from ...core.errors import UserError
from ...core.i18n import _
from ...core.members import CURRENT, full_name
from ...core.repo import DataRepo
from ...core.util import parse_date, to_money

DIR = "inventory"
ID = re.compile(r"I\d{4,6}")
LIMITS = {"name": 100, "category": 50, "serial": 100, "location": 100, "notes": 2000}
FIELDS = ("name", "category", "serial", "value", "location", "notes")
MAX_NOTE = 200


class InventoryError(UserError):
    pass


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def records(repo: DataRepo) -> list[dict]:
    out = [i for p in repo.data_files(DIR, pattern="I*")
           if ID.fullmatch(p.stem) and isinstance(i := repo.read_data(DIR, p.name, numbers=False), dict) and i]
    return sorted(out, key=lambda i: (i.get("category", "").lower(), i.get("name", "").lower(), i["id"]))


def get(repo: DataRepo, item_id: str) -> dict | None:
    if not item_id or not ID.fullmatch(item_id):
        return None
    # an item has no numbers: "serial: 12345" or "value: 850.00" typed by hand is text
    i = repo.read_data(DIR, f"{item_id}.yaml", numbers=False)
    return i if isinstance(i, dict) else None


def next_id(repo: DataRepo) -> str:
    nums = [int(p.stem[1:]) for p in repo.data_files(DIR, pattern="I*") if ID.fullmatch(p.stem)]
    return f"I{(max(nums) + 1) if nums else 1:04d}"


def current_loan(item: dict) -> dict | None:
    return next((x for x in item.get("loans", []) if not x.get("until")), None)


def value(item: dict) -> Decimal | None:
    return to_money(item["value"]) if item.get("value") else None


def total_value(items: list[dict]) -> Decimal:
    """The value of everything the association still has (retired items don't count)."""
    return sum((v for i in items if not i.get("retired") and (v := value(i)) is not None), Decimal(0))


def categories(items: list[dict]) -> list[str]:
    """The categories in use, for choosing one when entering an item."""
    return sorted({i["category"] for i in items if i.get("category")}, key=str.lower)


def _clean(data: dict, item: dict | None = None) -> dict:
    """The item's fields from user input; fields that are missing keep their value."""
    out = {}
    for key in FIELDS:
        if key not in data or data[key] is None:
            if item is not None:
                out[key] = item.get(key, "")
            continue
        text = str(data[key]).strip()
        if key == "value":
            if text:
                amount = to_money(text)
                if amount < 0:
                    raise InventoryError(_("Der Wert darf nicht negativ sein"))
                text = f"{amount:.2f}"
        elif len(text) > LIMITS[key]:
            raise InventoryError(_("Die Angabe «%(field)s» ist zu lang", field=_label(key)))
        out[key] = text
    if not out.get("name"):
        raise InventoryError(_("Der Gegenstand braucht eine Bezeichnung"))
    return {k: out.get(k, "") for k in FIELDS}


def _label(key: str) -> str:
    return {"name": _("Bezeichnung"), "category": _("Kategorie"), "serial": _("Seriennummer"),
            "location": _("Standort"), "notes": _("Bemerkungen")}[key]


def _save(repo: DataRepo, item: dict) -> dict:
    repo.write_data(f"{DIR}/{item['id']}.yaml", item)
    return item


def create(repo: DataRepo, data: dict) -> dict:
    """A new item (inside ``repo.write``)."""
    item = {"id": next_id(repo), **_clean(data), "loans": [], "created": _now()}
    return _save(repo, item)


def update(repo: DataRepo, item: dict, data: dict, retired: bool | None = None) -> dict:
    """Change the fields; ``retired`` True retires the item (it must be back), False takes it back in."""
    item.update(_clean(data, item))
    if retired is True and not item.get("retired"):
        if current_loan(item):
            raise InventoryError(_("Der Gegenstand ist ausgeliehen. Bitte zuerst die Rückgabe erfassen."))
        item["retired"] = dt.date.today().isoformat()
    elif retired is False:
        item.pop("retired", None)
    item["updated"] = _now()
    return _save(repo, item)


def _day(value, default: dt.date | None = None) -> dt.date:
    day = parse_date(value) or default or dt.date.today()
    if day > dt.date.today():
        raise InventoryError(_("Das Datum liegt in der Zukunft"))
    return day


def lend(repo: DataRepo, members, item: dict, member_id: str, since=None, note: str = "") -> dict:
    """Lend the item to a member from ``since`` (default today)."""
    if item.get("retired"):
        raise InventoryError(_("Ein ausgemusterter Gegenstand kann nicht ausgeliehen werden"))
    loan = current_loan(item)
    if loan:
        holder = members.get(loan["member"])
        who = f"{full_name(holder)} ({loan['member']})" if holder else loan["member"]
        raise InventoryError(_("Der Gegenstand ist schon an %(member)s ausgeliehen. Bitte zuerst die Rückgabe erfassen.",
                               member=who))
    m = members.get(member_id)
    if not m:
        raise InventoryError(_("Mitglied nicht gefunden"))
    if m.get("status", "active") not in CURRENT:   # not to applicants, former or deceased members
        raise InventoryError(_("Gegenstände werden nur an aktuelle Mitglieder ausgeliehen"))
    day = _day(since)
    last = max((x["until"] for x in item.get("loans", []) if x.get("until")), default="")
    if day.isoformat() < last:
        raise InventoryError(_("Der Gegenstand war bis %(date)s ausgeliehen; die neue Ausleihe kann erst dann beginnen.",
                               date=last))
    note = (note or "").strip()
    if len(note) > MAX_NOTE:
        raise InventoryError(_("Die Bemerkung ist zu lang"))
    entry = {"member": member_id, "since": day.isoformat()}
    if note:
        entry["note"] = note
    item.setdefault("loans", []).append(entry)
    item["updated"] = _now()
    return _save(repo, item)


def give_back(repo: DataRepo, item: dict, on=None) -> dict:
    """The item is back (on ``on``, default today); the loan stays with its end date."""
    loan = current_loan(item)
    if not loan:
        raise InventoryError(_("Der Gegenstand ist nicht ausgeliehen"))
    day = _day(on)
    if day.isoformat() < loan["since"]:
        raise InventoryError(_("Die Rückgabe kann nicht vor dem Beginn der Ausleihe liegen"))
    loan["until"] = day.isoformat()
    item["updated"] = _now()
    return _save(repo, item)


def lent_to(repo: DataRepo, member_id: str) -> list[dict]:
    """The items the member has now."""
    return [i for i in records(repo) if (loan := current_loan(i)) and loan["member"] == member_id]


def loans_of(repo: DataRepo, member_id: str) -> list[dict]:
    """All loans of the member, current ones first, then newest first: {item, name, category, serial, since, until, note}."""
    out = [{"item": i["id"], "name": i.get("name", ""), "category": i.get("category", ""), "serial": i.get("serial", ""),
            "since": x.get("since", ""), "until": x.get("until", ""), "note": x.get("note", "")}
           for i in records(repo) for x in i.get("loans", []) if member_id and x.get("member") == member_id]
    return sorted(out, key=lambda x: (x["until"] == "", x["until"] or x["since"], x["since"]), reverse=True)


def personal_data(repo: DataRepo, member_id: str) -> list[dict]:
    """The member's loans, for the personal data export (Art. 25 DSG)."""
    return loans_of(repo, member_id)


def ensure_returned(repo: DataRepo, member_id: str, name: str = "") -> None:
    """Refuse while the member still has an item of the association: the current loan is the
    only record of who holds it, and the claim to get it back outlasts the retention period. A lost
    item is given back and then retired."""
    if held := lent_to(repo, member_id):
        raise InventoryError(_("%(name)s hat noch Gegenstände des Vereins: %(items)s. Bitte zuerst die Rückgabe erfassen.",
                               name=name or member_id, items=", ".join(f"{i.get('name', '')} ({i['id']})" for i in held)))


def forget_member(repo: DataRepo, member_id: str) -> None:
    """The member's personal data is deleted (retention period over): their loans go from the
    items' history (the items stay). Only returned loans: refused while the member has an item."""
    ensure_returned(repo, member_id)
    for item in records(repo):
        loans = [x for x in item.get("loans", []) if x.get("member") != member_id]
        if len(loans) != len(item.get("loans", [])):
            item["loans"] = loans
            _save(repo, item)
