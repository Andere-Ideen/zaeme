"""The data repository: plain files (YAML + beancount) versioned with git.

Layout of a data directory::

    settings.yaml             association settings (older data directories: zaeme.json)
    members/M0001.yaml        one file per member (personal data)
    access/users.yaml         logins (password hashes only), roles
    ledger/main.beancount     beancount entry point (options + includes)
    ledger/accounts.beancount chart of accounts (open directives)
    ledger/years/2026.beancount  transactions, one file per calendar year
    documents/2026/...        receipts (Belege) referenced from transactions;
                              invoices/, reminders/: letters as sent (modules/invoices/archive.py);
                              donations/: donation receipts as issued (modules/donations/archive.py);
                              employment/: payslips as issued (modules/employment/archive.py)
    groups/<key>/             a group: group.yaml, messages/, meetings/ (module groups)
    budget/2026.yaml          budget of a fiscal year (module budget)
    donors/D0001.yaml         an external donor: name and address (module donations)
    inventory/I0001.yaml      an item of the inventory with its loans (module inventory)
    employment/               employments E0001.yaml, external employees people/P0001.yaml, hours and
                              events entries/<year>/, drafts/, booked payslips payslips/<year>/L2026-0001.yaml,
                              rates/<year>.yaml (module employment)
    documents/association/    statutes, regulations, minutes with all versions (module documents)
    log/2026.jsonl            event log (core/events.py): one JSON line per event, append-only
    .zaeme/                   local only (secret key, lock, job queue, uploads, two-factor
                              secrets, calendar links, API token hashes) - never committed, JSON

Record files (members, logins, the modules' records, ``settings.yaml``, the budget) are YAML, read
and written only through ``read_data`` / ``write_data`` (``core/datafile.py``): a hand-written
comment survives a save from the app. Older data directories have ``.json``
records: they are read as they are and converted in one commit by ``migrate()`` (``zaeme migrate``,
and at the start of the API and the worker).

Every change made through the application becomes one git commit whose author
is the logged-in user. This gives a tamper-evident history (each commit hash
covers the full history), easy backups (`git clone`) and sharing through any
private git remote.
"""

from __future__ import annotations

import contextlib
import contextvars
import copy
import fcntl
import fnmatch
import json
import os
import secrets
import stat
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import datafile, i18n
from . import settings as settings_model
from .errors import UserError
from .i18n import N_, _
from .jobs import JobQueue


DEFAULT_SETTINGS: dict[str, Any] = {
    "name": N_("Mein Verein"),
    "language": "de",
    "street": "",
    "house_no": "",
    "postcode": "",
    "city": "",
    "country": "CH",
    "email": "",
    "iban": "",
    "currency": "CHF",
    "fiscal_year_start_month": 1,
    # Art. 70 Abs. 2 ZGB: resignation with 6 months notice to the end of the
    # calendar year (or end of the administrative period). Statutes may only
    # make it easier, i.e. shorten the notice.
    "resignation_notice_months": 6,
    "categories": {
        "aktiv": {"label": N_("Aktivmitglied"), "fee": "50.00"},
        "passiv": {"label": N_("Passivmitglied"), "fee": "30.00"},
        "jugend": {"label": N_("Jugendmitglied"), "fee": "20.00"},
        "ehren": {"label": N_("Ehrenmitglied"), "fee": "0.00"},
    },
    # Art. 61a ZGB: associations registered in the commercial register must
    # keep a membership list; entries are kept for 5 years after leaving.
    "commercial_register": False,
    "member_retention_years": 5,
    "closed_through": None,
    # IBAN -> money account (e.g. "Assets:1020-Bank") for bank statement imports
    "bank_accounts": {},
    "git_remote": "",
    "git_auto_push": False,
}

SETTINGS_FILE = "settings.yaml"
LEGACY_SETTINGS = "zaeme.json"   # older data directories: read and migrated to settings.yaml on the next save
SETTINGS_HEADER = "Einstellungen des Vereins (Zäme). Änderungen am besten in der App vornehmen."
# the core's record files (glob patterns without the suffix); the modules name theirs in
# ``core/modules.py`` (``Module.records``)
RECORDS = ("members/M*", "access/users")
MIGRATION_MESSAGE = "Datenformat: JSON-Dateien in YAML umgewandelt"

