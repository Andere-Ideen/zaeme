"""Donations (Spenden): who gave how much, and a yearly donation receipt per donor.

A donor is a member (``M0004``) or an external donor (a person or an organisation) stored as
``donors/D0001.yaml`` with name and address, like a member file::

    id: D0001
    first_name: Gertrud
    last_name: Gönner
    organisation: ''
    street: Lindenweg
    house_no: '3'
    postcode: '3000'
    city: Bern
    country: CH
    created: '2026-11-25T10:00:00'

The donations themselves are bookings and nothing else (the ledger is the single source of truth,
as for invoices): *money account / donation income* with ``kind: donation`` and ``donor: <id>``
meta (and ``member: <id>`` for a member, so the booking is in the member's data export). A
wrong donation is corrected by reversing the booking; a reversed donation no longer counts.

The donation receipt (``receipt.py``) lists a donor's donations of one calendar year (the tax
year) with the association's tax exemption text from the settings (``donation_exemption``).
An external donor's address may be deleted once the retention period of the settings
(``member_retention_years``) has passed since the last donation; the bookings stay (Art. 958f OR).
"""

from __future__ import annotations

import datetime as dt
import re
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from ...core import i18n, projects
from ...core.errors import UserError
from ...core.i18n import _
from ...core.ledger import Ledger, LedgerError
from ...core.members import add_months, full_name, valid_email
from ...core.repo import DataRepo
from ...core.util import parse_date, to_money

DIR = "donors"
ID = re.compile(r"D\d{4,6}")
MEMBER_ID = re.compile(r"M\d{4,6}")
KIND = "donation"
FIELDS = ("organisation", "first_name", "last_name", "street", "house_no", "postcode", "city", "country", "email",
          "language", "note")
FIELD_MAX = 200
NOTE_MAX = 2000
TEXT_MAX = 200
MAX_AMOUNT = Decimal("1000000.00")
EXEMPTION_MAX = 2000
SIGNER_MAX = 200


class DonationError(UserError):
    pass


# ---------------------------------------------------------------- donors

def is_member(donor_id: str) -> bool:
    return bool(MEMBER_ID.fullmatch(donor_id or ""))


def donor_name(d: dict | None) -> str:
    """An organisation by its name, a person by first and last name."""
    if not d:
        return ""
    return (d.get("organisation") or "").strip() or full_name(d)


def records(repo: DataRepo) -> list[dict]:
    """The external donors, by name."""
    out = [d for p in repo.data_files(DIR, pattern="D*")
           if ID.fullmatch(p.stem) and isinstance(d := repo.read_data(DIR, p.name, numbers=False), dict)]
    return sorted(out, key=lambda d: (donor_name(d).lower(), d["id"]))


def get(repo: DataRepo, donor_id: str) -> dict | None:
    if not donor_id or not ID.fullmatch(donor_id):
        return None
    d = repo.read_data(DIR, f"{donor_id}.yaml", numbers=False)   # like a member file: no numbers
    return d if isinstance(d, dict) else None


def resolve(repo: DataRepo, members, donor_id: str) -> dict | None:
    """The record of a donor: the member file for ``M…``, the donor file for ``D…``."""
    if is_member(donor_id):
        return members.get(donor_id)
    return get(repo, donor_id)


def next_id(repo: DataRepo) -> str:
    nums = [int(p.stem[1:]) for p in repo.data_files(DIR, pattern="D*") if ID.fullmatch(p.stem)]
    return f"D{(max(nums) + 1) if nums else 1:04d}"


def _clean(data: dict) -> dict:
    out = {}
    for key in FIELDS:
        if key not in data:
            continue
        value = data[key]
        if value is not None and not isinstance(value, str):
            raise DonationError(_("Ungültiger Wert im Feld %(field)s", field=key))
        value = (value or "").strip()
        if len(value) > (NOTE_MAX if key == "note" else FIELD_MAX):
            raise DonationError(_("Feld %(field)s ist zu lang", field=key))
        if key == "email" and value and not valid_email(value):
            raise DonationError(_("Ungültige E-Mail-Adresse"))
        if key == "country" and value:
            value = value.upper()
            if not re.fullmatch(r"[A-Z]{2}", value):
                raise DonationError(_("Land bitte als zweistelligen Code angeben (z.B. CH, DE, FR)"))
        if key == "language":
            value = i18n.normalize(value) or ""
        out[key] = value
    return out


def _check_name(d: dict) -> None:
    if not (d.get("organisation") or d.get("last_name")):
        raise DonationError(_("Bitte einen Nachnamen oder den Namen der Organisation angeben."))


def create(repo: DataRepo, data: dict) -> dict:
    """A new external donor (inside ``repo.write``)."""
    d = {"id": next_id(repo), **{k: "" for k in FIELDS}, "country": "CH", **_clean(data),
         "created": dt.datetime.now().isoformat(timespec="seconds")}
    _check_name(d)
    repo.write_data(f"{DIR}/{d['id']}.yaml", d)
    return d


