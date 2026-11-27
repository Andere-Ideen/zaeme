"""Job handlers. Each takes the data repository, the job payload and the instance configuration;
raising means "retry later". The core jobs are here (``HANDLERS``); a module's jobs are named in
its descriptor (``Module.jobs``) and looked up through the registry (``modules.handler()``)."""

from __future__ import annotations

import logging
import time

from zaeme.core import modules
from zaeme.core.members import Members
from zaeme.core.repo import DataRepo

log = logging.getLogger("zaeme.worker")

IMPORT_MAX_AGE = 7 * 24 * 3600


def push(repo: DataRepo, payload: dict, cfg=None) -> str:
    """Push to the backup remote. A failure raises, so the queue retries with backoff."""
    cfg = repo.settings
    if not (cfg.get("git_remote") and cfg.get("git_auto_push")):
        return "auto-push off"
    return repo.push().strip() or "OK"


def push_retry(repo: DataRepo, payload: dict, cfg=None) -> str:
    cfg = repo.settings
    if cfg.get("git_remote") and cfg.get("git_auto_push") and repo.last_push_error:
        repo.jobs.enqueue("push", unique=True)
        return "push queued"
    return "nothing to do"


def housekeeping(repo: DataRepo, payload: dict, cfg=None) -> str:
    done = []
    members = Members(repo)
    due = [m for m in members.all() if m.get("status") == "resigning"]
    if due:
        with repo.write("Austritte vollzogen [system]"):
            finished = members.finalize_resignations()
        if finished:
            done.append(f"{len(finished)} Austritte vollzogen")
    imports = repo.local / "imports"
    if imports.is_dir():
        now = time.time()
        old = [p for p in imports.iterdir() if now - p.stat().st_mtime > IMPORT_MAX_AGE]
        for p in old:
            p.unlink(missing_ok=True)
        if old:
            done.append(f"{len(old)} alte Uploads entfernt")
    pruned = repo.jobs.cleanup()
    if pruned:
        done.append(f"{pruned} alte Jobs entfernt")
    # each switched-on module's own clean-up, guarded on its own: one failing module doesn't stop the others
    on = modules.enabled(repo.settings, cfg)
    for m, fn in modules.hooks("housekeeping", on):
        try:
            out = fn(repo, cfg)
        except Exception as exc:  # noqa: BLE001
            log.exception("housekeeping des Moduls %s fehlgeschlagen", m.key)
            done.append(f"{m.key}: Fehler {type(exc).__name__}")
            continue
        if out:
            done.append(f"{m.key}: {out}")
    return "; ".join(done) or "nothing to do"


# the core's jobs; the modules' are in their descriptors (zaeme/modules/<key>/module.py, tasks.py)
HANDLERS = {"push": push, "push-retry": push_retry, "housekeeping": housekeeping}
