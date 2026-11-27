"""Worker loop: queue scheduled jobs when they are due, then run every waiting job.

One worker per data directory (one container per association). A second worker loop on the same
volume refuses to start: at startup a worker puts interrupted (``.running``) jobs back into the
queue, which would take jobs away from a worker that is still running them. ``--once`` runs no
recovery and may be used next to a running worker (claiming a job is atomic).

The loop touches a heartbeat file (in a private per-user directory under the temp directory, not in
the data volume) after each job and each pass; ``zaeme-worker --health`` (the container
healthcheck) fails when it is stale.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import logging
import os
import signal
import stat
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from zaeme.config import Config, load_config
from zaeme.core import datafile, ledger, modules
from zaeme.core.repo import DataRepo, migrate_at_start, settings_scope

from .tasks import HANDLERS

log = logging.getLogger("zaeme.worker")

PUSH_RETRY_EVERY = 900
# a job whose module is not installed (any more) or failed to load waits this long, then is tried
# again: it runs once the module is back, and never ends in failed/
DEFER_UNKNOWN = 3600
# a heartbeat older than this (or ten queue intervals, if longer) means the loop hangs: one job that
# runs longer than five minutes (a git push to a dead server, a huge PDF batch) counts as hanging too
STALE_AFTER = 300


def heartbeat_dir() -> Path:
    """Private to the worker's user (mode 0700): on a shared host another account could otherwise
    pre-create the predictable file in /tmp (the worker would fail to touch it) or keep it fresh
    (hiding a hanging worker from ``--health``)."""
    return Path(tempfile.gettempdir()) / f"zaeme-worker-{os.getuid()}"


def heartbeat_path(cfg: Config) -> Path:
    """Per data directory, in the temp directory: the healthcheck runs in the same container, and a
    write every few seconds doesn't belong in the data volume."""
    key = hashlib.sha256(str(Path(cfg.data_dir).resolve()).encode()).hexdigest()[:12]
    return heartbeat_dir() / f"zaeme-worker-{key}.alive"


def _foreign(d: Path) -> str | None:
    """None when ``d`` is a real directory of this user that nobody else can enter, else why not."""
    st = d.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        return f"{d} ist kein privates Verzeichnis dieses Benutzers"
    return None


_warned: set[str] = set()


def beat(cfg: Config) -> None:
    """A heartbeat that can't be written never stops the worker: ``--health`` then reports it."""
    d = heartbeat_dir()
    try:
        d.mkdir(mode=0o700, exist_ok=True)
        problem = _foreign(d)
        if problem:
            raise PermissionError(problem)
        heartbeat_path(cfg).touch()
    except OSError as exc:
        if str(exc) not in _warned:     # once, not after every job
            _warned.add(str(exc))
            log.warning("Lebenszeichen nicht geschrieben: %s", exc)


def health(cfg: Config, now: float | None = None) -> str | None:
    """None when the loop is alive, else what is wrong (German, like all worker output)."""
    d, path = heartbeat_dir(), heartbeat_path(cfg)
    try:
        problem = _foreign(d)
    except FileNotFoundError:
        problem = None
    except OSError as exc:
        problem = str(exc)
    if problem:
        return f"kein gültiges Lebenszeichen: {problem}"
    if not path.exists():
        return "kein Lebenszeichen des Workers (läuft er?)"
    age = (time.time() if now is None else now) - path.stat().st_mtime
    limit = max(STALE_AFTER, 10 * cfg.worker.interval)
    if age > limit:
        return f"letztes Lebenszeichen vor {age:.0f} s (Grenze {limit:.0f} s)"
    return None


def schedules(cfg: Config, on: set[str] | None = None, repo: DataRepo | None = None) -> dict[str, float]:
    """Job kind -> interval in seconds, without the jobs of modules that are switched off."""
    every = {"housekeeping": cfg.worker.housekeeping_every, "push-retry": PUSH_RETRY_EVERY,
             **modules.schedules(cfg, repo)}   # the modules' own (Module.schedules), None = not here
    return {k: v for k, v in every.items()
            if on is None or k not in modules.JOB_MODULE or modules.JOB_MODULE[k] in on}


class State:
    """When each scheduled job last ran (local, never committed)."""

    def __init__(self, path: Path):
        self.path = path
        self.data = {}
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, ValueError):
            data = None
        if not isinstance(data, dict):
            # a damaged file (disk full, power cut) must not stop every pass: the schedules start
            # over, which only runs each of them once early (they are queued with unique=True)
            log.warning("%s ist unlesbar; die Zeitpläne beginnen neu", path)
            data = {}
        for kind, at in data.items():
            try:
                self.data[kind] = float(at)
            except (TypeError, ValueError):
                pass

    def due(self, kind: str, every: float, now: float) -> bool:
        return now - self.data.get(kind, 0.0) >= every

    def mark(self, kind: str, now: float) -> None:
        self.data[kind] = now
        # atomic, like the job files; per process (a --once run may write next to the loop)
        tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(self.data), encoding="utf-8")
        os.replace(tmp, self.path)


