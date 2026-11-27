"""Worker job of the invoices module (``archive-invoices``). The handler takes the data repository,
the job payload and the instance configuration; raising means "retry later"."""

from __future__ import annotations

from ...core.ledger import Ledger
from ...core.repo import DataRepo
from . import archive

ARCHIVE_WAIT = 6 * 3600  # seconds: try again while the QR settings are incomplete


def archive_invoices(repo: DataRepo, payload: dict, cfg=None) -> str:
    """Store the PDFs of new invoices and reminders as sent (one commit per job). Archived ones are kept."""
    ledger = Ledger.of(repo)   # one per worker pass
    invoices = archive.missing(repo, ledger, payload.get("numbers") or [])
    sent = archive.missing_reminders(repo, payload.get("reminders") or [])
    if not invoices and not sent:
        return "nothing to do"
    if not archive.ready(repo):
        archive.queue(repo, [i.number for i in invoices], sent, delay=ARCHIVE_WAIT)
        return "QR-Einstellungen unvollständig, später erneut"
    # rendered before the write lock: a batch of a thousand PDFs must not block the API for minutes
    ahead = repo.ahead(lambda: archive.render(repo, ledger, invoices, sent))
    with repo.write(f"PDFs archiviert: {len(invoices)} Rechnungen, {len(sent)} Mahnungen [system]"):
        rendered = ahead.result()   # None when something was written meanwhile: rendered again here
        done = archive.archive(repo, ledger, invoices, rendered=rendered)
        done_rem = archive.archive_reminders(repo, ledger, sent, rendered=rendered)
    return f"{len(done)} Rechnungs-PDFs, {len(done_rem)} Mahnungs-PDFs archiviert"

