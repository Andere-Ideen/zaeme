"""A small job queue in plain files, shared by the API and the worker.

Jobs live in the data directory's local folder (``.zaeme/jobs/``), which is never committed::

    queue/<time>-<kind>-<id>.json      waiting (``not_before`` may delay it)
    queue/<time>-<kind>-<id>.running   claimed by a worker
    done/…  failed/…                   finished; cleaned up by housekeeping

Claiming is an atomic ``rename``, so several worker processes on the same volume never run a
job twice. No Redis or database: one association produces a handful of jobs a day.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path

MAX_ATTEMPTS = 6
BACKOFF = 30          # seconds; doubles with every failed attempt
MAX_BACKOFF = 3600
# a waiting job's file name: ``<time>-<kind>-<8 hex>.json`` (the job id plus ``.json``)
QUEUED = re.compile(r"\d+-(.+)-[0-9a-f]{8}\.json")


@dataclass
class Job:
    id: str
    kind: str
    payload: dict = field(default_factory=dict)
    created: str = ""
    attempts: int = 0
    not_before: float = 0.0
    error: str = ""
    path: Path | None = None

    def as_dict(self) -> dict:
        return {"id": self.id, "kind": self.kind, "payload": self.payload, "created": self.created,
                "attempts": self.attempts, "not_before": self.not_before, "error": self.error}


class JobQueue:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.queue, self.done_dir, self.failed_dir = self.root / "queue", self.root / "done", self.root / "failed"
        for d in (self.queue, self.done_dir, self.failed_dir):
            d.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ producing
    def enqueue(self, kind: str, payload: dict | None = None, *, unique: bool = False, delay: float = 0) -> str | None:
        """Add a job. With ``unique``, nothing is added while a job of that kind is still waiting."""
        if unique and self.waiting(kind):
            return None
        now = time.time()
        job = Job(f"{int(now * 1000):013d}-{kind}-{secrets.token_hex(4)}", kind, payload or {},
                  dt.datetime.now().isoformat(timespec="seconds"), 0, now + delay)
        self._write(self.queue / f"{job.id}.json", job)
        return job.id

    # ------------------------------------------------------------ consuming
    def claim(self, now: float | None = None) -> Job | None:
        now = time.time() if now is None else now
        for path in sorted(self.queue.glob("*.json")):
            try:
                job = self._read(path)
            except (OSError, ValueError):
                continue
            if job.not_before > now:
                continue
            running = path.with_suffix(".running")
            try:
                os.rename(path, running)   # atomic: only one worker wins
            except FileNotFoundError:
                continue
            job.path = running
            return job
        return None

    def complete(self, job: Job) -> None:
        self._finish(job, self.done_dir)

    def fail(self, job: Job, error: str) -> bool:
        """Record a failure. Returns True when the job will be retried."""
        job.attempts += 1
        job.error = error[:2000]
        if job.attempts < MAX_ATTEMPTS:
            job.not_before = time.time() + min(MAX_BACKOFF, BACKOFF * 2 ** (job.attempts - 1))
            self._write(self.queue / f"{job.id}.json", job)
            if job.path:
                job.path.unlink(missing_ok=True)
            return True
        self._finish(job, self.failed_dir)
        return False

    def defer(self, job: Job, seconds: float) -> None:
        """Put a claimed job back to wait ``seconds``, its attempts unchanged (a job whose module is
        not installed now: it must neither fail nor be claimed again at once, in a loop)."""
        job.not_before = time.time() + seconds
        self._write(self.queue / f"{job.id}.json", job)
        if job.path:
            job.path.unlink(missing_ok=True)

    def recover(self) -> int:
        """Put jobs back that a crashed worker had claimed (call once at worker start)."""
        n = 0
        for path in self.queue.glob("*.running"):
            os.rename(path, path.with_suffix(".json"))
            n += 1
        return n

    # ------------------------------------------------------------ reading
    def pending(self, include_running: bool = True) -> list[Job]:
        out = []
        patterns = ("*.json", "*.running") if include_running else ("*.json",)
        for pattern in patterns:
            for path in self.queue.glob(pattern):
                try:
                    out.append(self._read(path))
                except (OSError, ValueError):
                    pass
        return sorted(out, key=lambda j: j.id)

    def waiting(self, kind: str) -> bool:
        """Is a job of this kind waiting (not running)? From the file names alone: the kind is part of
        the job id, so no job file is opened (a thousand queued mails made every check slow)."""
        with os.scandir(self.queue) as it:
            return any((m := QUEUED.fullmatch(e.name)) and m.group(1) == kind for e in it)

    def failed(self, limit: int = 20) -> list[Job]:
        """The newest failed jobs; a damaged file is left out (like in ``pending``), never an error
        on the admin pages."""
        out = []
        for path in sorted(self.failed_dir.glob("*.json"), reverse=True):
            if len(out) >= limit:
                break
            try:
                out.append(self._read(path))
            except (OSError, ValueError):
                pass
        return out

    def cleanup(self, max_age_days: int = 30) -> int:
        cutoff = time.time() - max_age_days * 86400
        n = 0
        for d in (self.done_dir, self.failed_dir):
            for path in d.glob("*.json"):
                if path.stat().st_mtime < cutoff:
                    path.unlink(missing_ok=True)
                    n += 1
        return n

    # ------------------------------------------------------------ files
    def _finish(self, job: Job, target: Path) -> None:
        self._write(target / f"{job.id}.json", job)
        if job.path:
            job.path.unlink(missing_ok=True)

    @staticmethod
    def _read(path: Path) -> Job:
        """A job file; ValueError for anything that is not one (also valid JSON of another shape)."""
        raw = json.loads(path.read_text(encoding="utf-8"))
        try:
            return Job(raw["id"], raw["kind"], raw.get("payload") or {}, raw.get("created", ""),
                       int(raw.get("attempts", 0)), float(raw.get("not_before", 0)), raw.get("error", ""), path)
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"{path.name}: keine Auftragsdatei ({exc!r})") from exc

    @staticmethod
    def _write(path: Path, job: Job) -> None:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(job.as_dict(), ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
