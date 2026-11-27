"""Event log: things that happened but are not bookings (reminders sent, mails delivered, applications).

One JSON object per line in ``log/<year>.jsonl`` inside the data repository, so events are
versioned and part of the audit trail like everything else. Events refer to members by ID only;
names and addresses stay in ``members/``. Append-only: an event is never changed or removed, a
correction is a new event.

Writing must happen inside ``repo.write(...)`` so the event lands in the same commit as the change
it belongs to (e.g. a reminder and its fee booking).

Inside one API request or worker job (``settings_scope()``) the log is parsed once; ``query()`` and
``find()`` filter that parse. ``append()`` and ``repo.write()`` drop it.
"""

from __future__ import annotations

import datetime as dt
import json
import secrets
from pathlib import Path

from .repo import DataRepo, scoped

LOG_DIR = "log"


def _path(repo: DataRepo, year: int) -> Path:
    return repo.path / LOG_DIR / f"{year}.jsonl"


def append(repo: DataRepo, kind: str, user: str = "", **data) -> dict:
    """Add one event and return it (with ``id``, ``ts``, ``kind``, ``user``)."""
    now = dt.datetime.now().astimezone()
    event = {"id": secrets.token_hex(6), "ts": now.isoformat(timespec="seconds"), "kind": kind, "user": user}
    event.update({k: v for k, v in data.items() if v is not None})
    path = _path(repo, now.year)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False, sort_keys=True, default=str) + "\n")
    repo.forget("events")
    return event


def _parse(repo: DataRepo) -> list[dict]:
    """Every event of every year, oldest first (a stable sort: same time, file order)."""
    folder = repo.path / LOG_DIR
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.jsonl")):
        with path.open(encoding="utf-8") as fh:   # line by line: the file is not held twice in memory
            for line in fh:
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except ValueError:  # a hand-edited, broken line must not break the app
                    continue
                if isinstance(event, dict):
                    out.append(event)
    return sorted(out, key=lambda e: str(e.get("ts", "")))


def _all(repo: DataRepo) -> list[dict]:
    """The parsed log, once per request or job (``settings_scope``); outside one, read each time."""
    scope = scoped()
    if scope is None:
        return _parse(repo)
    key = ("events", repo.path)
    if key not in scope:
        scope[key] = _parse(repo)
    return scope[key]


def query(repo: DataRepo, kind: str | None = None, **filters) -> list[dict]:
    """All matching events, oldest first. Filters compare fields for equality. Each event is a copy
    (safe to change)."""
    return [dict(e) for e in _all(repo)
            if (not kind or e.get("kind") == kind) and all(e.get(k) == v for k, v in filters.items())]


def find(repo: DataRepo, event_id: str, kind: str | None = None) -> dict | None:
    """The event with this id (and kind), or None."""
    return next((dict(e) for e in _all(repo) if e.get("id") == event_id and (not kind or e.get("kind") == kind)),
                None)
