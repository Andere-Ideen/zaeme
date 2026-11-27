"""Donation receipts as issued: their numbers, the issue log and the PDFs archived as vouchers.

A donation receipt goes to the tax office, so a number must always stand for the same letter.
The board *issues* receipts (``issue()``, permission ``finance.write``); each one becomes an event
``donation-receipt`` in the event log (``core/events.py``, committed with the issue) with its
number, the donor, the tax year, the date on the letter and the vouchers of the donations it lists
(and ``member`` for a member, so it is in the member's data export)::

    {"kind": "donation-receipt", "number": "2026-D0001", "donor": "D0001", "year": 2026,
     "date": "2027-01-15", "donations": ["2026-0014"], "total": "500.00", "batch": "1a2b3c4d",
     "replaces": null, ...}

The worker then renders each PDF once and commits it next to the other vouchers (job
``archive-donation-receipts``, one commit per job)::

    documents/2026/donations/2026-D0001.pdf      the first receipt of donor D0001 for 2026
    documents/2026/donations/2026-D0001-2.pdf    its reissue after a correction

Printing a receipt again gives the archived file; until the worker has run, the same letter is
rendered from the event (the donations it lists, reversed ones too, and its date). A receipt
whose donations no longer match the books (a donation reversed or added after issuing) is
*outdated*. Issuing again gives a new number (``<year>-<donor>-<n>``) and the new event names the
receipt it ``replaces``, which from then on is shown as replaced. When every donation a standing
receipt lists was reversed and none is left for the donor's year, issuing again *withdraws* it: an
event ``donation-receipt-void`` names the number, and the receipt no longer stands (it is not
printed with the others, and the donor's year has no receipt any more)::

    {"kind": "donation-receipt-void", "number": "2026-D0001", "donor": "D0001", "year": 2026,
     "reason": "reversed", ...}

Nothing is changed or deleted: the old PDF stays as it went out (Art. 957a and 958f OR). A donor
without an issued receipt gets a draft, marked as such and without a number.

Like the archived invoices, an archived receipt has the address and the settings' texts of the
day the worker rendered it (normally a few seconds after issuing).
"""

from __future__ import annotations

import datetime as dt
import re
import secrets
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ...core import events
from ...core.i18n import _
from ...core.ledger import Ledger
from ...core.repo import DataRepo
from . import core as D
from . import receipt

JOB = "archive-donation-receipts"
EVENT = "donation-receipt"
VOID = "donation-receipt-void"
NUMBER = re.compile(r"(\d{4})-([MD]\d{4,6})(?:-(\d{1,4}))?")


@dataclass
class Issued:
    """One issued receipt, from its event."""
    number: str
    donor: str
    year: int
    date: dt.date
    donations: list[str]          # voucher numbers of the donation bookings, as issued
    total: Decimal
    batch: str = ""
    replaces: str | None = None
    user: str = ""
    replaced_by: str | None = None   # derived: the receipt issued in its place
    outdated: bool = False           # derived: the books no longer match (see ``mark()``)
    voided: bool = False             # derived: withdrawn, its donations were all reversed (``VOID``)

    @property
    def standing(self) -> bool:
        """Still the receipt of the donor's year: neither replaced nor withdrawn."""
        return not self.replaced_by and not self.voided


def path(number: str) -> str:
    """``2026-D0001-2`` -> ``documents/2026/donations/2026-D0001-2.pdf`` (the tax year)."""
    return f"documents/{number[:4] if number[:4].isdigit() else 'other'}/donations/{number}.pdf"


def original(repo: DataRepo, number: str) -> Path | None:
    p = repo.file(path(number))
    return p if p.is_file() else None


def number_for(year: int, donor: str, n: int) -> str:
    """The n-th receipt of a donor for a year: ``2026-D0001``, then ``2026-D0001-2`` …

    The first one keeps the number the receipts had before they were issued and archived."""
    return f"{year}-{donor}" if n <= 1 else f"{year}-{donor}-{n}"