def update(repo: DataRepo, d: dict, data: dict) -> tuple[dict, list[str]]:
    """Change an external donor's fields; returns the record and the changed field names."""
    new = {**d, **_clean(data)}
    _check_name(new)
    changed = [k for k in FIELDS if new.get(k, "") != d.get(k, "")]
    if changed:
        new["updated"] = dt.datetime.now().isoformat(timespec="seconds")
        repo.write_data(f"{DIR}/{d['id']}.yaml", new)
    return new, changed


def delete_after(ledger: Ledger, settings: dict, donor_id: str) -> dt.date | None:
    """From when on the external donor's data may be deleted: the retention period after the last
    donation (``None``: right away, no donation is booked on the donor)."""
    last = max((x.date for x in donations(ledger, donor=donor_id, reversed_too=True)), default=None)
    if last is None:
        return None
    return add_months(last, 12 * int(settings.get("member_retention_years", 5)))


def delete(repo: DataRepo, ledger: Ledger, settings: dict, d: dict, today: dt.date | None = None) -> None:
    """Delete an external donor's file (inside ``repo.write``); the bookings keep the name."""
    after = delete_after(ledger, settings, d["id"])
    if after and after >= (today or dt.date.today()):
        raise DonationError(_("Die Angaben dürfen erst nach der Aufbewahrungsfrist gelöscht werden, ab %(date)s.",
                              date=f"{after + dt.timedelta(days=1):%d.%m.%Y}"))
    repo.remove_data(f"{DIR}/{d['id']}.yaml")


# ---------------------------------------------------------------- donations (bookings)

@dataclass
class Donation:
    id: str               # the voucher number of the booking
    date: dt.date
    donor: str
    payee: str            # the donor's name as booked
    amount: Decimal
    text: str
    account: str          # the income account
    money: str            # where the money went
    project: str | None
    reversed_by: str | None = None


def from_txn(t) -> Donation:
    """The donation of a ``kind: donation`` booking."""
    credit = next((p for p in t.postings if p.amount < 0), None)
    debit = next((p for p in t.postings if p.amount > 0), None)
    return Donation(t.id, t.date, str(t.meta.get("donor", "")), t.payee or "", t.amount, t.narration,
                    credit.account if credit else "", debit.account if debit else "", t.project, t.reversed_by)


def donations(ledger: Ledger, year: int | None = None, donor: str | None = None,
              reversed_too: bool = False) -> list[Donation]:
    """The donations booked (of one calendar year, of one donor), oldest first; reversed ones only
    with ``reversed_too``."""
    out = []
    for t in ledger.transactions(kind=KIND):
        if t.reversed_by and not reversed_too:
            continue
        if year and t.date.year != year or donor and str(t.meta.get("donor", "")) != donor:
            continue
        out.append(from_txn(t))
    return out


# ---------------------------------------------------------------- supporter status

@dataclass
class Supporter:
    """A donor's supporter status: the highest level reached, what counted, and until when it holds."""
    donor: str
    level: dict
    total: Decimal          # what counted for the level (its window and project)
    until: dt.date          # the last day it holds unless the donor gives again


def levels(settings: dict) -> list[dict]:
    """The supporter levels of the settings, lowest amount first."""
    out = [{"key": str(x.get("key", "")), "label": str(x.get("label", "")), "amount": to_money(x.get("amount") or "0"),
            "months": int(x.get("months") or 12), "project": str(x.get("project") or "")}
           for x in settings.get("supporter_levels") or [] if x.get("key")]
    return sorted(out, key=lambda x: x["amount"])


def _reached(level: dict, xs: list[Donation], today: dt.date) -> tuple[Decimal, dt.date] | None:
    """``(total, until)`` when the donations in the level's window reach its amount, else None.
    ``until``: the last day before the oldest donation needed for the amount leaves the window."""
    since = add_months(today, -level["months"])
    counted = sorted((x for x in xs if since < x.date <= today and (not level["project"] or x.project == level["project"])),
                     key=lambda x: x.date, reverse=True)
    total, run = sum((x.amount for x in counted), Decimal("0")), Decimal("0")
    if total < level["amount"]:
        return None
    for x in counted:
        run += x.amount
        if run >= level["amount"]:
            return total, _last_day(x.date, level["months"])
    return None


def _last_day(day: dt.date, months: int) -> dt.date:
    """The last ``today`` on which a donation of ``day`` is still inside a window of ``months``
    (``add_months(today, -months) < day``; ``add_months`` clamps month ends, so step to the first
    day out and back)."""
    out = add_months(day, months)
    while add_months(out, -months) < day:
        out += dt.timedelta(days=1)
    return out - dt.timedelta(days=1)


def supporter(settings: dict, xs: list[Donation], donor: str, today: dt.date | None = None) -> Supporter | None:
    """The donor's highest supporter level now (``xs``: their donations, reversed ones left out)."""
    today = today or dt.date.today()
    best = None
    for level in levels(settings):
        got = _reached(level, xs, today)
        if got:
            best = Supporter(donor, level, *got)
    return best


