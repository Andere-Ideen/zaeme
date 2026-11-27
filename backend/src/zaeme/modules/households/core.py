"""Households: members who live together (a family, a couple) and get one invoice.

One YAML file per household, ``households/H0001.yaml``::

    id: H0001
    name: Familie Beispiel
    contact: M0004
    members:
      - id: M0004
        since: '2026-11-25'
      - id: M0005
        since: '2026-11-25'
        until: '2027-03-01'

The contact member gets the household's invoice. Unlinking a member keeps the link with an
``until`` date (the history stays readable without git); a member is in at most one household at
a time. A membership category with ``household: true`` in ``settings.yaml`` is a fee per household:
the fee run (module ``invoices``) charges it once per household, other categories once per member,
all on one invoice. Only member IDs are stored, like in the event log.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from decimal import Decimal

from ...core.errors import UserError
from ...core.i18n import _
from ...core.repo import DataRepo
from ...core.util import to_money

DIR = "households"
ID = re.compile(r"H\d{4,6}")
MAX_NAME = 100


class HouseholdError(UserError):
    pass


def _today() -> str:
    return dt.date.today().isoformat()


def records(repo: DataRepo) -> list[dict]:
    out = [h for p in repo.data_files(DIR, pattern="H*")
           if ID.fullmatch(p.stem) and isinstance(h := repo.read_data(DIR, p.name, numbers=False), dict) and h]
    return sorted(out, key=lambda h: (h.get("name", "").lower(), h["id"]))


def get(repo: DataRepo, household_id: str) -> dict | None:
    if not household_id or not ID.fullmatch(household_id):
        return None
    h = repo.read_data(DIR, f"{household_id}.yaml", numbers=False)
    return h if isinstance(h, dict) else None


def current(h: dict) -> list[str]:
    """IDs of the members linked now (in the order they were linked)."""
    return [link["id"] for link in h.get("members", []) if not link.get("until")]


def of_member(repo: DataRepo, member_id: str) -> dict | None:
    """The household the member belongs to now, if any."""
    return next((h for h in records(repo) if member_id in current(h)), None)


def next_id(repo: DataRepo) -> str:
    nums = [int(p.stem[1:]) for p in repo.data_files(DIR, pattern="H*") if ID.fullmatch(p.stem)]
    return f"H{(max(nums) + 1) if nums else 1:04d}"


def _name(name: str) -> str:
    name = (name or "").strip()
    if not name:
        raise HouseholdError(_("Der Haushalt braucht einen Namen"))
    if len(name) > MAX_NAME:
        raise HouseholdError(_("Der Name des Haushalts ist zu lang"))
    return name


def _save(repo: DataRepo, h: dict) -> dict:
    repo.write_data(f"{DIR}/{h['id']}.yaml", h)
    return h


def _check_member(repo: DataRepo, members, member_id: str, household_id: str = "") -> None:
    if not members.get(member_id):
        raise HouseholdError(_("Mitglied nicht gefunden"))
    other = of_member(repo, member_id)
    if other and other["id"] != household_id:
        raise HouseholdError(_("%(member)s gehört schon zum Haushalt %(household)s. Bitte dort zuerst lösen.",
                               member=member_id, household=other.get("name", other["id"])))


def create(repo: DataRepo, members, name: str, member_ids: list[str], contact: str = "") -> dict:
    """A new household (inside ``repo.write``). The contact is the first member unless given."""
    ids = list(dict.fromkeys(m.strip() for m in member_ids if m and m.strip()))
    if not ids:
        raise HouseholdError(_("Ein Haushalt braucht mindestens ein Mitglied"))
    for mid in ids:
        _check_member(repo, members, mid)
    contact = contact or ids[0]
    if contact not in ids:
        raise HouseholdError(_("Die Kontaktperson muss zum Haushalt gehören"))
    today = _today()
    h = {"id": next_id(repo), "name": _name(name), "contact": contact,
         "members": [{"id": mid, "since": today} for mid in ids],
         "created": dt.datetime.now().isoformat(timespec="seconds")}
    return _save(repo, h)


def update(repo: DataRepo, h: dict, name: str | None = None, contact: str | None = None) -> dict:
    if name is not None:
        h["name"] = _name(name)
    if contact is not None and contact != h.get("contact"):
        if contact not in current(h):
            raise HouseholdError(_("Die Kontaktperson muss zum Haushalt gehören"))
        h["contact"] = contact
    h["updated"] = dt.datetime.now().isoformat(timespec="seconds")
    return _save(repo, h)


def link(repo: DataRepo, members, h: dict, member_id: str) -> dict:
    """Add a member (a new link entry, also when they were in this household before)."""
    if member_id in current(h):
        raise HouseholdError(_("%(member)s gehört schon zu diesem Haushalt", member=member_id))
    _check_member(repo, members, member_id, h["id"])
    h.setdefault("members", []).append({"id": member_id, "since": _today()})
    if not h.get("contact") or h["contact"] not in current(h):
        h["contact"] = member_id
    h["updated"] = dt.datetime.now().isoformat(timespec="seconds")
    return _save(repo, h)


def unlink(repo: DataRepo, h: dict, member_id: str) -> dict:
    """Take a member out of the household; the link stays with an end date. When the contact
    leaves, the next member becomes the contact (an empty household has none)."""
    links = [x for x in h.get("members", []) if x["id"] == member_id and not x.get("until")]
    if not links:
        raise HouseholdError(_("%(member)s gehört nicht zu diesem Haushalt", member=member_id))
    for x in links:
        x["until"] = _today()
    if h.get("contact") == member_id:
        rest = current(h)
        h["contact"] = rest[0] if rest else ""
    h["updated"] = dt.datetime.now().isoformat(timespec="seconds")
    return _save(repo, h)


def forget_member(repo: DataRepo, member_id: str) -> None:
    """The member's personal data is deleted (retention period over): their links go too, and a
    household without links is removed (its name is personal data as well)."""
    for h in records(repo):
        links = [x for x in h.get("members", []) if x["id"] != member_id]
        if len(links) == len(h.get("members", [])):
            continue
        if not links:
            repo.remove_data(f"{DIR}/{h['id']}.yaml")
            continue
        h["members"] = links
        if h.get("contact") == member_id:
            rest = current(h)
            h["contact"] = rest[0] if rest else ""
        _save(repo, h)


def personal_data(repo: DataRepo, member_id: str) -> list[dict]:
    """The member's household links, for the personal data export (Art. 25 DSG)."""
    out = []
    for h in records(repo):
        for x in h.get("members", []):
            if member_id and x["id"] == member_id:
                out.append({"household": h["id"], "name": h.get("name", ""), "since": x.get("since", ""),
                            "until": x.get("until", ""), "contact": h.get("contact") == member_id and not x.get("until")})
    return out