def _parse(e: dict) -> Issued | None:
    try:
        number, donor, year = str(e["number"]), str(e["donor"]), int(e["year"])
        if not NUMBER.fullmatch(number):
            return None
        return Issued(number, donor, year, dt.date.fromisoformat(str(e["date"])), [str(x) for x in e.get("donations") or []],
                      Decimal(str(e.get("total") or "0")), str(e.get("batch") or ""), e.get("replaces") or None,
                      str(e.get("user") or ""))
    except (KeyError, TypeError, ValueError, InvalidOperation):   # a hand-edited line must not break the page
        return None


def log(repo: DataRepo, year: int | None = None, donor: str | None = None) -> list[Issued]:
    """The issued receipts (of a year, of a donor), oldest first, with ``replaced_by`` and
    ``voided`` filled in."""
    out = [r for e in events.query(repo, EVENT) if (r := _parse(e))]
    by_number = {r.number: r for r in out}
    for r in out:
        if r.replaces in by_number:
            by_number[r.replaces].replaced_by = r.number
    for e in events.query(repo, VOID):
        if (r := by_number.get(str(e.get("number")))) is not None:
            r.voided = True
    return [r for r in out if (year is None or r.year == year) and (donor is None or r.donor == donor)]


def current(receipts: list[Issued], year: int, donor: str) -> Issued | None:
    """The receipt that stands for the donor's year: the last one issued, not replaced and not withdrawn."""
    return next((r for r in reversed(receipts) if r.year == year and r.donor == donor and r.standing), None)


def counted(ledger: Ledger, year: int | None = None) -> dict[tuple[int, str], set[str]]:
    """The vouchers of the donations that count today, per (year, donor)."""
    out: dict[tuple[int, str], set[str]] = {}
    for x in D.donations(ledger, year):
        out.setdefault((x.date.year, x.donor), set()).add(x.id)
    return out


def mark(ledger: Ledger, receipts: list[Issued]) -> list[Issued]:
    """Set ``outdated`` on the receipts still standing whose donations no longer match the books."""
    books = counted(ledger)
    for r in receipts:
        r.outdated = r.standing and set(r.donations) != books.get((r.year, r.donor), set())
    return receipts


def issue(repo: DataRepo, ledger: Ledger, members, year: int, *, donor_ids: list[str] | None = None, minimum=0,
          day: dt.date | None = None, user: str = "") -> list[Issued]:
    """Issue the receipts of ``year`` (all donors whose total reaches ``minimum``, or the given ones)
    that have none yet or whose receipt is outdated; a receipt still matching the books is kept.
    A donor with no donation left is not visited: ``withdraw()`` handles those receipts.
    Call inside ``repo.write``; then ``queue()`` the new numbers for the worker."""
    today = dt.date.today()
    day = day or today
    if day > today:
        raise D.DonationError(_("Das Datum der Bestätigung liegt in der Zukunft."))
    if day < dt.date(year, 1, 1):
        raise D.DonationError(_("Die Bestätigung kann nicht vor dem Spendenjahr datiert sein."))
    receipts = log(repo, year)
    # numbers already used, also by a hand-edited line that no longer parses: never given twice
    taken = {str(e.get("number")) for e in events.query(repo, EVENT)}
    batch = secrets.token_hex(4)
    new = []
    for item in D.by_donor(repo, members, ledger, year, minimum=minimum, donor_ids=donor_ids):
        ids = [x.id for x in item.donations]
        old = current(receipts, year, item.donor)
        if old and set(old.donations) == set(ids):
            continue
        n = 1 + sum(1 for r in receipts if r.donor == item.donor)
        while number_for(year, item.donor, n) in taken or original(repo, number_for(year, item.donor, n)):
            n += 1
        taken.add(number_for(year, item.donor, n))
        e = events.append(repo, EVENT, user=user, number=number_for(year, item.donor, n), donor=item.donor,
                          member=item.donor if D.is_member(item.donor) else None, year=year, date=day.isoformat(),
                          donations=ids, total=f"{item.total:.2f}", batch=batch, replaces=old.number if old else None)
        r = _parse(e)
        if old:
            old.replaced_by = r.number
        receipts.append(r)
        new.append(r)
    return new