def supporters(ledger: Ledger, settings: dict, today: dt.date | None = None) -> list[Supporter]:
    """Every donor with a supporter level now, the highest level first."""
    if not settings.get("supporter_levels"):
        return []
    by: dict[str, list[Donation]] = defaultdict(list)
    for x in donations(ledger):
        if x.donor:
            by[x.donor].append(x)
    out = [s for d, xs in by.items() if (s := supporter(settings, xs, d, today))]
    return sorted(out, key=lambda s: (-s.level["amount"], s.donor))


def years(ledger: Ledger) -> list[int]:
    """Calendar years with donations, newest first, always with the current year."""
    return sorted({t.date.year for t in ledger.transactions(kind=KIND)} | {dt.date.today().year}, reverse=True)


def income_account(ledger: Ledger) -> str | None:
    """Where donations go by default: the account with role ``donations``, else account 3100."""
    for find in (lambda: ledger.account_by_role("donations").name, lambda: ledger.by_number("3100")):
        try:
            return find()
        except LedgerError:
            continue
    return None


def book(ledger: Ledger, settings: dict, donor_id: str, name: str, *, date, amount, money_account: str,
         account: str = "", text: str = "", project: str = "", user: str = "") -> str:
    """Book a donation (inside ``repo.write``); returns the voucher number."""
    if not (is_member(donor_id) or ID.fullmatch(donor_id or "")):
        raise DonationError(_("Bitte eine Spenderin oder einen Spender wählen."))
    day = parse_date(date)
    if not day:
        raise DonationError(_("Datum fehlt"))
    if day > dt.date.today():
        raise DonationError(_("Das Datum der Spende liegt in der Zukunft."))
    value = to_money(amount)
    if value <= 0:
        raise DonationError(_("Betrag muss grösser als 0 sein"))
    if value > MAX_AMOUNT:
        raise DonationError(_("Betrag zu gross"))
    if money_account not in {a.name for a in ledger.money_accounts()}:
        raise LedgerError(_("Bitte ein Geldkonto wählen."))
    acc = ledger.account(account or income_account(ledger) or "")
    if not acc or acc.root != "Income" or acc.closed:
        raise DonationError(_("Bitte ein Ertragskonto für die Spende wählen."))
    text = " ".join((text or "").split()) or _("Spende")
    if len(text) > TEXT_MAX:
        raise DonationError(_("Text zu lang (max. %(n)s Zeichen)", n=TEXT_MAX))
    meta = {"kind": KIND, "donor": donor_id, "user": user}
    if is_member(donor_id):
        meta["member"] = donor_id
    return ledger.book(day, text, [(money_account, value), (acc.name, -value)], payee=name, meta=meta,
                       tags=projects.tags(settings, project))


@dataclass
class DonorYear:
    """A donor's donations of one year: one line of the overview, one donation receipt."""
    donor: str
    record: dict | None             # member or donor file; None once the data was deleted
    year: int
    donations: list[Donation] = field(default_factory=list)
    number: str = ""                # an issued receipt (``archive.py``); empty: a draft
    issued: dt.date | None = None   # the date on an issued receipt

    @property
    def total(self) -> Decimal:
        return sum((x.amount for x in self.donations), Decimal("0.00"))

    @property
    def name(self) -> str:
        return donor_name(self.record) or (self.donations[-1].payee if self.donations else self.donor)


def by_donor(repo: DataRepo, members, ledger: Ledger, year: int, minimum=0,
             donor_ids: list[str] | None = None) -> list[DonorYear]:
    """Per donor the donations of ``year`` whose total reaches ``minimum``, sorted by postcode and
    name (a pile of letters for the post)."""
    grouped: dict[str, list[Donation]] = defaultdict(list)
    for x in donations(ledger, year):
        if donor_ids is None or x.donor in donor_ids:
            grouped[x.donor].append(x)
    floor = to_money(minimum or 0)
    out = [DonorYear(d, resolve(repo, members, d), year, xs) for d, xs in grouped.items()]
    out = [r for r in out if r.total > 0 and r.total >= floor]
    return sorted(out, key=letter_order)


def letter_order(r: DonorYear) -> tuple:
    """Postcode, name, donor: the order of a pile of letters for the post."""
    return str((r.record or {}).get("postcode", "")), r.name.lower(), r.donor


def exemption(settings: dict) -> str:
    return str(settings.get("donation_exemption") or "").strip()


def check_settings(text: str, signer: str) -> tuple[str, str]:
    text, signer = (text or "").strip(), " ".join((signer or "").split())
    if len(text) > EXEMPTION_MAX:
        raise DonationError(_("Text zu lang (max. %(n)s Zeichen)", n=EXEMPTION_MAX))
    if len(signer) > SIGNER_MAX:
        raise DonationError(_("Text zu lang (max. %(n)s Zeichen)", n=SIGNER_MAX))
    return text, signer


def personal_data(ledger: Ledger, member_id: str) -> list[dict]:
    """The member's donations, for the personal data export (Art. 25 DSG)."""
    if not member_id:
        return []
    return [{"id": x.id, "date": x.date.isoformat(), "amount": f"{x.amount:.2f}", "text": x.text,
             "reversed_by": x.reversed_by or ""}
            for x in donations(ledger, donor=member_id, reversed_too=True)]
