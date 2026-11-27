"""Payslips as issued: the PDF of every booked payslip, archived once as the voucher under
``documents/<year>/employment/<number>.pdf`` by the worker (job ``employment-archive``, the same
pattern as ``archive-invoices``). Printing a booked payslip gives the archived file; until the
worker has run, the same PDF is rendered from the payslip file. An archived file is never
overwritten."""

from __future__ import annotations

from pathlib import Path

from ...core.members import Members
from ...core.repo import DataRepo
from . import core as C
from . import documents

JOB = "employment-archive"


def path(number: str) -> str:
    return f"documents/{number[1:5]}/employment/{number}.pdf"


def original(repo: DataRepo, number: str) -> Path | None:
    p = repo.file(path(number))
    return p if p.is_file() else None


def queue(repo: DataRepo, numbers: list[str]) -> str | None:
    return repo.jobs.enqueue(JOB, {"numbers": list(numbers)}) if numbers else None


def missing(repo: DataRepo) -> list[dict]:
    """The booked payslip files without an archived PDF (all of them: a job dropped while the module
    was off is made up for by the next one)."""
    return [r for r in C._payslip_files(repo) if r.get("number") and not original(repo, r["number"])]


def render(repo: DataRepo, members, rec: dict) -> bytes:
    e = C.employment(repo, rec["employment"]) if repo.has_data(f"{C.DIR}/{rec['employment']}.yaml") else None
    return documents.payslip(repo.settings, rec, C.person(repo, members, rec["person"]), number=rec["number"],
                             employment=e)


def render_each(repo: DataRepo, members, todo: list[dict]) -> dict[str, bytes]:
    return {r["number"]: render(repo, members, r) for r in todo}


def archive(repo: DataRepo, members, todo: list[dict], rendered: dict[str, bytes] | None = None) -> list[str]:
    """Write the PDFs (inside ``repo.write``); ``rendered`` from before the lock, else rendered here."""
    done = []
    for rec in todo:
        if original(repo, rec["number"]):
            continue
        data = (rendered or {}).get(rec["number"]) or render(repo, members, rec)
        dest = repo.file(path(rec["number"]))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        done.append(rec["number"])
    return done


def archive_payslips(repo: DataRepo, payload: dict, cfg=None) -> str:
    """Worker job: store the PDF of every booked payslip that has none yet (one commit per job)."""
    todo = missing(repo)
    if not todo:
        return "nothing to do"
    members = Members(repo)
    ahead = repo.ahead(lambda: render_each(repo, members, todo))   # rendered before the write lock
    with repo.write("Lohnabrechnungen archiviert [system]"):
        todo = missing(repo)   # again under the lock: another worker may have been faster
        done = archive(repo, members, todo, rendered=ahead.result())
        repo.pending_message = f"{len(done)} Lohnabrechnungen archiviert [system]"
    return f"{len(done)} Lohnabrechnungen archiviert"
