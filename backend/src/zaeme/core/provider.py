"""Provider interface: Zäme states what it wants, a provider carries it out.

Zäme hands the *desired state* of its groups, members' accounts, list addresses, address books and
calendars to a provider (docs/ARCHITECTURE.md). The state is complete every time, so
a sync is idempotent and can always be repeated in full.

Providers (the effective one is :func:`kind`):

* ``none`` (default): nothing is synced.
* ``files`` (instance configuration ``provider.kind: files``): writes the desired state into a
  folder (``provider.path``, default ``<data_dir>/.zaeme/provider/``): ``state.json``, one
  ``address-books/<key>.vcf`` per address book and one ``calendars/<key>.ics`` per calendar. To
  see what a server would get, or for a script of the operator's that applies it.
* ``dav``: a CalDAV/CardDAV server is connected (``core/dav.py``): by an administrator on the page
  *Kalender und Adressbücher*, or by whoever runs the instance (``ZAEME_DAV__*``, or the hosting
  contract's ``PUT /api/instance/dav``). Zäme is a plain client of any standard server; it never
  needs admin rights there.

The worker job ``provider-sync`` (module ``addressbooks``, ``modules/addressbooks/tasks.py``)
builds the state and calls :func:`run`. A sync is asked for after every change made through the
API (debounced) and on a schedule; :func:`run` skips the provider when nothing changed since the
last successful sync, except for a full sync once a day.

The state (``FORMAT`` 1, keys may be added)::

    {"format": 1,
     "association": {"name": "...", "domain": "verein.example.ch"},
     "members":  [{"id": "M0001", "name": "...", "email": "..."}],   # only those an account or a list needs
     "accounts": [{"member_id": "M0001", "login": "anna"}],
     "groups":   [{"key", "name", "automatic", "members", "leaders", "list_address", "list_members"}],
     "address_books": [{"key", "name", "readers", "count", "vcf", "cards": [{"uid", "vcf"}]}],
     "calendars": [{"key", "name", "readers", "count", "ics", "events": [{"uid", "ics"}]}]}
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Callable, Protocol

from . import dav
from .repo import _tmp_name

FORMAT = 1
JOB = "provider-sync"
RECORD = "provider-sync.json"      # in .zaeme/: when the last sync ran, its result and the state's hash
DEBOUNCE = 30                      # seconds after a change: several quick changes make one sync
FULL_EVERY = 24 * 3600             # a full sync (even when nothing changed) at least once a day
KINDS = ("none", "files", "dav")


class ProviderError(Exception):
    """The provider could not do its work (configuration, server). The job is retried later."""


class Provider(Protocol):
    """What a provider must do. ``sync`` makes the server match ``state`` (idempotent) and returns a
    short summary for the worker log; ``status`` describes the provider for the board."""

    kind: str

    def sync(self, state: dict) -> str: ...

    def status(self) -> dict[str, str]: ...


class NoProvider:
    kind = "none"

    def sync(self, state: dict) -> str:
        return "kein Provider eingerichtet"

    def status(self) -> dict[str, str]:
        return {}


def safe_name(key: str) -> str:
    """A file name for an address book key (category keys may hold letters like ö, never a path)."""
    return re.sub(r"[^\w-]", "_", key).strip("._") or "_"


class FilesProvider:
    """Writes the desired state into a folder: ``state.json`` plus one vCard file per address book
    and one iCalendar file per calendar. Files of books and calendars that are no longer wanted are
    removed; nothing else in the folder is."""

    kind = "files"

    def __init__(self, path: Path):
        self.path = Path(path)

    def sync(self, state: dict) -> str:
        self.path.mkdir(mode=0o700, parents=True, exist_ok=True)   # first: mkdir(parents) ignores the mode
        books = self._files(state.get("address_books", []), "address-books", ".vcf", "vcf", "cards")
        calendars = self._files(state.get("calendars", []), "calendars", ".ics", "ics", "events")
        out = {**state, "address_books": books}
        if "calendars" in state:
            out["calendars"] = calendars
        _atomic(self.path / "state.json", json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        return (f"{len(state.get('groups', []))} Gruppen, {len(state.get('accounts', []))} Konten, "
                f"{len(books)} Adressbücher, {len(calendars)} Kalender nach {self.path} geschrieben")

    def _files(self, entries: list[dict], folder: str, ext: str, text: str, parts: str) -> list[dict]:
        """One file per entry; files of entries no longer wanted are removed."""
        target = self.path / folder
        target.mkdir(mode=0o700, parents=True, exist_ok=True)   # member contact data: the worker's user only
        wanted, out = set(), []
        for entry in entries:
            name = f"{safe_name(entry['key'])}{ext}"
            wanted.add(name)
            _atomic(target / name, entry.get(text, ""))
            out.append({**{k: v for k, v in entry.items() if k not in (text, parts)}, "file": f"{folder}/{name}"})
        for old in target.glob(f"*{ext}"):
            if old.name not in wanted:
                old.unlink()
        return out

    def status(self) -> dict[str, str]:
        state = self.path / "state.json"
        written = (dt.datetime.fromtimestamp(state.stat().st_mtime).isoformat(timespec="seconds")
                   if state.exists() else "")
        return {"path": str(self.path), "written": written}


def _config(config) -> object | None:
    return getattr(config, "provider", None)


def kind(config, repo=None) -> str:
    """``files`` when the operator chose it, ``dav`` while a server is connected (and switched on),
    else ``none``."""
    if (getattr(_config(config), "kind", "none") or "none") == "files":
        return "files"
    if config is not None and dav.configured(repo, config):
        return "dav"
    return "none"


def configured(config, repo=None) -> bool:
    return kind(config, repo) != "none"


def get(config, repo=None) -> Provider:
    """The provider for this instance and data directory (``none`` without one)."""
    k = kind(config, repo)
    if k == "files":
        path = _config(config).path or Path(config.data_dir) / ".zaeme" / "provider"
        return FilesProvider(Path(path))
    if k == "dav":
        return dav.DavProvider(repo, config)
    return NoProvider()


def domain(config) -> str:
    return (getattr(_config(config), "domain", "") or "").strip().lower()


def request(repo, config, delay: float = DEBOUNCE) -> str | None:
    """Ask the worker for a sync soon (one waiting job at most). Nothing without a provider."""
    if not configured(config, repo):
        return None
    return repo.jobs.enqueue(JOB, unique=True, delay=delay)


def digest(state: dict) -> str:
    return hashlib.sha256(json.dumps(state, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def last(repo) -> dict:
    """What the last sync did: ``at`` (last successful one), ``checked``, ``result``, ``error``."""
    return repo.read_json(".zaeme", RECORD, default={}) or {}


def forget(repo) -> None:
    """Make the next run a full sync (the board asked for one)."""
    if last(repo):
        _record(repo, hash="")


def _record(repo, **data) -> None:
    repo.write_json(f".zaeme/{RECORD}", {**last(repo), **data})


def run(repo, config, build: Callable[[], dict], force: bool = False, now: float | None = None) -> str:
    """One sync: build the state, hand it to the provider unless it is unchanged since the last
    successful sync (and the daily full sync is not due). A provider error is recorded and raised,
    so the job queue retries."""
    provider = get(config, repo)
    if provider.kind == "none":
        return provider.sync({})
    now = time.time() if now is None else now
    stamp = dt.datetime.fromtimestamp(now).isoformat(timespec="seconds")
    state = build()
    h, before, target = digest(state), last(repo), getattr(provider, "target", "")
    if not force and before.get("hash") == h and before.get("kind") == provider.kind \
            and before.get("target", "") == target and now - float(before.get("full_at") or 0) < FULL_EVERY:
        _record(repo, checked=stamp)
        return "unverändert"
    try:
        result = provider.sync(state)
    except Exception as exc:
        _record(repo, checked=stamp, error=f"{type(exc).__name__}: {exc}")
        raise
    _record(repo, kind=provider.kind, target=target, hash=h, at=stamp, checked=stamp, full_at=now, result=result,
            error="")
    return result


def _atomic(path: Path, text: str) -> None:
    """Replace ``path`` in one step. The file holds members' contact data, so it is 0600 whatever the
    umask, and the temp file is unique per writer (two syncs at a time must not share it)."""
    tmp = _tmp_name(path)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            os.fchmod(fh.fileno(), 0o600)   # also for a temp file a crash left behind
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
