"""Worker job of the donations module (``archive-donation-receipts``). The handler takes the data
repository, the job payload and the instance configuration; raising means "retry later"."""

from __future__ import annotations

from ...core.ledger import Ledger
from ...core.members import Members
from ...core.repo import DataRepo
from . import archive


def archive_receipts(repo: DataRepo, payload: dict, cfg=None) -> str:
    """Store the PDF of every issued donation receipt that has none yet (one commit per job).

    All missing ones, not only the numbers of the payload: a job dropped while the module was off
    is made up for by the next one. Archived files are kept."""
    todo = archive.missing(repo)
    if not todo:
        return "nothing to do"
    ledger, members = Ledger.of(repo), Members(repo)   # the Ledger of the worker pass
    # rendered before the write lock, so the API can write meanwhile
    ahead = repo.ahead(lambda: archive.render_each(repo, ledger, members, todo))
    with repo.write("Spendenbestätigungen archiviert [system]"):
        todo = archive.missing(repo)   # again under the lock: another worker may have been faster
        done = archive.archive(repo, ledger, members, todo, rendered=ahead.result())
        repo.pending_message = f"{len(done)} Spendenbestätigungen archiviert [system]"
    return f"{len(done)} Spendenbestätigungen archiviert"