# Things read once per API request or worker job (see ``settings_scope``), keyed by kind and data
# directory: ("settings", path) -> parsed settings, ("events", path) -> the parsed event log,
# ("ledger", path, Ledger) -> the ledger state checked against the files once (``core/ledger.py``)
_request_scope: contextvars.ContextVar[dict | None] = contextvars.ContextVar("zaeme_scope", default=None)


@contextlib.contextmanager
def settings_scope():
    """One API request (or one worker job): ``settings.yaml`` is parsed once, the ledger's files are
    checked for changes once, and the event log is parsed once (``scoped()``).

    ``save_settings()``, ``write()`` (at its start and its end, also after a rollback), ``pull()``,
    a new event, a ledger append and a fresh ledger load drop what they change, so a change is seen
    right away, and a write always starts from the files on disk (another process may have changed
    them).
    """
    token = _request_scope.set({})
    try:
        yield
    finally:
        _request_scope.reset(token)


def scoped() -> dict | None:
    """The memo of the current request or job (``settings_scope``), or None outside one (CLI, tests)."""
    return _request_scope.get()


# beancount's load cache (a pickle, switched off in ``core/ledger.py``) never goes into git
PICKLE_CACHE = ".*.picklecache"
GITIGNORE = f".zaeme/\n*.tmp\n__pycache__/\n{PICKLE_CACHE}\n"
# vouchers and documents are files, never text to diff (a PDF without a NUL byte looks like text to git)
GITATTRIBUTES = "".join(f"*.{ext} binary\n" for ext in (
    "pdf", "png", "jpg", "jpeg", "webp", "odt", "ods", "odp", "docx", "xlsx", "pptx", "doc", "xls"))

DATA_README = """# Vereinsdaten (Zäme)

Dieses Verzeichnis enthält **alle Daten** des Vereins als einfache Textdateien.
Es ist ein git-Repository: jede Änderung in der Applikation ist ein Commit.

| Pfad | Inhalt |
|------|--------|
| `settings.yaml` | Einstellungen des Vereins |
| `members/` | Mitgliederdaten (eine YAML-Datei pro Mitglied) |
| `access/users.yaml` | Logins (nur Passwort-Hashes) und Rollen |
| `ledger/` | Buchhaltung im [beancount](https://beancount.github.io/)-Format |
| `documents/` | Belege (Quittungen, Rechnungen); unter `documents/association/` Statuten, Reglemente, Protokolle mit allen Fassungen (Modul «Dokumente», optional) |
| `groups/` | Gruppen mit Nachrichten und Terminen (Modul «Gruppen & Termine», optional) |
| `budget/` | Budget pro Geschäftsjahr (Modul «Budget», optional) |
| `expenses/` | Spesenabrechnungen (Modul «Spesen», optional) |
| `assembly/` | Generalversammlungen; Einladung und Protokoll unter `documents/<Jahr>/assembly/` (Modul «Generalversammlung», optional) |
| `employment/` | Anstellungen, Lohnabrechnungen und die Sätze pro Jahr; Lohndaten, nur für Kasse und Revision (Modul «Anstellungen & Löhne», optional) |
| `log/` | Ereignisprotokoll: Mahnungen, E-Mails, Anträge (nur Mitgliedernummern) |

Die Dateien sind YAML und lassen sich von Hand bearbeiten; Kommentare (`# …`) bleiben erhalten, wenn
die App die Datei später speichert. Texte, die wie Zahlen, Daten oder ja/nein aussehen, in
Anführungszeichen setzen (`plz: '0123'`).

* Backup: `git clone <remote>` oder einfach dieses Verzeichnis kopieren.
* Buchhaltung prüfen: `bean-check ledger/main.beancount`
* Buchhaltung ansehen: `fava ledger/main.beancount` (optional)

Achtung: Enthält Personendaten (Datenschutzgesetz DSG). Nur in **privaten**
Repositories speichern und Zugriff auf den Vorstand beschränken.
Aufbewahrungspflicht für Bücher und Belege: 10 Jahre (Art. 958f OR).
"""


