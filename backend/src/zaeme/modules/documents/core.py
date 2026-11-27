"""Association documents: statutes, regulations, minutes, annual reports and others, with versions.

One folder per document under ``documents/association/``::

    documents/association/DOK0001/document.yaml
    documents/association/DOK0001/v1.pdf          the first version
    documents/association/DOK0001/v2.pdf          the revised statutes (v1 stays)

``document.yaml``::

    id: DOK0001
    title: Statuten
    kind: statutes
    date: '2024-03-15'
    visibility: members
    created: '2026-11-25T10:00:00'
    versions:
      - n: 1
        file: v1.pdf
        name: Statuten 2019.pdf
        size: 48211
        date: '2019-03-20'
        uploaded: '2026-11-25T10:00:00'
        by: M0001
        user: anna
        note: ''

A new version is a new file next to the old ones, never an overwrite: every version stays
readable and downloadable, and git keeps who changed what when (Art. 957a OR, GeBüV). ``date`` is
the date of the document (adopted, the meeting), not of the upload; a new version can bring a new
one. ``visibility`` is ``board`` (only who has ``documents.manage``) or ``members`` (every login).
A document that no longer applies (repealed regulations, old statutes in a separate document) is
archived (``archived``: the date) instead of deleted. Versions store the member ID and the login
name of who uploaded, like the event log; the name is looked up when shown.

The *current statutes* are the newest (by date) document of kind ``statutes`` that is shown to all
members and not archived. The statutes link in the settings may point to them
(``settings.STATUTES_DOCUMENT``); then the public application form links to them too.
"""

from __future__ import annotations

import datetime as dt
import re

from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.repo import DataRepo
from ...core.util import parse_date

DIR = "documents/association"
ID = re.compile(r"DOK\d{4,6}")
KINDS = {"statutes": N_("Statuten"), "regulation": N_("Reglement"), "minutes": N_("Protokoll"),
         "report": N_("Jahresbericht"), "other": N_("Weiteres")}
VISIBILITY = {"board": N_("nur Vorstand"), "members": N_("alle Mitglieder")}
TYPES = {"pdf", "odt", "ods", "odp", "docx", "xlsx", "pptx", "doc", "xls", "txt", "md", "png", "jpg", "jpeg"}
INLINE = {"pdf", "png", "jpg", "jpeg", "txt"}   # shown in the browser; the rest is downloaded
MAX_FILE = 15 * 1024 * 1024
MAX_TITLE = 150
MAX_NOTE = 300


class DocumentError(UserError):
    pass


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _folder(doc_id: str) -> str:
    return f"{DIR}/{doc_id}"


def records(repo: DataRepo) -> list[dict]:
    """All documents: by kind (statutes first), then newest first."""
    folder = repo.file(DIR)
    if not folder.is_dir():
        return []
    out = [d for p in sorted(folder.iterdir()) if ID.fullmatch(p.name) and (d := get(repo, p.name))]
    order = list(KINDS)
    out.sort(key=lambda d: (d.get("title", "").lower(), d["id"]))
    out.sort(key=lambda d: d.get("date", ""), reverse=True)
    return sorted(out, key=lambda d: order.index(d["kind"]) if d.get("kind") in order else len(order))


def get(repo: DataRepo, doc_id: str) -> dict | None:
    if not doc_id or not ID.fullmatch(doc_id):
        return None
    doc = repo.read_data(_folder(doc_id), "document.yaml")
    return doc if isinstance(doc, dict) else None


def next_id(repo: DataRepo) -> str:
    folder = repo.file(DIR)
    nums = [int(p.name[3:]) for p in folder.iterdir() if ID.fullmatch(p.name)] if folder.is_dir() else []
    return f"DOK{(max(nums) + 1) if nums else 1:04d}"


def visible(doc: dict, manager: bool) -> bool:
    """Board documents only for who manages the documents; the others for every login."""
    return manager or doc.get("visibility") == "members"


def current(doc: dict) -> dict | None:
    """The newest version."""
    return doc["versions"][-1] if doc.get("versions") else None


def version(doc: dict, n: int) -> dict | None:
    return next((v for v in doc.get("versions", []) if v.get("n") == n), None)


def path(repo: DataRepo, doc: dict, v: dict):
    """The stored file of a version (inside the document's folder, or None)."""
    folder = repo.file(_folder(doc["id"]))
    p = folder / v.get("file", "")
    return p if p.parent == folder and p.is_file() else None


def current_statutes(repo: DataRepo) -> dict | None:
    """The statutes in force: the newest document of kind statutes for all members, not archived."""
    docs = [d for d in records(repo) if d.get("kind") == "statutes" and d.get("visibility") == "members"
            and not d.get("archived") and current(d)]
    return max(docs, key=lambda d: (d.get("date", ""), d["id"]), default=None)


