#!/usr/bin/env python3
"""Benchmark of the read paths on a synthetic association (run by hand, never in check.sh).

    .venv/bin/python scripts/bench.py                  # small: 300 members, 2.5k bookings, 6k events
    .venv/bin/python scripts/bench.py --size large     # 3,000 members, 30k bookings, 60k events
    .venv/bin/python scripts/bench.py --json out.json  # also as JSON

The data is generated with a fixed seed into the temp directory (from ``examples/data_dir``, the
German demo), opened with FastAPI's TestClient and timed per route: the first request after the
start, the median of the warm ones, and how much work one warm request does (ledger files checked,
ledger parses, event-log parses, member files read, member directory listings). Then a worker pass
that e-mails invoices (``smtp.dry_run``). Timings on a shared machine are noise of about ±30 %: read
them as orders of magnitude, and compare the counts. Why there is no cache across requests:
docs/ARCHITECTURE.md.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import resource
import shutil
import statistics
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIZES = {   # members, years of bookings, other bookings, events
    "small": (300, 4, 340, 6_000),
    "large": (3_000, 5, 3_000, 60_000),
}
FIRST = ["Anna", "Beat", "Carla", "Dario", "Erika", "Fritz", "Gabi", "Hans", "Ida", "Jonas", "Katrin", "Luca"]
LAST = ["Meier", "Müller", "Schmid", "Keller", "Weber", "Huber", "Steiner", "Fischer", "Brunner", "Gerber"]
PW = "demo-passwort-1"


def generate(target: Path, size: str, seed: int = 7) -> dict:
    """A copy of the demo with synthetic members, bookings and events added."""
    from zaeme.core import datafile
    from zaeme.core.util import scor_reference

    rnd = random.Random(seed)
    n_members, years, others, n_events = SIZES[size]
    shutil.copytree(ROOT / "examples" / "data_dir", target)
    first_year = 2026 - years
    ids = [f"M{i:04d}" for i in range(6, 6 + n_members)]
    for mid in ids:
        status = rnd.choices(["active", "resigning", "resigned"], [90, 3, 7])[0]
        m = {"id": mid, "first_name": rnd.choice(FIRST), "last_name": rnd.choice(LAST), "street": "Hauptstrasse",
             "house_no": str(rnd.randint(1, 120)), "postcode": str(rnd.randint(1000, 9999)), "city": "Bern",
             "country": "CH", "category": rnd.choice(["aktiv", "passiv", "jugend"]), "status": status,
             "joined": f"{first_year - rnd.randint(0, 10)}-01-01"}
        if rnd.random() < 0.8:
            m["email"] = f"{mid.lower()}@example.ch"
        if status != "active":
            m["left"] = f"{rnd.randint(first_year, 2026)}-12-31"
        (target / "members" / f"{mid}.yaml").write_text(datafile.dumps(m), encoding="utf-8")
    receivable = "Assets:1100-Forderungen-Mitglieder"
    with (target / "ledger" / "accounts.beancount").open("a", encoding="utf-8") as fh:
        for mid in ids:
            fh.write(f'\n2000-01-01 open {receivable}:{mid} CHF\n  name: "{mid}"\n')
    txns, unpaid = 0, []
    for year in range(first_year, 2026):
        lines, voucher, inv_no = [], 0, 0
        for mid in ids:
            voucher += 1
            inv_no += 1
            number = f"R{year}-{inv_no:04d}"
            ref = scor_reference(number.replace("R", "").replace("-", ""))
            lines.append(f'{year}-02-01 * "{mid}" "Mitgliederbeitrag {year}" #rechnung\n  id: "{year}-{voucher:04d}"\n'
                         f'  kind: "invoice"\n  invoice: "{number}"\n  member: "{mid}"\n  reference: "{ref}"\n'
                         f'  due: "{year}-03-31"\n  {receivable}:{mid}  50.00 CHF\n'
                         f'  Income:3000-Mitgliederbeitraege  -50.00 CHF\n')
            txns += 1
            if rnd.random() < 0.8:
                voucher += 1
                lines.append(f'{year}-03-{rnd.randint(1, 28):02d} * "Zahlung {number}"\n  id: "{year}-{voucher:04d}"\n'
                             f'  kind: "payment"\n  invoice: "{number}"\n  member: "{mid}"\n'
                             f'  Assets:1020-Bank  50.00 CHF\n  {receivable}:{mid}  -50.00 CHF\n')
                txns += 1
            elif year == 2025:
                unpaid.append((number, mid))
        for __ in range(others // years):
            voucher += 1
            amount = f"{rnd.randint(5, 900)}.{rnd.randint(0, 99):02d}"
            lines.append(f'{year}-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d} * "Material"\n'
                         f'  id: "{year}-{voucher:04d}"\n  Expenses:4400-Material  {amount} CHF\n'
                         f'  Assets:1020-Bank  -{amount} CHF\n')
            txns += 1
        (target / "ledger" / "years" / f"{year}.beancount").write_text("".join(f"\n{x}" for x in lines), encoding="utf-8")
    log = target / "log"
    log.mkdir(exist_ok=True)
    per_year = n_events // years
    for year in range(first_year, 2026):
        with (log / f"{year}.jsonl").open("a", encoding="utf-8") as fh:
            for i in range(per_year):
                mid = rnd.choice(ids)
                ts = f"{year}-{rnd.randint(1, 12):02d}-{rnd.randint(1, 28):02d}T10:00:00+01:00"
                e = {"id": f"{year}{i:07x}"[-12:], "ts": ts, "kind": "mail", "user": "system", "member": mid,
                     "subject": f"Mitgliederbeitrag {year}", "sent": ts, "message_id": f"<{year}.{i}@example.ch>"}
                fh.write(json.dumps(e, sort_keys=True) + "\n")
    with (log / "2025.jsonl").open("a", encoding="utf-8") as fh:
        for i, (number, mid) in enumerate(unpaid):
            e = {"id": f"r{i:011x}", "ts": "2025-05-01T10:00:00+01:00", "kind": "reminder", "user": "anna",
                 "invoice": number, "member": mid, "level": 1, "date": "2025-05-01", "due": "2025-05-21",
                 "fee": "0.00", "batch": "bench"}
            fh.write(json.dumps(e, sort_keys=True) + "\n")
    return {"members": n_members + 5, "transactions": txns, "events": per_year * years + len(unpaid),
            "invoice": f"R2025-0001", "member": ids[0]}


class Counts:
    """Counts the work done: patched into the classes, so it works on older code too."""

    def __init__(self):
        self.n: Counter = Counter()

    def wrap(self, owner, name: str, label: str, when=None):
        original = getattr(owner, name, None)
        if original is None:
            return
        counts = self.n

        def counting(*args, **kw):
            if when is None or when(*args, **kw):
                counts[label] += 1
            return original(*args, **kw)
        setattr(owner, name, counting)

    def install(self):
        from beancount import loader
        from zaeme.core import events, ledger, members, repo

        self.wrap(ledger.Ledger, "_key", "ledger checks")
        self.wrap(loader, "load_file", "ledger parses")
        self.wrap(events, "_parse" if hasattr(events, "_parse") else "query", "event-log parses")
        self.wrap(repo.DataRepo, "read_data", "member files", when=lambda self, *parts, **kw: parts[:1] == ("members",))
        self.wrap(members.Members, "all", "member listings")


def rss_mb() -> float:
    try:
        pages = int(Path("/proc/self/statm").read_text().split()[1])
        return pages * os.sysconf("SC_PAGE_SIZE") / 2**20
    except OSError:
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def bench(path: Path, info: dict, runs: int) -> dict:
    from fastapi.testclient import TestClient
    from zaeme.api.app import create_app
    from zaeme.config import Config

    counts = Counts()
    counts.install()
    t0 = time.perf_counter()
    app = create_app(Config(data_dir=path))
    start = time.perf_counter() - t0
    board, member = TestClient(app, base_url="http://localhost"), TestClient(app, base_url="http://localhost")
    for c, name in ((board, "anna"), (member, "erika")):
        csrf = c.get("/api/session").json()["csrf"]
        assert c.post("/api/auth/login", json={"username": name, "password": PW},
                      headers={"X-CSRF-Token": csrf}).status_code == 200, name
    routes = [
        ("board", "/api/dashboard"), ("member", "/api/me"), ("member", "/api/dashboard"),
        ("board", "/api/members"), ("board", f"/api/members/{info['member']}"),
        ("board", "/api/finance/journal?fy=2025"), ("board", "/api/finance/reports"),
        ("board", "/api/invoices"), ("board", f"/api/invoices/{info['invoice']}"),
        ("board", "/api/reminders"), ("board", "/api/donations"),
    ]
    out = {"start_s": round(start, 3), "routes": []}
    for who, url in routes:
        c = board if who == "board" else member
        times = []
        for i in range(runs + 1):
            counts.n.clear()
            t = time.perf_counter()
            r = c.get(url)
            times.append(time.perf_counter() - t)
            assert r.status_code == 200, (url, r.status_code, r.text[:200])
        out["routes"].append({"route": url, "as": who, "first_ms": round(times[0] * 1000, 1),
                              "median_ms": round(statistics.median(times[1:]) * 1000, 1),
                              "work": dict(counts.n), "bytes": len(r.content)})
    out["rss_mb"] = round(rss_mb(), 1)
    out["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    out["worker"] = bench_worker(path, counts)
    return out


def bench_worker(path: Path, counts: Counts, n: int = 40) -> dict:
    """A worker pass that e-mails ``n`` invoices with their PDF (dry run: written to .zaeme/outbox/)."""
    from zaeme.config import Config
    from zaeme.core.ledger import Ledger
    from zaeme.core.members import Members
    from zaeme.core.repo import DataRepo
    from zaeme.modules.mail import core as mail
    from zaeme_worker.main import run_once

    repo = DataRepo(path)
    cfg = Config(data_dir=path, smtp={"dry_run": True, "sender": "verein@example.ch"})
    run_once(repo, cfg)   # the scheduled jobs (housekeeping …) first, so the pass below is the mails alone
    members = Members(repo)
    invs = [i for i in Ledger(repo).invoices() if i.open_amount > 0][:n]
    for inv in invs:
        mail.queue_invoice(repo, inv, members.get(inv.member_id) or {"id": inv.member_id, "email": "x@example.ch"})
    counts.n.clear()
    t = time.perf_counter()
    results = run_once(repo, cfg)
    took = time.perf_counter() - t
    jobs = sum(1 for __, r in results if "dry-run" in str(r))
    return {"mails": jobs, "total_s": round(took, 2), "per_mail_ms": round(took * 1000 / max(jobs, 1), 1),
            "work": dict(counts.n)}


def report(size: str, info: dict, res: dict) -> str:
    lines = [f"Size {size}: {info['members']} members, {info['transactions']} bookings, {info['events']} events",
             f"create_app(): {res['start_s']} s; RSS {res['rss_mb']} MB (peak {res['peak_rss_mb']} MB)", "",
             f"{'route':<34} {'as':<7} {'first':>8} {'median':>8}  work per warm request"]
    for r in res["routes"]:
        work = ", ".join(f"{k} {v}" for k, v in sorted(r["work"].items())) or "-"
        lines.append(f"{r['route']:<34} {r['as']:<7} {r['first_ms']:>6} ms {r['median_ms']:>6} ms  {work}")
    w = res["worker"]
    work = ", ".join(f"{k} {v}" for k, v in sorted(w["work"].items()))
    lines += ["", f"worker: {w['mails']} invoice mails in {w['total_s']} s ({w['per_mail_ms']} ms each); {work}"]
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--size", choices=sorted(SIZES), default="small")
    p.add_argument("--runs", type=int, default=5, help="warm requests per route (default 5)")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--json", help="also write the results to this file")
    p.add_argument("--keep", action="store_true", help="keep the generated data directory")
    args = p.parse_args(argv)
    tmp = Path(tempfile.mkdtemp(prefix="zaeme-bench-"))
    os.environ["ZAEME_CONFIG"] = str(tmp / "none.yaml")    # never the developer's config/zaeme.yaml or .env
    os.environ["ZAEME_ENV_FILE"] = str(tmp / "none.env")
    try:
        info = generate(tmp / "data", args.size, args.seed)
        res = bench(tmp / "data", info, args.runs)
        print(report(args.size, info, res))
        if args.json:
            Path(args.json).write_text(json.dumps({"size": args.size, **info, **res}, indent=1))
    finally:
        if args.keep:
            print(f"\ndata: {tmp / 'data'}", file=sys.stderr)
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