def run_once(repo: DataRepo, cfg: Config, now: float | None = None,
             alive: Callable[[], None] | None = None) -> list[tuple[str, str]]:
    """Queue what is due, run all waiting jobs (calling ``alive`` before each, i.e. after the one
    before). Returns (job id, result or error) pairs."""
    now = time.time() if now is None else now
    state = State(repo.local / "worker.json")
    on = modules.enabled(repo.settings)
    for kind, every in schedules(cfg, on, repo).items():
        if state.due(kind, every, now):
            repo.jobs.enqueue(kind, unique=True)
            state.mark(kind, now)
    results = []
    # one Ledger for the whole pass (a batch of mails parses the ledger once), held only while it runs
    with ledger.shared():
        while (job := repo.jobs.claim(max(now, time.time()))) is not None:
            if alive:
                alive()
            try:
                with settings_scope():   # per job: settings, ledger check and event log read once
                    results.append(_run(repo, cfg, job))
            except Exception:
                # not the handler (its failures are recorded in _run) but around it, e.g. a typo in
                # settings.yaml: the job goes back into the queue instead of staying claimed until
                # the next start, and the loop logs the pass as failed
                _put_back(repo, job)
                raise
    return results


def _put_back(repo: DataRepo, job) -> None:
    try:
        repo.jobs.defer(job, 0)
    except OSError as exc:      # the disk itself: the next start puts it back (recover)
        log.warning("job %s not put back into the queue: %s", job.id, exc)


_deferred: set[str] = set()


def _run(repo: DataRepo, cfg: Config, job) -> tuple[str, str]:
    module = modules.JOB_MODULE.get(job.kind)
    if module and module not in modules.enabled(repo.settings):
        # the board switched the module off after the job was queued: what it asked for is that
        # nothing more happens (e.g. no e-mail goes out), so the job is dropped, not retried.
        # (Missing SMTP configuration is the operator's to fix: those jobs fail and are retried.)
        repo.jobs.complete(job)
        log.info("job %s dropped: module %s is off", job.id, module)
        return job.id, f"dropped: module {module} is off"
    handler = HANDLERS.get(job.kind) or modules.handler(job.kind)
    if handler is None:
        # no module for it: usually one that is uninstalled for now or failed to load. The job
        # stays (its attempts unchanged) and runs once the module is back.
        repo.jobs.defer(job, DEFER_UNKNOWN)
        if job.kind not in _deferred:
            _deferred.add(job.kind)
            log.warning("job kind %s: no module for it (not installed or broken); kept in the queue", job.kind)
        return job.id, f"deferred: no module for {job.kind}"
    try:
        result = handler(repo, job.payload, cfg)
    except Exception as exc:  # noqa: BLE001 - every failure is recorded and retried
        retry = repo.jobs.fail(job, f"{type(exc).__name__}: {exc}")
        log.warning("job %s failed (%s): %s", job.id, "retry" if retry else "gave up", exc)
        return job.id, f"error: {exc}"
    repo.jobs.complete(job)
    log.info("job %s: %s", job.id, result)
    return job.id, result


def wait_for_repo(cfg: Config, stop) -> DataRepo | None:
    """The data directory may still be empty (waiting for provisioning): check again until it exists."""
    announced = False
    while not stop():
        beat(cfg)   # waiting for provisioning is healthy
        if DataRepo.is_data_dir(cfg.data_dir):
            return DataRepo(cfg.data_dir)
        if not announced:
            log.info("data directory %s is not set up yet; waiting", cfg.data_dir)
            announced = True
        time.sleep(cfg.worker.interval)
    return None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="zaeme-worker", description="Zäme background worker")
    p.add_argument("dir", nargs="?", help="data directory (default: data_dir from the configuration)")
    p.add_argument("--once", action="store_true", help="run what is due, then exit")
    p.add_argument("--health", action="store_true",
                   help="exit 0 if the running worker loop is alive (container healthcheck), else 1")
    args = p.parse_args(argv)
    cfg = load_config(data_dir=args.dir)
    modules.activate(cfg)      # the built-in modules and the external ones the operator allows
    if args.health:
        problem = health(cfg)
        if problem:
            print(f"ungesund: {problem}", file=sys.stderr)
            return 1
        return 0
    logging.basicConfig(level=cfg.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    stopping = False

    def stop(*__):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    if args.once:
        if not DataRepo.is_data_dir(cfg.data_dir):
            log.info("data directory %s is not set up yet", cfg.data_dir)
            return 0
        repo = DataRepo(cfg.data_dir)
        migrate_at_start(repo, log)
        run_once(repo, cfg)
        return 0

    repo = wait_for_repo(cfg, lambda: stopping)
    if repo is None:
        return 0
    lock = open(repo.local / "worker.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        log.error("another worker is already running for %s", repo.path)
        return 1
    migrate_at_start(repo, log)
    recovered = repo.jobs.recover()
    if recovered:
        log.info("put %s interrupted jobs back into the queue", recovered)
    log.info("worker started for %s", repo.path)
    failing = None             # the error of the last pass, while passes fail
    while not stopping:
        if failing is None:
            beat(cfg)
        try:
            run_once(repo, cfg, alive=lambda: beat(cfg))
        except Exception as exc:  # noqa: BLE001 - e.g. a typo in settings.yaml: retried every interval
            # the loop stays up (no restart loop of the container) and tries again; no heartbeat
            # while it fails, so --health reports it once the heartbeat is old
            message = f"{type(exc).__name__}: {exc}"
            if message != failing:  # the whole traceback once, not every few seconds
                log.exception("Durchlauf fehlgeschlagen; nächster Versuch in %s s", cfg.worker.interval)
            failing = message
        else:
            if failing is not None:
                log.info("Durchlauf wieder erfolgreich")
            failing = None
            beat(cfg)
        datafile.forget()      # parsed record files: none kept while the worker sleeps
        slept = 0.0
        while slept < cfg.worker.interval and not stopping:
            time.sleep(0.5)
            slept += 0.5
    log.info("worker stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