def household_categories(settings: dict) -> set[str]:
    return {k for k, c in (settings.get("categories") or {}).items() if c.get("household")}


# ---------------------------------------------------------------- fee run

@dataclass
class FeeInvoice:
    """One invoice of a fee run: to ``payer``, covering the members in ``covers``."""
    payer: dict
    amount: Decimal
    covers: list[dict] = field(default_factory=list)
    household: dict | None = None


def plan_fees(current_members: list[dict], categories: dict, chosen: set[str], already: set[str],
              households: list[dict] | None = None) -> tuple[list[FeeInvoice], int]:
    """What a fee run invoices: one invoice per member, or per household when ``households`` are
    given. Returns the invoices and the number of members skipped because they are already
    invoiced in this period (``already``: member IDs).

    In a household, every member of a chosen category with a fee is on the one invoice to the
    contact (or the first such member when the contact is not a current member); a household
    category counts once (its highest fee), other categories once per member. Once a household
    category was invoiced for the period, members who join later in such a category are covered.
    """
    fee = {k: to_money((c or {}).get("fee", 0)) for k, c in categories.items()}
    per_household = {k for k, c in categories.items() if (c or {}).get("household")}
    by_id = {m["id"]: m for m in current_members}
    home: dict[str, dict] = {}
    for h in households or []:
        for mid in current(h):
            if mid in by_id:
                home.setdefault(mid, h)
    billable = [m for m in current_members if m.get("category", "") in chosen and fee.get(m.get("category", ""), 0) > 0]
    out: list[FeeInvoice] = []
    skipped = 0
    groups: dict[str, list[dict]] = {}
    for m in billable:
        h = home.get(m["id"])
        if h is None:
            if m["id"] in already:
                skipped += 1
            else:
                out.append(FeeInvoice(m, fee[m["category"]], [m]))
            continue
        groups.setdefault(h["id"], []).append(m)
    for hid, ms in groups.items():
        h = home[ms[0]["id"]]
        done = [m for m in ms if m["id"] in already]
        household_paid = any(m["category"] in per_household for m in done)
        todo = [m for m in ms if m["id"] not in already and not (household_paid and m["category"] in per_household)]
        skipped += len(ms) - len(todo)
        if not todo:
            continue
        shared = [fee[m["category"]] for m in todo if m["category"] in per_household]
        amount = (max(shared) if shared else Decimal(0)) + sum(
            (fee[m["category"]] for m in todo if m["category"] not in per_household), Decimal(0))
        contact = by_id.get(h.get("contact", ""))
        payer = contact if contact and h.get("contact") in current(h) else todo[0]
        out.append(FeeInvoice(payer, amount, todo, h))
    out.sort(key=lambda i: (i.payer.get("last_name", "").lower(), i.payer.get("first_name", "").lower(), i.payer["id"]))
    return out, skipped