def withdraw(repo: DataRepo, ledger: Ledger, year: int, *, donor_ids: list[str] | None = None,
             user: str = "") -> list[Issued]:
    """Withdraw the standing receipts of ``year`` (of all donors, or the given ones) whose donor has
    no donation left in the books for it (all reversed): one ``VOID`` event each, the archived PDF
    stays. A total below the minimum of a run is no reason: that receipt stays (outdated) until a
    run with a lower minimum. Call inside ``repo.write``, with ``issue()``."""
    books = counted(ledger, year)
    out = []
    for r in log(repo, year):
        if not r.standing or (donor_ids is not None and r.donor not in donor_ids):
            continue
        if books.get((year, r.donor)):
            continue
        events.append(repo, VOID, user=user, number=r.number, donor=r.donor,
                      member=r.donor if D.is_member(r.donor) else None, year=year, reason="reversed")
        r.voided, r.outdated = True, False
        out.append(r)
    return out


def find(repo: DataRepo, number: str) -> Issued | None:
    return next((r for r in log(repo) if r.number == number), None) if NUMBER.fullmatch(number or "") else None


def items(repo: DataRepo, ledger: Ledger, members, receipts: list[Issued]) -> list[D.DonorYear]:
    """The receipts as issued, to render: their donations (reversed ones too), number and date."""
    txns = {t.id: t for t in ledger.transactions(kind=D.KIND)}
    return [D.DonorYear(r.donor, D.resolve(repo, members, r.donor), r.year,
                        [D.from_txn(txns[i]) for i in r.donations if i in txns], number=r.number, issued=r.date)
            for r in receipts]


def render(repo: DataRepo, ledger: Ledger, members, receipts: list[Issued], cover: bool = False) -> bytes:
    """Issued receipts in one PDF, sorted for the post."""
    return receipt.render(repo.settings, sorted(items(repo, ledger, members, receipts), key=D.letter_order), cover=cover,
                          empty=_("Noch keine Bestätigungen ausgestellt."))


def pdf_of(repo: DataRepo, ledger: Ledger, members, r: Issued) -> bytes:
    """One issued receipt: the archived file, or (until the worker has run) the same letter rendered."""
    p = original(repo, r.number)
    return p.read_bytes() if p else render(repo, ledger, members, [r])


def queue(repo: DataRepo, numbers: list[str], delay: float = 0) -> str | None:
    return repo.jobs.enqueue(JOB, {"numbers": list(numbers)}, delay=delay) if numbers else None


def missing(repo: DataRepo) -> list[Issued]:
    """Issued receipts without an archived PDF (also those of a job dropped while the module was off)."""
    return [r for r in log(repo) if not original(repo, r.number)]


def render_each(repo: DataRepo, ledger: Ledger, members, receipts: list[Issued]) -> dict[str, bytes]:
    """One PDF per receipt, by number, for ``archive(rendered=…)`` (the worker renders before the lock)."""
    return {item.number: receipt.render(repo.settings, [item]) for item in items(repo, ledger, members, receipts)}


def archive(repo: DataRepo, ledger: Ledger, members, receipts: list[Issued],
            rendered: dict[str, bytes] | None = None) -> list[str]:
    """Render (or take from ``rendered``) and store one PDF per receipt. Call inside ``repo.write``;
    an archived file is never replaced."""
    written = []
    for item in items(repo, ledger, members, receipts):
        target = repo.file(path(item.number))
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((rendered or {}).get(item.number) or receipt.render(repo.settings, [item]))
        written.append(item.number)
    return written