class RepoError(RuntimeError):
    """git or the file system failed (not the user's fault: 500 in the API, except on the git routes)."""


class DataRepo:
    """Access to a data directory. Thread- and process-safe for writes."""

    _thread_lock = threading.RLock()
    _writer: int | None = None   # thread id inside ``write()``

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path).resolve()
        if not self.is_data_dir(self.path):
            raise UserError(_("%(path)s ist kein Zäme-Datenverzeichnis (settings.yaml fehlt). Mit 'zaeme init %(path)s' anlegen.",
                              path=self.path))
        self.local = self.path / ".zaeme"
        # local-only data (2FA secrets, calendar tokens, uploads, outbox): for the instance's user alone
        self.local.mkdir(mode=0o700, exist_ok=True)
        with contextlib.suppress(OSError):   # e.g. a directory owned by another user
            self.local.chmod(0o700)
        self.jobs = JobQueue(self.local / "jobs")
        if not (self.path / ".git").exists():
            # A data directory without its own history (e.g. a copy of examples/data_dir) gets its own
            # repository. Otherwise git would find a surrounding repository and commit member data there.
            _git(self.path, "init", "-q")
            _git(self.path, "symbolic-ref", "HEAD", "refs/heads/main")
            self.commit("Datenverzeichnis übernommen", author=("Zäme", "zaeme@localhost"))

    @staticmethod
    def is_data_dir(path: str | os.PathLike) -> bool:
        p = Path(path)
        return (p / SETTINGS_FILE).exists() or (p / LEGACY_SETTINGS).exists()

    # ------------------------------------------------------------ creation
    @classmethod
    def create(cls, path: str | os.PathLike, settings: dict | None = None) -> "DataRepo":
        from . import chart

        root = Path(path).resolve()
        if cls.is_data_dir(root):
            raise UserError(_("%(path)s enthält bereits Daten", path=root))
        root.mkdir(parents=True, exist_ok=True)
        for sub in ("members", "access", "ledger/years", "documents"):
            (root / sub).mkdir(parents=True, exist_ok=True)
        # defaults (association name, membership categories, chart of accounts) in the chosen language
        lang = i18n.normalize((settings or {}).get("language")) or i18n.DEFAULT
        with i18n.using(lang):
            cfg = json.loads(json.dumps(DEFAULT_SETTINGS))
            cfg["name"] = _(cfg["name"])
            for cat in cfg["categories"].values():
                cat["label"] = _(cat["label"])
            cfg.update(settings or {})
            cfg["language"] = lang
            datafile.save(root / SETTINGS_FILE, settings_model.validate(cfg), header=SETTINGS_HEADER)
        datafile.save(root / "access" / "users.yaml", {})
        (root / ".gitignore").write_text(GITIGNORE)
        (root / ".gitattributes").write_text(GITATTRIBUTES)
        (root / "README.md").write_text(DATA_README)
        (root / "documents" / ".gitkeep").write_text("")
        (root / "members" / ".gitkeep").write_text("")
        with i18n.using(lang):
            chart.write_initial_ledger(root / "ledger", cfg)
        if not (root / ".git").exists():
            _git(root, "init", "-q")
            _git(root, "symbolic-ref", "HEAD", "refs/heads/main")
        repo = cls(root)
        repo.commit("Datenverzeichnis angelegt", author=("Zäme", "zaeme@localhost"))
        return repo

    # ------------------------------------------------------------ files
    def file(self, *parts: str) -> Path:
        """``parts`` as a path inside the data directory (else a ``UserError``), symlinks resolved."""
        rel = os.path.join(*parts) if parts else ""
        names = rel.split(os.sep)
        if rel and not os.path.isabs(rel) and all(n and n not in (".", "..") for n in names):
            # the common case, fast (listing 3,000 member files): plain names and no symlink on the
            # way is the same path as resolving it (``self.path`` is resolved)
            cur = str(self.path)
            for n in names:
                cur = f"{cur}{os.sep}{n}"
                try:
                    if stat.S_ISLNK(os.lstat(cur).st_mode):
                        break
                except (FileNotFoundError, NotADirectoryError):
                    return Path(self.path, rel)    # nothing further exists: no symlink to follow
            else:
                return Path(self.path, rel)
        p = (self.path / Path(*parts)).resolve()
        if self.path not in p.parents and p != self.path:
            raise UserError(_("Pfad ausserhalb des Datenverzeichnisses"))
        return p

    # Record files: YAML, the only way core and modules read and write them (never pick a format)
    def read_data(self, *parts: str, default: Any = None, text: bool = False, numbers: bool = True) -> Any:
        """A record file (``read_data("members", "M0001.yaml")``) as plain dicts, lists and scalars,
        a fresh copy (safe to change); ``default`` when it doesn't exist. ``numbers=False``: a
        record without numbers, a number typed by hand is text (``house_no: 12``); ``text=True``:
        every value as text (hand-written amounts). A data directory not migrated yet: its ``.json``."""
        p = self.file(*parts)
        legacy = self._legacy(p)
        try:
            data = datafile.load(p, text=text, numbers=numbers, root=self.path)
        except FileNotFoundError:
            if legacy is None or not legacy.exists():
                return default
            return self._read_legacy(legacy)
        if legacy is not None and legacy.exists():
            raise datafile.DataFileError(_("%(json)s liegt neben %(yaml)s: bitte die alte JSON-Datei löschen "
                                           "(ihr Inhalt ist in der YAML-Datei und in der git-Geschichte).",
                                           json=legacy.relative_to(self.path), yaml=p.relative_to(self.path)))
        return data

    def write_data(self, rel: str, data: Any, *, header: str = "", text: bool = False) -> None:
        """Write a record file atomically (``write_data("members/M0001.yaml", m)``). An existing file is
        updated in place: comments, key order and blank lines stay. A ``.json`` file of the same
        record (a data directory not migrated yet) goes in the same commit."""
        p = self.file(rel)
        if p.suffix != datafile.SUFFIX:
            raise ValueError(f"a record file ends in {datafile.SUFFIX}: {rel}")
        datafile.save(p, data, header=header, text=text)
        legacy = self._legacy(p)
        if legacy is not None:
            legacy.unlink(missing_ok=True)

    def remove_data(self, rel: str) -> None:
        """Delete a record file (and a ``.json`` file of the same record)."""
        p = self.file(rel)
        p.unlink(missing_ok=True)
        legacy = self._legacy(p)
        if legacy is not None:
            legacy.unlink(missing_ok=True)

    def has_data(self, *parts: str) -> bool:
        p = self.file(*parts)
        legacy = self._legacy(p)
        return p.exists() or (legacy is not None and legacy.exists())

    def data_files(self, *folder: str, pattern: str = "*") -> list[Path]:
        """The record files in ``folder`` whose name (without suffix) matches ``pattern``, sorted, as
        ``.yaml`` paths (a ``.json`` record of a data directory not migrated yet is listed under the
        ``.yaml`` name; ``read_data`` finds it). Symlinks are left out."""
        d = self.file(*folder)
        try:
            entries = list(os.scandir(d))
        except (FileNotFoundError, NotADirectoryError):
            return []
        stems = set()
        for e in entries:
            stem, dot, suffix = e.name.rpartition(".")
            if dot and f".{suffix}" in (datafile.SUFFIX, datafile.LEGACY_SUFFIX) and fnmatch.fnmatchcase(stem, pattern) \
                    and not stem.startswith(".") and e.is_file(follow_symlinks=False):
                stems.add(stem)
        return [d / (stem + datafile.SUFFIX) for stem in sorted(stems)]

    def data_paths(self, rel: str) -> list[str]:
        """``rel`` and, for a record file, its name before the migration (for ``git log``)."""
        p = self.file(rel)
        legacy = self._legacy(p)
        return [rel] + ([str(legacy.relative_to(self.path))] if legacy is not None else [])

    def _legacy(self, p: Path) -> Path | None:
        return p.with_suffix(datafile.LEGACY_SUFFIX) if p.suffix == datafile.SUFFIX else None

    def _read_legacy(self, path: Path) -> Any:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            line = getattr(exc, "lineno", None)
            raise datafile.DataFileError(
                _("%(file)s, Zeile %(line)s: kein gültiges JSON (%(problem)s)", file=path.relative_to(self.path),
                  line=line or 1, problem=getattr(exc, "msg", None) or str(exc))) from None

    # ------------------------------------------------------------ migration JSON → YAML
    @staticmethod
    def record_patterns() -> tuple[str, ...]:
        """Where record files are: the core's and every module's (on or off: switched off keeps data)."""
        from .modules import MODULES

        return RECORDS + tuple(p for m in MODULES.values() for p in m.records)

    def legacy_records(self) -> list[Path]:
        """``.json`` record files still to convert (and ``zaeme.json``)."""
        found = {p for pattern in self.record_patterns()
                 for p in self.path.glob(pattern + datafile.LEGACY_SUFFIX) if p.is_file()}
        if (self.path / LEGACY_SETTINGS).exists():
            found.add(self.path / LEGACY_SETTINGS)
        return sorted(found)

    def migrate(self) -> tuple[int, list[str]]:
        """Convert every ``.json`` record into ``.yaml`` in one commit (under the write lock).

        Returns (files converted, problems): a file that is not valid JSON, or one whose ``.yaml``
        exists already, stays as it is and is named (reading it then names it again)."""
        if not self.legacy_records():
            return 0, []
        done, problems = 0, []
        with self.write(MIGRATION_MESSAGE):
            for p in self.legacy_records():
                rel = p.relative_to(self.path)
                if p.name == LEGACY_SETTINGS and p.parent == self.path:
                    if (self.path / SETTINGS_FILE).exists():
                        problems.append(_("%(json)s liegt neben %(yaml)s: bitte die alte JSON-Datei löschen "
                                          "(ihr Inhalt ist in der YAML-Datei und in der git-Geschichte).",
                                          json=rel, yaml=SETTINGS_FILE))
                        continue
                    self.save_settings(self._read_settings())
                    done += 1
                    continue
                target = p.with_suffix(datafile.SUFFIX)
                if target.exists():
                    problems.append(_("%(json)s liegt neben %(yaml)s: bitte die alte JSON-Datei löschen "
                                      "(ihr Inhalt ist in der YAML-Datei und in der git-Geschichte).",
                                      json=rel, yaml=target.relative_to(self.path)))
                    continue
                try:
                    data = self._read_legacy(p)
                except UserError as exc:
                    problems.append(str(exc))
                    continue
                datafile.save(target, data)
                p.unlink()
                done += 1
            readme = self.path / "README.md"        # the data directory's own README (DATA_README)
            if done and readme.is_file():
                text = readme.read_text(encoding="utf-8")
                new = text.replace("(eine JSON-Datei pro Mitglied)", "(eine YAML-Datei pro Mitglied)") \
                          .replace("`access/users.json`", "`access/users.yaml`")
                if new != text:
                    readme.write_text(new, encoding="utf-8")
        return done, problems

    # Local state in ``.zaeme/`` (never committed, not meant for editing): JSON
    def read_json(self, *parts: str, default: Any = None) -> Any:
        p = self.file(*parts)
        if not p.exists():
            return default
        with p.open(encoding="utf-8") as fh:
            return json.load(fh)

    def write_json(self, rel: str, data: Any, mode: int | None = None) -> None:
        """Write atomically; ``mode`` (e.g. 0o600) is set before any data is written."""
        _write_json(self.file(rel), data, mode)

    @property
    def settings(self) -> dict:
        """The association settings with defaults filled in: a fresh copy each time (safe to change)."""
        cache = scoped()
        if cache is None:
            return self._read_settings()
        key = ("settings", self.path)
        if key not in cache:
            cache[key] = self._read_settings()
        return copy.deepcopy(cache[key])

    def forget(self, kind: str | None = None) -> None:
        """Drop what the current request or job remembers of this data directory (``settings_scope``):
        the settings, the event log and the checked ledger state, or only ``kind`` of them. The next
        read goes to the files."""
        cache = scoped()
        if cache is not None:
            for key in [k for k in cache if k[1] == self.path and kind in (None, k[0])]:
                del cache[key]

    def _read_settings(self) -> dict:
        cfg = json.loads(json.dumps(DEFAULT_SETTINGS))
        path = self.path / SETTINGS_FILE
        if path.exists():
            data = self.read_data(SETTINGS_FILE)
        else:
            data = self.read_json(LEGACY_SETTINGS, default={})
        if data is not None and not isinstance(data, dict):
            raise datafile.DataFileError(_("%(file)s: die Einstellungen müssen Schlüssel mit Werten sein",
                                           file=SETTINGS_FILE))
        cfg.update(data or {})
        return cfg

    def save_settings(self, cfg: dict) -> None:
        """Validate and write ``settings.yaml`` (comments in it stay); an old ``zaeme.json`` is removed
        in the same commit."""
        self.write_data(SETTINGS_FILE, settings_model.validate(cfg), header=SETTINGS_HEADER)
        (self.path / LEGACY_SETTINGS).unlink(missing_ok=True)
        self.forget("settings")

    def secret_key(self) -> str:
        return secret_file(self.local / "secret_key")

    # ------------------------------------------------------------ git
    def git(self, *args: str, check: bool = True, timeout: int = 60) -> str:
        return _git(self.path, *args, check=check, timeout=timeout)

    def is_dirty(self) -> bool:
        return bool(self.git("status", "--porcelain").strip())

    def commit(self, message: str, author: tuple[str, str] | None = None, *, tag: tuple[str, str] | None = None,
               ) -> str | None:
        self.git("add", "-A")
        if not self.git("status", "--porcelain").strip():
            return None
        name, email = author or ("Zäme", "zaeme@localhost")
        self.git(
            "-c", f"user.name={name}", "-c", f"user.email={email}",
            "commit", "-q", "-m", message, f"--author={name} <{email}>",
        )
        sha = self.git("rev-parse", "HEAD").strip()
        if tag:  # before a push is queued, so the tag travels with its commit
            self.tag(tag[0], tag[1], (name, email))
        cfg = self.settings
        if cfg.get("git_auto_push") and cfg.get("git_remote"):
            self.jobs.enqueue("push", unique=True)  # the worker pushes; a failed push is retried there
        return sha

    @contextlib.contextmanager
    def write(self, message: str, author: tuple[str, str] | None = None):
        """Context manager for one atomic change = one commit.

        On error, every change made inside the block is rolled back. Changes
        that were made outside the application (e.g. by editing files by
        hand) are committed first so they can never be lost by a rollback.

        Inside the block, ``pending_message`` may replace the commit message once it is known, and
        ``pending_tag = (name, message)`` tags the commit (annotated tag, created under the same
        lock, e.g. for the year-end closing).

        A failing ``commit()`` (a full disk, a broken index, a refusing hook) rolls back too: the
        change is not left in the working tree for the next write to commit under its name.
        """
        with self.locked():
            self.forget()  # read-modify-write under the lock starts from the file
            self._untrack_pickle_cache()
            if self.is_dirty():
                self.commit("Manuelle Änderungen übernommen")
            self.pending_tag = self.pending_message = None
            self._writer = threading.get_ident()
            try:
                yield self
                tag, final = self.pending_tag, self.pending_message
                self.pending_tag = self.pending_message = None
                if tag and tag[0] in self.tags():
                    raise UserError(_("Der git-Tag %(tag)s existiert bereits.", tag=tag[0]))
                self.commit(final or message, author, tag=tag)
            except BaseException:
                self.pending_tag = self.pending_message = None
                self.git("reset", "-q", "--hard", "HEAD")
                self.git("clean", "-q", "-fd", "-e", ".zaeme")
                raise
            finally:
                self._writer = None
                self.forget()  # saved, or rolled back to the committed file

    def _untrack_pickle_cache(self) -> None:
        """Older data directories (and anything a pull brings): ignore beancount's
        pickle cache and remove a committed one, in a commit of its own (called under the lock)."""
        gitignore = self.path / ".gitignore"
        text = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
        tracked = [p for p in self.git("ls-files", "-z", "--", f":(glob)**/{PICKLE_CACHE}").split("\0") if p]
        if PICKLE_CACHE in text.splitlines() and not tracked:
            return
        if PICKLE_CACHE not in text.splitlines():
            gitignore.write_text(text + ("\n" if text and not text.endswith("\n") else "") + PICKLE_CACHE + "\n",
                                 encoding="utf-8")
            self.git("add", "--", ".gitignore")
        if tracked:
            self.git("rm", "-q", "--cached", "--", *tracked)
            for p in tracked:
                (self.path / p).unlink(missing_ok=True)
        self.git("-c", "user.name=Zäme", "-c", "user.email=zaeme@localhost",
                 "commit", "-q", "-m", "Zwischenspeicher von beancount aus git entfernt")

    def ahead(self, make: Callable[[], Any]) -> "Ahead":
        """Do slow reading work (rendering PDFs) before taking the write lock, so other writers are not
        blocked meanwhile. Inside ``write()``, ``.result()`` hands it out only while nothing was
        committed or written in between; else it is None and the work is to be done under the lock."""
        return Ahead(self, make)

    def head(self) -> str:
        return self.git("rev-parse", "-q", "--verify", "HEAD", check=False).strip()

    def busy(self) -> bool:
        """Is another thread or process in the middle of a write (files may be uncommitted)?"""
        if self._writer is not None:
            return self._writer != threading.get_ident()
        with open(self.local / "lock", "a") as lockfile:
            try:
                fcntl.flock(lockfile, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(lockfile, fcntl.LOCK_UN)
            return False

    @contextlib.contextmanager
    def locked(self):
        """The write lock alone, across threads and processes (API and worker); for local files in
        ``.zaeme/`` that are changed without a commit."""
        if self._writer == threading.get_ident():   # inside this thread's ``write()``: already held
            yield self
            return
        with self._thread_lock, open(self.local / "lock", "w") as lockfile:
            fcntl.flock(lockfile, fcntl.LOCK_EX)
            try:
                yield self
            finally:
                fcntl.flock(lockfile, fcntl.LOCK_UN)

    def history(self, limit: int = 50, path: str | None = None) -> list[dict]:
        """The newest commits (of one file: ``path``; a record file's history includes its ``.json``
        name before the migration)."""
        args = ["log", f"-n{limit}", "--format=%H%x1f%an%x1f%ae%x1f%aI%x1f%s"]
        if path:
            args += ["--", *self.data_paths(path)]
        out = self.git(*args, check=False)
        rows = []
        for line in out.splitlines():
            parts = line.split("\x1f")
            if len(parts) == 5:
                rows.append(dict(zip(("sha", "author", "email", "date", "subject"), parts)))
        return rows

    def tag(self, name: str, message: str, author: tuple[str, str]) -> None:
        self.git("-c", f"user.name={author[0]}", "-c", f"user.email={author[1]}",
                 "tag", "-a", name, "-m", message)

    def tags(self) -> list[str]:
        return self.git("tag", "--list", check=False).split()

    def set_remote(self, url: str) -> None:
        remotes = self.git("remote", check=False).split()
        if "origin" in remotes:
            if url:
                self.git("remote", "set-url", "origin", url)
            else:
                self.git("remote", "remove", "origin")
        elif url:
            self.git("remote", "add", "origin", url)

    def push(self) -> str:
        if not self.settings.get("git_remote"):
            raise UserError(_("Kein git-Remote konfiguriert"))
        try:
            with self._thread_lock:
                out = self.git("push", "--follow-tags", "-u", "origin", "main", timeout=120)
        except RepoError as exc:
            self._push_status(str(exc))
            raise
        self._push_status(None)
        return out or "OK"

    def _push_status(self, error: str | None) -> None:
        import datetime as dt

        _write_json(self.local / "push.json", {"at": dt.datetime.now().isoformat(timespec="seconds"), "error": error})

    @property
    def last_push_error(self) -> str | None:
        status = self.local / "push.json"
        try:
            data = json.loads(status.read_text(encoding="utf-8")) if status.exists() else {}
        except (OSError, ValueError):
            data = None
        if not isinstance(data, dict):
            # damaged: counts as a failed push, so push-retry pushes and writes it again (never a
            # 500 on the admin page, never a stop of the worker's retries)
            return _("Stand des letzten Push unbekannt (push.json ist unlesbar).")
        return data.get("error")

    def pull(self) -> str:
        if not self.settings.get("git_remote"):
            raise UserError(_("Kein git-Remote konfiguriert"))
        with self.locked():  # pull changes the working tree: never while the API or worker writes
            try:
                return self.git("pull", "--ff-only", "origin", "main", timeout=120) or "OK"
            finally:
                self.forget()


    def verify(self) -> list[str]:
        """Integrity check of the git object store (GeBüV Art. 10)."""
        problems = []
        try:
            self.git("fsck", "--no-progress", "--strict", timeout=300)
        except RepoError as exc:
            problems.append(f"git fsck: {exc}")
        if self.is_dirty():
            problems.append(_("Es gibt nicht versionierte Änderungen im Datenverzeichnis."))
        return problems


def migrate_at_start(repo: DataRepo, log) -> None:
    """At the start of the API and the worker: convert ``.json`` records (``DataRepo.migrate``) under
    the write lock, before any request or job. A failure is logged; reading still finds the
    ``.json`` files, and the next start tries again."""
    try:
        done, problems = repo.migrate()
    except Exception:   # noqa: BLE001 – the app must start; the files are read as they are
        log.exception("Umwandlung der JSON-Dateien in YAML fehlgeschlagen: %s", repo.path)
        return
    if done:
        log.info("%s JSON-Dateien in YAML umgewandelt (%s)", done, repo.path)
    for problem in problems:
        log.warning("Nicht umgewandelt: %s", problem)


class Ahead:
    """See ``DataRepo.ahead``."""

    def __init__(self, repo: DataRepo, make: Callable[[], Any]):
        self.repo, self.value = repo, None
        if repo.busy():          # files may hold a write that is rolled back again
            self.head = None
            return
        self.head = repo.head()
        value = make()
        if repo.busy():
            self.head = None
            return
        self.value = value

    def result(self) -> Any:
        """Call inside ``write()`` (which committed any hand edit first): the value, or None when
        HEAD moved since (another write, a pull, a hand edit) or someone was writing at the time."""
        if self.head is None or self.repo.head() != self.head:
            return None
        return self.value


def secret_file(path: Path) -> str:
    """A random secret kept in ``path``, created once with mode 0600 (never readable by others)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, "w") as fh:
            fh.write(secrets.token_hex(32))
    return path.read_text().strip()


_tmp_name = datafile.tmp_name


def _write_json(path: Path, data: Any, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_name(path)
    if mode is None:
        fh = tmp.open("w", encoding="utf-8")
    else:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
        os.fchmod(fd, mode)   # regardless of the umask, also for a temp file left by a crash
        fh = os.fdopen(fd, "w", encoding="utf-8")
    with fh:
        json.dump(data, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def _git(cwd: Path, *args: str, check: bool = True, timeout: int = 60) -> str:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    try:
        proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                              timeout=timeout, env=env)
    except FileNotFoundError as exc:
        raise RepoError(_("git ist nicht installiert")) from exc
    except subprocess.TimeoutExpired as exc:
        raise RepoError(_("git %(cmd)s: Zeitüberschreitung", cmd=args[0])) from exc
    if check and proc.returncode != 0:
        raise RepoError((proc.stderr or proc.stdout).strip() or f"git {args[0]} failed")
    return proc.stdout
