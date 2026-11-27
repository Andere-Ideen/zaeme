"""Archived invoice and reminder PDFs: the letters as they went out, kept as vouchers for the auditors.

Art. 957a OR asks for vouchers and Art. 958f OR keeps them for ten years. Zäme can always reproduce
an invoice from the books, but the auditors (and the treasurer, when a member disputes an invoice)
should see the document that went out. So every new invoice and every reminder gets its PDF stored
and committed next to the receipts::

    documents/<year>/invoices/R2026-0001.pdf
    documents/<year>/reminders/R2026-0001-2.pdf     (invoice, reminder level; year of the reminder)

Rendering takes about 0.1 s per letter, too slow for a fee run of a few hundred invoices inside a
request, so the API queues an ``archive-invoices`` job and the worker renders and commits them
(one commit per job). The letter shows the invoice *as issued*: the original amount, without later
payments or reminder fees, even if those were booked before the worker ran. A reminder letter shows
the invoice as on the reminder date (fees and payments booked until then). While the QR settings
are incomplete (no valid IBAN or creditor address) the worker waits, so the voucher is not missing
the payment part the members will get. An archived file is never overwritten; it is a voucher like
any other (corrections are new bookings, not new PDFs).

Letters from before this feature can be archived later (``zaeme archive-invoices``); those PDFs
carry a note on top saying when they were produced, because they use the data of that day.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from ...core import i18n, pdf, qr
from ...core.i18n import _
from ...core.ledger import ZERO, Invoice, Ledger
from ...core.members import Members
from ...core.repo import DataRepo
from ..reminders import core as reminders

JOB = "archive-invoices"


def path(number: str) -> str:
    """``R2026-0001`` -> ``documents/2026/invoices/R2026-0001.pdf``."""
    year = number[1:5] if number[1:5].isdigit() else "other"
    return f"documents/{year}/invoices/{number}.pdf"


def original(repo: DataRepo, number: str) -> Path | None:
    p = repo.file(path(number))
    return p if p.is_file() else None


def ready(repo: DataRepo) -> bool:
    """Archive only once the QR payment part can be drawn."""
    return qr.ready(repo.settings)


def later_note(repo: DataRepo, day) -> str:
    """Marks a PDF archived after the fact (in the association's language)."""
    from ...core.util import fmt_date

    with i18n.using(repo.settings.get("language")):
        return _("Nachträglich archiviert am %(date)s, mit den Adressen und Einstellungen von diesem Tag",
                 date=fmt_date(day))


def reminder_path(number: str, level, day: str) -> str:
    """Invoice ``R2026-0001``, level 2, sent ``2027-01-10`` -> ``documents/2027/reminders/R2026-0001-2.pdf``."""
    year = day[:4] if day[:4].isdigit() else "other"
    return f"documents/{year}/reminders/{number}-{int(level)}.pdf"


def reminder_original(repo: DataRepo, event: dict) -> Path | None:
    p = repo.file(reminder_path(event["invoice"], event["level"], event["date"]))
    return p if p.is_file() else None


def queue(repo: DataRepo, numbers: list[str] = (), reminder_events: list[dict] = (), delay: float = 0) -> str | None:
    """Queue the PDFs of new invoices (numbers) and new reminders (events) for the worker."""
    payload = {}
    if numbers:
        payload["numbers"] = list(numbers)
    if reminder_events:
        payload["reminders"] = [e["id"] for e in reminder_events]
    return repo.jobs.enqueue(JOB, payload, delay=delay) if payload else None


def as_issued(inv: Invoice) -> Invoice:
    """The invoice before any payment, reminder fee or reversal."""
    return dataclasses.replace(inv, amount=inv.amount - sum((c.amount for c in inv.charges), ZERO), paid=ZERO,
                               cancelled=False, payments=[], charges=[])


def missing(repo: DataRepo, ledger: Ledger, numbers: list[str] | None = None) -> list[Invoice]:
    """Invoices (all, or the given numbers) that have no archived PDF yet."""
    wanted = set(numbers) if numbers is not None else None
    return [i for i in ledger.invoices()
            if (wanted is None or i.number in wanted) and not original(repo, i.number)]


def missing_reminders(repo: DataRepo, ids: list[str] | None = None) -> list[dict]:
    """Reminder events (all, or the given event ids) whose letter is not archived yet."""
    wanted = set(ids) if ids is not None else None
    return [e for e in reminders.history(repo)
            if (wanted is None or e["id"] in wanted) and not reminder_original(repo, e)]


def _reminder_pdf(repo: DataRepo, ledger: Ledger, members: dict, e: dict, note: str) -> bytes | None:
    letters = reminders.letters(repo, ledger, members, [e], as_sent=True)
    return pdf.render(repo.settings, [dataclasses.replace(letters[0], note=note)]) if letters else None


def _invoice_pdf(repo: DataRepo, members: dict, inv: Invoice, note: str) -> bytes:
    return pdf.render(repo.settings, [pdf.Letter(invoice=as_issued(inv), member=members.get(inv.member_id), note=note)])


def render(repo: DataRepo, ledger: Ledger, invoices: list[Invoice], sent: list[dict], note: str = "") -> dict[str, bytes]:
    """The PDFs of ``archive()`` and ``archive_reminders()``, by target path, rendered ahead (the
    worker does this before taking the write lock, so the API is not blocked while PDFs render)."""
    members = Members(repo).some([i.member_id for i in invoices])
    members.update(reminders.members_of(repo, ledger, sent))
    out = {path(inv.number): _invoice_pdf(repo, members, inv, note) for inv in invoices}
    for e in sent:
        data = _reminder_pdf(repo, ledger, members, e, note)
        if data is not None:
            out[reminder_path(e["invoice"], e["level"], e["date"])] = data
    return out


def archive_reminders(repo: DataRepo, ledger: Ledger, sent: list[dict], note: str = "",
                      rendered: dict[str, bytes] | None = None) -> list[str]:
    """Render (or take from ``rendered``) and store one PDF per reminder, as on its date. Call inside
    ``repo.write``."""
    rendered = rendered or {}
    todo = [e for e in sent if reminder_path(e["invoice"], e["level"], e["date"]) not in rendered]
    members = reminders.members_of(repo, ledger, todo)
    written = []
    for e in sent:
        rel = reminder_path(e["invoice"], e["level"], e["date"])
        target = repo.file(rel)
        if target.exists():
            continue
        data = rendered.get(rel) or _reminder_pdf(repo, ledger, members, e, note)
        if data is None:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        written.append(f"{e['invoice']}-{e['level']}")
    return written


def archive(repo: DataRepo, ledger: Ledger, invoices: list[Invoice], note: str = "",
            rendered: dict[str, bytes] | None = None) -> list[str]:
    """Render (or take from ``rendered``) and store one PDF per invoice. Call inside ``repo.write``;
    existing files are kept."""
    rendered = rendered or {}
    members = Members(repo).some([i.member_id for i in invoices if path(i.number) not in rendered])
    written = []
    for inv in invoices:
        target = repo.file(path(inv.number))
        if target.exists():
            continue
        data = rendered.get(path(inv.number)) or _invoice_pdf(repo, members, inv, note)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        written.append(inv.number)
    return written
