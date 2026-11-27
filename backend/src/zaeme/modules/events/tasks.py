"""Worker job of the events module (``events-cleanup``): delete the sign-ups of non-members a
while after the event (DSG; ``event_signup_retention_days`` in the settings). The handler takes the
data repository, the job payload and the instance configuration; raising means "retry later"."""

from __future__ import annotations

from ...core.repo import DataRepo
from . import core as E


def cleanup(repo: DataRepo, payload: dict, cfg=None) -> str:
    if not E.due_for_cleanup(repo):
        return "nothing to do"
    with repo.write("Anmeldungen von Nichtmitgliedern gelöscht [system]"):
        done = E.purge(repo)       # again under the lock: another worker may have been faster
        n = sum(x[1] for x in done)
        repo.pending_message = f"{n} Anmeldungen von Nichtmitgliedern gelöscht ({len(done)} Anlässe) [system]"
    return f"{n} Anmeldungen von Nichtmitgliedern gelöscht"


def cleanup_every(cfg, repo=None) -> float:
    return cfg.worker.housekeeping_every