def _text(value, limit: int, message: str) -> str:
    text = " ".join(str(value or "").split())
    if len(text) > limit:
        raise DocumentError(message)
    return text


def _day(value) -> str:
    if value in (None, ""):
        return dt.date.today().isoformat()
    return parse_date(value).isoformat()   # raises a UserError for what is no date


def _fields(data: dict, doc: dict | None = None) -> dict:
    """Title, kind, date and visibility from user input; what is missing keeps its value."""
    out = {k: doc.get(k) for k in ("title", "kind", "date", "visibility")} if doc else {}
    if data.get("title") is not None or doc is None:
        out["title"] = _text(data.get("title"), MAX_TITLE, _("Der Titel ist zu lang"))
    if not out.get("title"):
        raise DocumentError(_("Das Dokument braucht einen Titel"))
    if data.get("kind") is not None or doc is None:
        kind = str(data.get("kind") or "other")
        if kind not in KINDS:
            raise DocumentError(_("Unbekannte Art von Dokument"))
        out["kind"] = kind
    if data.get("date") is not None or doc is None:
        out["date"] = _day(data.get("date"))
    if data.get("visibility") is not None or doc is None:
        vis = str(data.get("visibility") or "board")
        if vis not in VISIBILITY:
            raise DocumentError(_("Unbekannte Sichtbarkeit"))
        out["visibility"] = vis
    return out


def check_file(filename: str, data: bytes) -> str:
    """The file's extension, if it is a document type Zäme keeps."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    if ext not in TYPES:
        raise DocumentError(_("Bitte das Dokument als PDF, Office-Datei (ODT, DOCX …), Text oder Bild hochladen."))
    if not data:
        raise DocumentError(_("Die Datei fehlt oder ist leer."))
    if len(data) > MAX_FILE:
        raise DocumentError(_("Datei zu gross (max. 15 MB)"))
    return ext


def _add_version(repo: DataRepo, doc: dict, filename: str, data: bytes, *, by: str, user: str,
                 date: str, note) -> dict:
    ext = check_file(filename, data)
    n = max((v.get("n", 0) for v in doc.get("versions", [])), default=0) + 1
    stored = f"v{n}.{ext}"
    dest = repo.file(_folder(doc["id"]), stored)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    entry = {"n": n, "file": stored, "name": (filename or stored).replace("\\", "/").rsplit("/", 1)[-1][:200],
             "size": len(data), "date": date, "uploaded": _now(), "by": by, "user": user,
             "note": _text(note, MAX_NOTE, _("Die Bemerkung ist zu lang"))}
    doc.setdefault("versions", []).append(entry)
    return entry


def _save(repo: DataRepo, doc: dict) -> dict:
    repo.write_data(f"{_folder(doc['id'])}/document.yaml", doc)
    return doc


def create(repo: DataRepo, data: dict, filename: str, content: bytes, *, by: str = "", user: str = "") -> dict:
    """A new document with its first version (inside ``repo.write``)."""
    fields = _fields(data)
    doc = {"id": next_id(repo), **fields, "created": _now(), "versions": []}
    _add_version(repo, doc, filename, content, by=by, user=user, date=fields["date"], note=data.get("note"))
    return _save(repo, doc)


def add_version(repo: DataRepo, doc: dict, filename: str, content: bytes, *, by: str = "", user: str = "",
                date=None, note: str = "") -> dict:
    """Upload a new version; the older ones stay. A ``date`` becomes the document's date."""
    if doc.get("archived"):
        raise DocumentError(_("Das Dokument ist archiviert. Bitte zuerst wieder aufnehmen."))
    if date not in (None, ""):
        doc["date"] = _day(date)
    _add_version(repo, doc, filename, content, by=by, user=user, date=doc["date"], note=note)
    doc["updated"] = _now()
    return _save(repo, doc)


def update(repo: DataRepo, doc: dict, data: dict, archived: bool | None = None) -> dict:
    """Change title, kind, date or visibility; ``archived`` True archives, False takes it back."""
    doc.update(_fields(data, doc))
    if archived is True and not doc.get("archived"):
        doc["archived"] = dt.date.today().isoformat()
    elif archived is False:
        doc.pop("archived", None)
    doc["updated"] = _now()
    return _save(repo, doc)


def download_name(doc: dict, v: dict) -> str:
    """A file name for the download: the uploaded name (umlauts kept) with the stored extension;
    the title when that name has no usable stem (``.pdf``), cleaned the same way."""
    def safe(name: str | None) -> str:
        return re.sub(r'[\x00-\x1f"\\/:*?<>|]+', "_", name or "").strip(" ._")

    ext = v["file"].rsplit(".", 1)[-1]
    base = safe((v.get("name") or "").rsplit(".", 1)[0]) or safe(doc.get("title")) or doc["id"]
    return f"{base[:100]}.{ext}"


def inline(v: dict) -> bool:
    return v.get("file", "").rsplit(".", 1)[-1].lower() in INLINE
