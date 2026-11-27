"""Cost centres / projects: the list in the settings (edited by the treasurer), the result per project
(also a section of ``GET /api/finance/reports``) with CSV export, and putting a booking on another
project (reversal plus new booking, see ``core/projects.py``)."""

from __future__ import annotations

import csv
import datetime as dt
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from ...core import projects as P
from ...core.i18n import _
from ...core.util import csv_cell, fiscal_year_by_label
from .. import serialize as S
from ..deps import Ctx, require
from ..schemas import Date, Money, Out, file

router = APIRouter(prefix="/api/finance", tags=["finance"])


class ProjectIn(BaseModel):
    key: str = ""      # empty: a new project, the key is made from the label
    label: str = ""
    active: bool = True


class ProjectsIn(BaseModel):
    projects: list[ProjectIn]


class ProjectMove(BaseModel):
    project: str = ""   # empty: no project
    date: str = ""      # empty: the booking's date while its period is open, else today
    reason: str = ""


class ProjectDef(Out):
    key: str
    label: str
    active: bool
    in_use: bool       # has bookings: can be closed, not removed


class ProjectList(Out):
    projects: list[ProjectDef]


class ProjectLine(Out):
    key: str | None
    label: str
    active: bool
    income: Money
    expenses: Money
    result: Money
    count: int


class ProjectReport(Out):
    """Income, expenses and result per project; ``none`` is what has no project, ``total`` all."""
    start: Date | None
    end: Date | None
    projects: list[ProjectLine]
    none: ProjectLine
    total: ProjectLine


class ProjectsView(ProjectReport):
    fy: str
    fys: list[str]


class Moved(Out):
    id: str
    storno: str
    message: str


def _line(line: dict) -> dict:
    return {**line, **{k: S.money(line[k]) for k in ("income", "expenses", "result")}}


def _report(ctx: Ctx, start: dt.date, end: dt.date) -> dict:
    r = P.results(ctx.ledger, ctx.settings, start, end)
    return {"start": S.date(r["start"]), "end": S.date(r["end"]), "projects": [_line(x) for x in r["projects"]],
            "none": _line(r["none"]), "total": _line(r["total"])}


def report_section(ctx: Ctx, start: dt.date, end: dt.date) -> dict | None:
    """The projects section of the annual accounts; None while there are no projects."""
    out = _report(ctx, start, end)
    return out if out["projects"] else None


def _period(ctx: Ctx, fy: str | None):
    labels = ctx.ledger.fiscal_years()
    label = fy if fy in labels else labels[0]
    start, end, label = fiscal_year_by_label(label, int(ctx.settings.get("fiscal_year_start_month", 1)))
    today = dt.date.today()
    return start, (today if start <= today < end else end), label, labels


@router.get("/projects", response_model=ProjectList)
def project_list(ctx: Ctx = Depends(require("finance.read"))):
    used = P.in_use(ctx.ledger)
    return {"projects": [{**p, "in_use": p["key"] in used} for p in P.defined(ctx.settings)]}


@router.put("/projects", response_model=ProjectList)
def project_save(body: ProjectsIn, ctx: Ctx = Depends(require("finance.write"))):
    with ctx.write("Projekte geändert"):
        P.save(ctx.repo, ctx.ledger, [r.model_dump() for r in body.projects])
    return project_list(ctx)


@router.get("/projects/results", response_model=ProjectsView)
def project_results(fy: str | None = None, ctx: Ctx = Depends(require("finance.read"))):
    """Result per project of a fiscal year (up to today while it runs)."""
    start, upto, label, labels = _period(ctx, fy)
    return {"fy": label, "fys": labels, **_report(ctx, start, upto)}


@router.get("/projects/results.csv", **file("text/csv"))
def project_results_csv(fy: str | None = None, ctx: Ctx = Depends(require("finance.read"))):
    start, upto, label, __ = _period(ctx, fy)
    r = P.results(ctx.ledger, ctx.settings, start, upto)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow([_("Projekt"), _("Bezeichnung"), _("Ertrag"), _("Aufwand"), _("Ergebnis"), _("Buchungen")])
    for line in [*r["projects"], r["none"], r["total"]]:
        w.writerow([csv_cell(line["key"] or ""), csv_cell(line["label"]), str(line["income"]), str(line["expenses"]),
                    str(line["result"]), line["count"]])
    name = f"projekte-{label.replace('/', '-')}.csv"
    return Response("﻿" + buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={name}"})


@router.post("/transactions/{txn_id}/project", status_code=201, response_model=Moved)
def txn_project(txn_id: str, body: ProjectMove, ctx: Ctx = Depends(require("finance.write"))):
    """Put a booking on another project: reversal and the same booking with the new project, one commit."""
    if not ctx.ledger.txn(txn_id):
        raise HTTPException(404)
    with ctx.write(f"Projekt von {txn_id} geändert"):
        storno, new = P.move(ctx.ledger, ctx.settings, txn_id, body.project, body.date or None, body.reason,
                             ctx.user["username"])
    return {"id": new, "storno": storno,
            "message": _("Buchung %(id)s mit %(storno)s storniert und als %(new)s neu gebucht.", id=txn_id,
                         storno=storno, new=new)}
