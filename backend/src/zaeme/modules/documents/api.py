"""Association documents: list, upload, new versions, change, archive; download any version.

Every login reads the documents shown to all members; board documents and all changes need
``documents.manage``. A document someone may not see answers 404, as if it did not exist.
``/api/documents/statutes`` gives the current statutes; without a login only while the statutes
link in the settings points there (the public application form links to it). While the module
``assembly`` is on, the list also has the invitations and minutes of the general assemblies
(``documents/<year>/assembly/``), read-only, with the assembly's own rules for who sees them.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ...api.deps import Ctx, ctx_dep, module, reader, require
from ...api.schemas import Commit, Date, Out, file
from ...core.i18n import _
from ...core.members import full_name
from ...core.settings import STATUTES_DOCUMENT
from ..assembly import core as assembly
from . import core as documents

router = APIRouter(prefix="/api/documents", tags=["documents"], dependencies=[Depends(module("documents"))])
MANAGE = "documents.manage"


class DocumentChange(BaseModel):
    title: str | None = None
    kind: str | None = None
    date: str | None = None
    visibility: str | None = None
    archived: bool | None = None   # true: archive (no longer in force), false: take it back


class DocumentOut(Out):
    id: str
    title: str
    kind: str
    kind_label: str
    date: Date
    visibility: str                 # "board" or "members"
    archived: Date | None
    version: int                    # number of the current version
    name: str                       # its file name as uploaded
    size: int                       # bytes
    uploaded: str                   # when the current version was uploaded (ISO timestamp)
    statutes: bool                  # these are the current statutes


class AssemblyDocument(Out):
    """An invitation or the minutes of a general assembly (module ``assembly``), read-only here."""
    assembly: str                   # the assembly's id, for /assembly/<id>
    title: str                      # the assembly's title
    kind: str                       # "invitation" or "minutes"
    label: str
    date: Date | None
    name: str                       # the file, /api/assemblies/<assembly>/documents/<name>
    draft: bool                     # minutes not yet approved (shown to the board only)


class DocumentList(Out):
    rows: list[DocumentOut]
    kinds: dict[str, str]
    visibilities: dict[str, str]
    statutes: str | None            # id of the current statutes
    assembly: list[AssemblyDocument]  # newest assembly first; empty while the module is off


class DocumentVersion(Out):
    n: int
    name: str
    size: int
    date: Date                      # the document's date with this version
    uploaded: str
    by: str                         # who uploaded it: the member's name, else the login
    note: str


class DocumentView(Out):
    document: DocumentOut
    versions: list[DocumentVersion]  # newest first
    history: list[Commit]            # the commits, for the board only (they carry names and e-mails)
    kinds: dict[str, str]
    visibilities: dict[str, str]


class DocumentSaved(Out):
    document: DocumentOut
    message: str


def manager(ctx: Ctx) -> bool:
    return ctx.can(MANAGE)


def kinds() -> dict[str, str]:
    return {k: _(label) for k, label in documents.KINDS.items()}


def visibilities() -> dict[str, str]:
    return {k: _(label) for k, label in documents.VISIBILITY.items()}


def out(doc: dict, statutes_id: str | None) -> dict:
    v = documents.current(doc) or {}
    return {"id": doc["id"], "title": doc.get("title", ""), "kind": doc.get("kind", "other"),
            "kind_label": _(documents.KINDS.get(doc.get("kind", ""), documents.KINDS["other"])),
            "date": doc.get("date", ""), "visibility": doc.get("visibility", "board"),
            "archived": doc.get("archived") or None, "version": v.get("n", 0), "name": v.get("name", ""),
            "size": v.get("size", 0), "uploaded": v.get("uploaded", ""), "statutes": doc["id"] == statutes_id}


def statutes_id(ctx: Ctx) -> str | None:
    doc = documents.current_statutes(ctx.repo)
    return doc["id"] if doc else None


def sees(ctx: Ctx, doc: dict, board: bool, sid: str | None = None) -> bool:
    """May the login see the document? An external person (not a member) sees no members'
    documents, except the statutes in force, which are public anyway (``statutes_url``)."""
    if not documents.visible(doc, board):
        return False
    return board or not ctx.outsider or doc["id"] == (sid if sid is not None else statutes_id(ctx))


def doc_or_404(ctx: Ctx, doc_id: str) -> dict:
    doc = documents.get(ctx.repo, doc_id)
    if not doc or not sees(ctx, doc, manager(ctx)):
        raise HTTPException(404)
    return doc


def _uploader(ctx: Ctx, v: dict) -> str:
    m = ctx.members.get(v["by"]) if v.get("by") else None
    return full_name(m) if m else v.get("user", "")


def saved(ctx: Ctx, doc: dict, message: str) -> dict:
    return {"document": out(doc, statutes_id(ctx)), "message": message}


def _read(upload: UploadFile | None) -> tuple[str, bytes]:
    if upload is None or not upload.filename:
        raise documents.DocumentError(_("Die Datei fehlt oder ist leer."))
    if upload.size is not None and upload.size > documents.MAX_FILE:
        raise documents.DocumentError(_("Datei zu gross (max. 15 MB)"))
    data = upload.file.read(documents.MAX_FILE + 1)
    documents.check_file(upload.filename, data)   # before the write lock
    return upload.filename, data


def _send(ctx: Ctx, doc: dict, v: dict | None, download: bool):
    p = documents.path(ctx.repo, doc, v) if v else None
    if not p:
        raise HTTPException(404)
    inline = not download and documents.inline(v)
    return FileResponse(p, filename=documents.download_name(doc, v),
                        content_disposition_type="inline" if inline else "attachment")


def assembly_documents(ctx: Ctx) -> list[dict]:
    """The invitations and minutes of the general assemblies the user may read (module ``assembly``)."""
    board, out = ctx.can("assembly.manage"), []
    if not ctx.has("assembly") or ctx.outsider and not board:
        return []
    for a in assembly.records(ctx.repo):
        for d in reversed(assembly.documents(a, board)):
            if d["kind"] == "minutes":
                label = _("Protokoll")
            else:
                label = _("Einladung") if d["n"] == 1 else _("Einladung (%(n)s. Versand)", n=d["n"])
            out.append({"assembly": a["id"], "title": a.get("title", ""), "kind": d["kind"], "label": label,
                        "date": d["date"] or None, "name": d["name"], "draft": d["draft"]})
    return out


def for_members(ctx: Ctx) -> list[dict]:
    """The documents for all members that are in force (not archived): on "My data"."""
    sid = statutes_id(ctx)
    return [out(d, sid) for d in documents.records(ctx.repo)
            if sees(ctx, d, False, sid) and not d.get("archived")]


def newest(ctx: Ctx, n: int = 5) -> list[dict]:
    """The documents the user may see, in force, the last uploaded first: for the dashboard."""
    sid, board = statutes_id(ctx), manager(ctx)
    rows = [out(d, sid) for d in documents.records(ctx.repo) if sees(ctx, d, board, sid) and not d.get("archived")]
    return sorted(rows, key=lambda r: r["uploaded"], reverse=True)[:n]


@router.get("", response_model=DocumentList)
def document_list(ctx: Ctx = Depends(reader("members.read"))):
    sid, board = statutes_id(ctx), manager(ctx)
    return {"rows": [out(d, sid) for d in documents.records(ctx.repo) if sees(ctx, d, board, sid)],
            "kinds": kinds(), "visibilities": visibilities(), "statutes": sid, "assembly": assembly_documents(ctx)}


@router.post("", status_code=201, response_model=DocumentSaved)
def document_create(title: str = Form(""), kind: str = Form("other"), date: str = Form(""),
                    visibility: str = Form("board"), note: str = Form(""), file: UploadFile | None = File(None),
                    ctx: Ctx = Depends(require(MANAGE))):
    name, data = _read(file)
    with ctx.write("Dokument hochgeladen"):
        doc = documents.create(ctx.repo, {"title": title, "kind": kind, "date": date, "visibility": visibility,
                                          "note": note}, name, data,
                               by=ctx.user.get("member_id") or "", user=ctx.user["username"])
    return saved(ctx, doc, _("%(title)s ist als %(id)s abgelegt.", title=doc["title"], id=doc["id"]))


@router.get("/statutes", **file("application/octet-stream"))
def statutes(download: bool = False, ctx: Ctx = Depends(ctx_dep)):
    """The current statutes, for the members and (while the settings link here) the public."""
    doc = documents.current_statutes(ctx.repo)
    if not doc or not (ctx.user or ctx.settings.get("statutes_url") == STATUTES_DOCUMENT):
        raise HTTPException(404)
    return _send(ctx, doc, documents.current(doc), download)


@router.get("/{doc_id}", response_model=DocumentView)
def document_view(doc_id: str, ctx: Ctx = Depends(reader("members.read"))):
    doc = doc_or_404(ctx, doc_id)
    versions = [{"n": v["n"], "name": v.get("name", ""), "size": v.get("size", 0), "date": v.get("date", ""),
                 "uploaded": v.get("uploaded", ""), "by": _uploader(ctx, v), "note": v.get("note", "")}
                for v in reversed(doc.get("versions", []))]
    history = ctx.repo.history(20, f"{documents.DIR}/{doc['id']}") if manager(ctx) else []   # commits carry e-mails
    return {"document": out(doc, statutes_id(ctx)), "versions": versions, "history": history, "kinds": kinds(),
            "visibilities": visibilities()}


@router.put("/{doc_id}", response_model=DocumentSaved)
def document_update(doc_id: str, body: DocumentChange, ctx: Ctx = Depends(require(MANAGE))):
    doc_or_404(ctx, doc_id)
    with ctx.write(f"Dokument {doc_id} geändert"):          # read again under the lock: no lost update
        doc = documents.update(ctx.repo, doc_or_404(ctx, doc_id), body.model_dump(exclude={"archived"}), body.archived)
    if body.archived:
        return saved(ctx, doc, _("%(title)s ist archiviert; alle Fassungen bleiben erhalten.", title=doc["title"]))
    return saved(ctx, doc, _("Gespeichert."))


# the operation id names the form's schema ("Body_document_version"; the path would add "__")
@router.post("/{doc_id}/versions", status_code=201, response_model=DocumentSaved, operation_id="document_version")
def document_version(doc_id: str, date: str = Form(""), note: str = Form(""), file: UploadFile | None = File(None),
                     ctx: Ctx = Depends(require(MANAGE))):
    doc_or_404(ctx, doc_id)
    name, data = _read(file)
    with ctx.write(f"Dokument {doc_id}: neue Fassung"):
        doc = documents.add_version(ctx.repo, doc_or_404(ctx, doc_id), name, data, date=date, note=note,
                                    by=ctx.user.get("member_id") or "", user=ctx.user["username"])
    return saved(ctx, doc, _("Fassung %(n)s von %(title)s ist hochgeladen; die früheren bleiben erhalten.",
                             n=documents.current(doc)["n"], title=doc["title"]))


@router.get("/{doc_id}/file", **file("application/octet-stream"))
def document_file(doc_id: str, download: bool = False, ctx: Ctx = Depends(reader("members.read"))):
    """The current version."""
    doc = doc_or_404(ctx, doc_id)
    return _send(ctx, doc, documents.current(doc), download)


@router.get("/{doc_id}/versions/{n}", **file("application/octet-stream"))
def document_version_file(doc_id: str, n: int, download: bool = False, ctx: Ctx = Depends(reader("members.read"))):
    """An earlier (or the current) version."""
    doc = doc_or_404(ctx, doc_id)
    return _send(ctx, doc, documents.version(doc, n), download)
