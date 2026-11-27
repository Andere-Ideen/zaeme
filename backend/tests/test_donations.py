"""Module "donations": donors, donations booked in the ledger, yearly donation receipts as PDF."""

import datetime as dt
import shutil
import subprocess
from decimal import Decimal

import pytest

from test_core import pdf_pages
from zaeme.core import events
from zaeme.core import modules as M
from zaeme.core.ledger import Ledger
from zaeme.core.members import Members
from zaeme.core.setup import create_association
from zaeme.modules.donations import archive as A
from zaeme.modules.donations import core as D
from zaeme.modules.donations import receipt
from zaeme.modules.donations import tasks

TODAY = dt.date.today()
YEAR = TODAY.year


def pdf_text(data: bytes, tmp_path) -> str | None:
    if not shutil.which("pdftotext"):
        return None
    (tmp_path / "r.pdf").write_bytes(data)
    return subprocess.run(["pdftotext", str(tmp_path / "r.pdf"), "-"], capture_output=True, text=True).stdout


@pytest.fixture
def setup(repo):
    members, ledger = Members(repo), Ledger(repo)
    with repo.write("Mitglied"):
        members.create({"first_name": "Anna", "last_name": "Muster", "postcode": "3000"})
    return members, ledger


def bank(ledger):
    return ledger.by_number("1020")


# ---------------------------------------------------------------- core

def test_donor_records_and_checks(repo):
    with repo.write("Spender"):
        d = D.create(repo, {"first_name": " Gertrud ", "last_name": "Gönner", "country": "de", "language": "FR"})
        firm = D.create(repo, {"organisation": "Bäckerei Beck AG"})
    assert d["id"] == "D0001" and d["first_name"] == "Gertrud" and d["country"] == "DE" and d["language"] == "fr"
    assert firm["id"] == "D0002" and firm["country"] == "CH" and D.donor_name(firm) == "Bäckerei Beck AG"
    assert [x["id"] for x in D.records(repo)] == ["D0002", "D0001"]   # by name
    assert D.get(repo, "D0001")["last_name"] == "Gönner" and D.get(repo, "../settings") is None
    with repo.write("Änderung"):
        d, changed = D.update(repo, d, {"city": "Bern", "first_name": "Gertrud"})
    assert changed == ["city"] and D.get(repo, "D0001")["city"] == "Bern"
    for bad, message in (({"first_name": "Nur Vorname"}, "Nachnamen"), ({"last_name": "X", "email": "nope"}, "E-Mail"),
                         ({"last_name": "X", "country": "Schweiz"}, "zweistelligen"), ({"last_name": "X" * 201}, "zu lang")):
        with pytest.raises(ValueError, match=message):
            with repo.write("x"):
                D.create(repo, bad)
    assert len(D.records(repo)) == 2


def test_book_donations_in_the_ledger(repo, setup):
    members, ledger = setup
    with repo.write("Spender"):
        d = D.create(repo, {"last_name": "Gönner"})
    with repo.write("Spenden"):
        first = D.book(ledger, repo.settings, d["id"], "Gönner", date=TODAY, amount="50", money_account=bank(ledger),
                       user="beat")
        second = D.book(ledger, repo.settings, "M0001", "Anna Muster", date=TODAY, amount="1'200.50",
                        money_account=bank(ledger), text="  Spende   Konzert ", user="beat")
    t = ledger.txn(first)
    assert t.kind == "donation" and t.meta["donor"] == "D0001" and "member" not in t.meta and t.narration == "Spende"
    assert t.payee == "Gönner" and ledger.account_balance(D.income_account(ledger)) == Decimal("-1250.50")
    assert ledger.txn(second).meta["member"] == "M0001" and ledger.txn(second).narration == "Spende Konzert"
    xs = D.donations(ledger, YEAR)
    assert [(x.donor, x.amount, x.money) for x in xs] == [("D0001", Decimal("50.00"), bank(ledger)),
                                                          ("M0001", Decimal("1200.50"), bank(ledger))]
    assert D.years(ledger) == [YEAR]
    # a wrong donation is reversed and no longer counts
    with repo.write("Storno"):
        ledger.reverse(first, reason="falsch")
    assert [x.id for x in D.donations(ledger)] == [second]
    assert [x.id for x in D.donations(ledger, donor="D0001", reversed_too=True)] == [first]
    assert D.personal_data(ledger, "M0001")[0]["amount"] == "1200.50" and D.personal_data(ledger, "") == []


@pytest.mark.parametrize("change, message", [
    ({"donor": "X1"}, "Spender"),
    ({"date": TODAY + dt.timedelta(days=1)}, "Zukunft"),
    ({"date": ""}, "Datum"),
    ({"amount": "0"}, "grösser als 0"),
    ({"amount": "2000000"}, "zu gross"),
    ({"money_account": "Income:3100-Spenden-Und-Goennerbeitraege"}, "Geldkonto"),
    ({"account": "Expenses:4000-Aufwand-Anlaesse"}, "Ertragskonto"),
    ({"text": "x" * 201}, "zu lang"),
    ({"project": "gibtsnicht"}, "Projekt"),
])
def test_book_checks_its_input(repo, setup, change, message):
    members, ledger = setup
    args = {"donor": "M0001", "date": TODAY, "amount": "10", "money_account": bank(ledger), "account": "", "text": "",
            "project": ""} | change
    with pytest.raises(ValueError, match=message):
        with repo.write("x"):
            D.book(ledger, repo.settings, args.pop("donor"), "Anna", user="x", **args)
    assert not D.donations(ledger)


def test_project_and_other_income_account(repo, setup):
    members, ledger = setup
    with repo.write("Projekt"):
        repo.save_settings({**repo.settings, "projects": [{"key": "konzert", "label": "Konzert"}]})
    with repo.write("Spende"):
        txn = D.book(ledger, repo.settings, "M0001", "Anna", date=TODAY, amount="20", money_account=bank(ledger),
                     account=ledger.by_number("3200"), project="konzert")
    x = D.donations(ledger)[0]
    assert x.id == txn and x.project == "konzert" and x.account == ledger.by_number("3200")


def test_income_account_falls_back_to_3100(repo, ledger):
    assert D.income_account(ledger) == ledger.by_number("3100")
    assert ledger.account(D.income_account(ledger)).role == "donations"


def test_by_donor_minimum_and_sorting(repo, setup):
    members, ledger = setup
    with repo.write("Spender"):
        d = D.create(repo, {"last_name": "Gönner", "postcode": "1000"})
    with repo.write("Spenden"):
        for donor, amount in (("M0001", 30), (d["id"], 80), ("M0001", 40)):
            D.book(ledger, repo.settings, donor, "x", date=TODAY, amount=amount, money_account=bank(ledger))
    rows = D.by_donor(repo, members, ledger, YEAR)
    assert [(r.donor, r.total, len(r.donations)) for r in rows] == [("D0001", Decimal("80.00"), 1), ("M0001", Decimal("70.00"), 2)]
    assert rows[1].name == "Anna Muster"
    assert [r.donor for r in D.by_donor(repo, members, ledger, YEAR, minimum="75")] == ["D0001"]
    assert [r.donor for r in D.by_donor(repo, members, ledger, YEAR, donor_ids=["M0001"])] == ["M0001"]
    assert D.by_donor(repo, members, ledger, YEAR - 1) == []


def test_delete_donor_only_after_retention(repo, setup):
    members, ledger = setup
    with repo.write("Spender"):
        old = D.create(repo, {"last_name": "Alt"})
        new = D.create(repo, {"last_name": "Neu"})
    assert D.delete_after(ledger, repo.settings, new["id"]) is None
    with repo.write("Löschen"):
        D.delete(repo, ledger, repo.settings, new)
    assert D.get(repo, new["id"]) is None
    with repo.write("Spende"):
        D.book(ledger, repo.settings, old["id"], "Alt", date=TODAY, amount=5, money_account=bank(ledger))
    after = D.delete_after(ledger, repo.settings, old["id"])
    assert after.year == YEAR + 5
    with pytest.raises(ValueError, match="Aufbewahrungsfrist"):
        with repo.write("x"):
            D.delete(repo, ledger, repo.settings, old)
    with repo.write("Später"):
        D.delete(repo, ledger, repo.settings, old, today=after + dt.timedelta(days=1))
    assert D.records(repo) == [] and D.donations(ledger)[0].payee == "Alt"   # the booking keeps the name


def test_receipt_pdf(repo, setup, tmp_path):
    members, ledger = setup
    with repo.write("Einstellungen"):
        repo.save_settings({**repo.settings, "donation_exemption": "Steuerbefreit seit 2020.", "donation_signer": "Beat, Kassier"})
    with repo.write("Spender"):
        firm = D.create(repo, {"organisation": "Beck AG", "first_name": "Hans", "last_name": "Beck", "street": "Weg"})
    with repo.write("Spenden"), ledger.batch():
        for i in range(30):   # more than one page
            D.book(ledger, repo.settings, firm["id"], "Beck AG", date=TODAY, amount=10 + i, money_account=bank(ledger))
        D.book(ledger, repo.settings, "M0001", "Anna", date=TODAY, amount=25, money_account=bank(ledger))
    items = D.by_donor(repo, members, ledger, YEAR)
    assert [i.donor for i in items] == ["D0001", "M0001"]   # no postcode first
    assert receipt.recipient_lines(items[0].record, "x")[:3] == ["Beck AG", "Hans Beck", "Weg"]
    one = receipt.render(repo.settings, [items[1]])
    assert one.startswith(b"%PDF") and pdf_pages(one) == 1
    batch = receipt.render(repo.settings, items, cover=True)
    assert pdf_pages(batch) == 1 + 2 + 1
    assert pdf_pages(receipt.render(repo.settings, [])) == 1
    text = pdf_text(one, tmp_path)
    if text is not None:
        assert f"Spendenbestätigung {YEAR}" in text and "Steuerbefreit seit 2020." in text and "Beat, Kassier" in text
        assert "ohne Gegenleistung" in text and "25.00 CHF" in text


def test_issue_receipts_and_reissue_after_a_correction(repo, setup, tmp_path):
    members, ledger = setup
    with repo.write("Spender"):
        D.create(repo, {"last_name": "Gönner", "postcode": "8000"})
    with repo.write("Spenden"), ledger.batch():
        first = D.book(ledger, repo.settings, "D0001", "Gönner", date=TODAY, amount="50", money_account=bank(ledger))
        D.book(ledger, repo.settings, "D0001", "Gönner", date=TODAY, amount="70", money_account=bank(ledger))
        D.book(ledger, repo.settings, "M0001", "Anna", date=TODAY, amount="20", money_account=bank(ledger))
    with repo.write("Ausstellen"):
        new = A.issue(repo, ledger, members, YEAR, minimum=30, user="beat")
    assert [(r.number, r.total, r.replaces) for r in new] == [(f"{YEAR}-D0001", Decimal("120.00"), None)]
    assert not A.original(repo, new[0].number)   # the worker archives it
    with repo.write("Ausstellen"):
        new = A.issue(repo, ledger, members, YEAR, user="beat")
    assert [r.number for r in new] == [f"{YEAR}-M0001"]                 # D0001 still matches the books
    with repo.write("Nochmals"):
        assert A.issue(repo, ledger, members, YEAR) == []
    log = events.query(repo, A.EVENT)
    assert log[1]["member"] == "M0001" and "member" not in log[0] and log[0]["user"] == "beat"
    # the worker stores each PDF once
    with repo.write("Archiv"):
        assert A.archive(repo, ledger, members, A.missing(repo)) == [f"{YEAR}-D0001", f"{YEAR}-M0001"]
    stored = A.original(repo, f"{YEAR}-D0001")
    assert stored == repo.file(f"documents/{YEAR}/donations/{YEAR}-D0001.pdf") and A.missing(repo) == []
    issued = stored.read_bytes()
    # a reversal makes the receipt outdated; printing it again gives the very same PDF
    with repo.write("Storno"):
        ledger.reverse(first, reason="falsch")
    rs = A.mark(ledger, A.log(repo, YEAR))
    assert [(r.number, r.outdated) for r in rs] == [(f"{YEAR}-D0001", True), (f"{YEAR}-M0001", False)]
    assert A.pdf_of(repo, ledger, members, rs[0]) == issued
    text = pdf_text(A.render(repo, ledger, members, [rs[0]]), tmp_path)
    if text is not None:   # rendered again from the event: as issued, with the reversed donation
        assert "120.00 CHF" in text and f"Nr. {YEAR}-D0001" in text and "Entwurf" not in text
    with repo.write("Archiv"):
        assert A.archive(repo, ledger, members, rs) == []                 # never overwritten
    # the reissue gets a new number and replaces the old receipt
    with repo.write("Neu"):
        new = A.issue(repo, ledger, members, YEAR, donor_ids=["D0001"], day=TODAY)
    assert [(r.number, r.total, r.replaces, len(r.donations)) for r in new] == [
        (f"{YEAR}-D0001-2", Decimal("70.00"), f"{YEAR}-D0001", 1)]
    rs = A.mark(ledger, A.log(repo, YEAR, "D0001"))
    assert [(r.number, r.replaced_by, r.outdated) for r in rs] == [
        (f"{YEAR}-D0001", f"{YEAR}-D0001-2", False), (f"{YEAR}-D0001-2", None, False)]
    assert A.current(rs, YEAR, "D0001").number == f"{YEAR}-D0001-2" and A.find(repo, f"{YEAR}-D0001").replaced_by
    assert A.find(repo, "../x") is None and A.find(repo, f"{YEAR}-D0009") is None
    assert stored.read_bytes() == issued
    # a draft says so
    text = pdf_text(receipt.render(repo.settings, D.by_donor(repo, members, ledger, YEAR, donor_ids=["M0001"])), tmp_path)
    if text is not None:
        assert "Entwurf, noch nicht ausgestellt" in text


def test_issue_checks_the_date_and_skips_broken_events(repo, setup):
    members, ledger = setup
    with repo.write("Spende"):
        D.book(ledger, repo.settings, "M0001", "Anna", date=TODAY, amount="20", money_account=bank(ledger))
    for day, message in ((TODAY + dt.timedelta(days=1), "Zukunft"), (dt.date(YEAR - 1, 12, 31), "vor dem Spendenjahr")):
        with pytest.raises(D.DonationError, match=message), repo.write("x"):
            A.issue(repo, ledger, members, YEAR, day=day)
    assert A.log(repo) == []
    (repo.path / "log").mkdir(exist_ok=True)
    with (repo.path / "log" / f"{YEAR}.jsonl").open("a") as f:   # hand-edited lines
        f.write('{"kind": "donation-receipt", "number": "../../x", "donor": "M0001", "year": 2026, "date": "2026-01-01"}\n')
        f.write('{"kind": "donation-receipt", "number": "2026-M0001", "year": "zwei"}\n')
    assert A.log(repo) == []
    # a number used by a broken line (or an orphaned PDF) is never given again
    with (repo.path / "log" / f"{YEAR}.jsonl").open("a") as f:
        f.write(f'{{"kind": "donation-receipt", "number": "{YEAR}-M0001", "donor": "M0001"}}\n')
    repo.file(A.path(f"{YEAR}-M0001-2")).parent.mkdir(parents=True, exist_ok=True)
    repo.file(A.path(f"{YEAR}-M0001-2")).write_bytes(b"%PDF")
    with repo.write("Ausstellen"):
        assert [r.number for r in A.issue(repo, ledger, members, YEAR)] == [f"{YEAR}-M0001-3"]
    assert A.path("2026-D0001-2") == "documents/2026/donations/2026-D0001-2.pdf"
    assert A.number_for(2026, "M0001", 1) == "2026-M0001" and A.number_for(2026, "M0001", 3) == "2026-M0001-3"


def test_off_for_new_associations(tmp_path):
    repo, *__ = create_association(tmp_path / "neu", name="Neu", first_name="A", last_name="B")
    assert "donations" not in M.enabled(repo.settings)
    assert M.MODULES["donations"].requires == ()


# ---------------------------------------------------------------- API

def test_demo_overview(client_for):
    beat = client_for("beat")
    data = beat.get("/api/donations").json()
    assert data["year"] == YEAR and data["total"] == "750.00" and data["exemption"] is True
    assert [(r["donor"], r["total"], r["member"]) for r in data["rows"]] == [
        ("M0001", "100.00", True), ("D0002", "150.00", False), ("D0001", "500.00", False)]
    assert data["donations"][0]["name"] == "Bäckerei Beck AG"
    assert {"M0004", "D0001"} <= {p["id"] for p in data["choices"]}
    assert data["income_account"] == "Income:3100-Spenden-Und-Goennerbeitraege" and data["money_accounts"]
    # the auditor reads the list, without the booking form
    carla = client_for("carla").get("/api/donations").json()
    assert carla["total"] == "750.00" and carla["choices"] == [] and carla["money_accounts"] == []
    assert client_for("beat").get(f"/api/donations?year={YEAR - 1}").json()["rows"] == []
    assert beat.get("/api/donations?year=12").status_code == 404


def test_book_reverse_and_donor_flow(client_for, demo):
    beat = client_for("beat")
    r = beat.post("/api/donations", {"donor": "D0001", "amount": "75", "money": "Assets:1020-Bank", "date": TODAY.isoformat(),
                                     "text": "Zweite Spende", "project": "konzert"})
    assert r.status_code == 201, r.text
    txn = r.json()["id"]
    assert "Gertrud Gönner" in r.json()["message"] and demo.history()[0]["subject"].startswith("Spende von D0001 gebucht")
    view = beat.get("/api/donations/donors/D0001").json()
    assert view["years"][0] == {"year": YEAR, "count": 2, "total": "575.00", "receipt": None, "outdated": False}
    assert view["member"] is False and view["receipts"] == []
    assert view["donations"][0]["project_label"] == "Jahreskonzert" and not view["deletable"] and view["delete_after"]
    assert view["history"]
    assert beat.post(f"/api/finance/transactions/{txn}/reverse", {"reason": "doppelt"}).status_code == 201
    view = beat.get("/api/donations/donors/D0001").json()
    assert view["years"][0]["total"] == "500.00" and view["donations"][0]["reversed_by"]
    assert beat.post("/api/donations", {"donor": "D0099", "amount": "5", "money": "Assets:1020-Bank"}).status_code == 422
    assert beat.post("/api/donations", {"donor": "D0001", "amount": "5", "money": "Assets:1100-Forderungen-Mitglieder"}).status_code == 422
    # external donors: create, change, delete (only without recent donations)
    r = beat.post("/api/donations/donors", {"first_name": "Lea", "last_name": "Neu", "email": "lea@example.ch"})
    assert r.status_code == 201 and r.json()["donor"]["id"] == "D0003"
    r = beat.put("/api/donations/donors/D0003", {"first_name": "Lea", "last_name": "Neu", "city": "Thun"})
    assert r.status_code == 200 and r.json()["donor"]["city"] == "Thun" and r.json()["donor"]["email"] == ""
    assert beat.post("/api/donations/donors", {"first_name": "Ohne"}).status_code == 422
    rows = beat.get("/api/donations/donors").json()["rows"]
    assert [d["id"] for d in rows] == ["D0002", "D0001", "D0003"] and rows[1]["last_donation"]
    assert beat.delete("/api/donations/donors/D0001").status_code == 422
    assert beat.delete("/api/donations/donors/D0003").status_code == 200
    assert beat.get("/api/donations/donors/D0003").status_code == 404
    assert beat.put("/api/donations/donors/M0001", {"last_name": "X"}).status_code == 404
    assert beat.delete("/api/donations/donors/..%2Fsettings").status_code == 404
    member = beat.get("/api/donations/donors/M0001").json()
    assert member["member"] is True and member["donor"]["name"] == "Anna Muster" and member["history"] == []
    assert member["donor"]["note"] == "" and not member["deletable"]


def test_receipts(client_for):
    beat, carla = client_for("beat"), client_for("carla")
    r = beat.get(f"/api/donations/receipt.pdf?donor=D0001&year={YEAR}")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"
    assert f"spendenbestaetigung-{YEAR}-D0001-entwurf.pdf" in r.headers["content-disposition"]   # not issued yet
    assert beat.get(f"/api/donations/receipt.pdf?donor=D0001&year={YEAR - 1}").status_code == 404
    assert pdf_pages(carla.get(f"/api/donations/receipts.pdf?year={YEAR}").content) == 1   # none issued: one page
    assert beat.post("/api/donations/receipts", {"year": YEAR}).status_code == 200
    batch = carla.get(f"/api/donations/receipts.pdf?year={YEAR}")
    assert batch.status_code == 200 and pdf_pages(batch.content) == 4   # cover and three receipts
    assert pdf_pages(beat.get(f"/api/donations/receipts.pdf?year={YEAR}&minimum=200").content) == 2
    # a member gets their own receipt, nobody else's
    anna = client_for("anna")
    me = anna.get("/api/me").json()
    assert me["donations"] == [{"year": YEAR, "count": 1, "total": "100.00", "receipt": f"{YEAR}-M0001", "outdated": False}]
    dario = client_for("dario")
    assert dario.get("/api/me").json()["donations"] == []
    assert dario.get(f"/api/donations/receipt.pdf?donor=M0004&year={YEAR}").status_code == 404
    for url in (f"/api/donations/receipt.pdf?donor=M0001&year={YEAR}", f"/api/donations/receipts.pdf?year={YEAR}"):
        assert dario.get(url).status_code == 403
    export = anna.get("/api/me/export.json").json()
    assert export["donations"][0]["amount"] == "100.00"
    assert [e["number"] for e in export["events"] if e["kind"] == "donation-receipt"] == [f"{YEAR}-M0001"]


def test_issue_archive_and_reissue(client_for, demo):
    beat, carla, anna = client_for("beat"), client_for("carla"), client_for("anna")
    r = beat.post("/api/donations/receipts", {"year": YEAR, "date": TODAY.isoformat()})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["issued"] == [f"{YEAR}-M0001", f"{YEAR}-D0002", f"{YEAR}-D0001"] and out["batch"]
    assert out["message"] == "Spendenbestätigungen ausgestellt: 3."
    assert demo.history()[0]["subject"] == f"Spendenbestätigungen {YEAR} ausgestellt [beat]"
    assert [j.payload["numbers"] for j in demo.jobs.pending() if j.kind == A.JOB] == [out["issued"]]
    again = beat.post("/api/donations/receipts", {"year": YEAR}).json()
    assert again["issued"] == [] and again["batch"] is None and "stimmen" in again["message"]
    # until the worker has run, the same letter is rendered from the issue log
    r = beat.get(f"/api/donations/receipt.pdf?donor=D0001&year={YEAR}")
    assert r.status_code == 200 and f"spendenbestaetigung-{YEAR}-D0001.pdf" in r.headers["content-disposition"]
    assert tasks.archive_receipts(demo, {}) == "3 Spendenbestätigungen archiviert"
    assert demo.history()[0]["subject"] == "3 Spendenbestätigungen archiviert [system]"
    assert tasks.archive_receipts(demo, {}) == "nothing to do"
    stored = A.original(demo, f"{YEAR}-D0001").read_bytes()
    assert beat.get(f"/api/donations/receipt.pdf?donor=D0001&year={YEAR}").content == stored
    data = beat.get("/api/donations").json()
    assert {r["donor"]: (r["receipt"], r["outdated"]) for r in data["rows"]}["D0001"] == (f"{YEAR}-D0001", False)
    assert all(x["archived"] for x in data["receipts"]) and data["receipts"][0]["count"] == 1
    # a reversal: the receipt is outdated, but printing it again gives the archived PDF
    txn = next(x["id"] for x in data["donations"] if x["donor"] == "D0001")
    assert beat.post(f"/api/finance/transactions/{txn}/reverse", {"reason": "falsch"}).status_code == 201
    assert beat.post("/api/donations", {"donor": "D0001", "amount": "400", "money": "Assets:1020-Bank"}).status_code == 201
    data = beat.get("/api/donations").json()
    assert {r["donor"]: (r["receipt"], r["outdated"]) for r in data["rows"]}["D0001"] == (f"{YEAR}-D0001", True)
    assert beat.get(f"/api/donations/receipt.pdf?donor=D0001&year={YEAR}").content == stored
    # reissued: a new number in place of the old one, which stays as it went out
    out = beat.post("/api/donations/receipts", {"year": YEAR, "donors": ["D0001"]}).json()
    assert out["issued"] == [f"{YEAR}-D0001-2"] and "anstelle einer veralteten" in out["message"]
    view = beat.get("/api/donations/donors/D0001").json()
    assert view["years"][0]["receipt"] == f"{YEAR}-D0001-2" and not view["years"][0]["outdated"]
    assert [(x["number"], x["replaces"], x["replaced_by"], x["total"]) for x in view["receipts"]] == [
        (f"{YEAR}-D0001-2", f"{YEAR}-D0001", None, "400.00"), (f"{YEAR}-D0001", None, f"{YEAR}-D0001-2", "500.00")]
    r = beat.get(f"/api/donations/receipt.pdf?donor=D0001&year={YEAR}")
    assert f"{YEAR}-D0001-2.pdf" in r.headers["content-disposition"] and r.content != stored
    assert carla.get(f"/api/donations/receipt.pdf?donor=D0001&number={YEAR}-D0001").content == stored
    assert beat.get(f"/api/donations/receipt.pdf?donor=D0002&number={YEAR}-D0001").status_code == 404
    # printing: the receipts standing (cover + 3), or one issue run (cover + 1)
    assert pdf_pages(carla.get(f"/api/donations/receipts.pdf?year={YEAR}").content) == 4
    assert pdf_pages(carla.get(f"/api/donations/receipts.pdf?year={YEAR}&batch={out['batch']}").content) == 2
    # a member gets their own receipts by number, nobody else's
    assert anna.get(f"/api/donations/receipt.pdf?donor=M0001&number={YEAR}-M0001").status_code == 200
    dario = client_for("dario")
    assert dario.get(f"/api/donations/receipt.pdf?donor=M0001&number={YEAR}-M0001").status_code == 403
    assert dario.get(f"/api/donations/receipt.pdf?donor=M0004&number={YEAR}-M0001").status_code == 404


def test_issue_checks_input(client_for, demo):
    beat = client_for("beat")
    tomorrow = (TODAY + dt.timedelta(days=1)).isoformat()
    for body, status in (({"year": YEAR, "date": tomorrow}, 422), ({"year": YEAR, "date": "gestern"}, 422),
                         ({"year": YEAR, "minimum": "viel"}, 422), ({"year": 12}, 404),
                         ({"year": YEAR + 1}, 422)):   # dated before its year
        assert beat.post("/api/donations/receipts", body).status_code == status, body
    assert A.log(demo) == []
    r = beat.post("/api/donations/receipts?lang=fr", {"year": YEAR, "date": tomorrow})
    assert r.json()["message"] == "La date de l'attestation est dans le futur."


def test_permissions_and_csrf(client_for):
    carla, dario, erika = client_for("carla"), client_for("dario"), client_for("erika")
    for c in (dario, erika):
        assert c.get("/api/donations").status_code == 403
    for c in (carla, dario, erika):   # no member list for auditors and plain members, no bookings
        assert c.get("/api/donations/donors").status_code == 403
        assert c.get("/api/donations/donors/D0001").status_code == 403
        assert c.post("/api/donations", {"donor": "D0001", "amount": "5", "money": "Assets:1020-Bank"}).status_code == 403
        assert c.post("/api/donations/donors", {"last_name": "X"}).status_code == 403
        assert c.put("/api/donations/donors/D0001", {"last_name": "X"}).status_code == 403
        assert c.delete("/api/donations/donors/D0001").status_code == 403
        assert c.post("/api/donations/receipts", {"year": YEAR}).status_code == 403
    beat = client_for("beat")
    assert beat.post("/api/donations/receipts", {"year": YEAR}, csrf=False).status_code == 403
    assert beat.post("/api/donations", {"donor": "D0001", "amount": "5", "money": "Assets:1020-Bank"}, csrf=False).status_code == 403
    assert beat.post("/api/donations/donors", {"last_name": "X"}, csrf=False).status_code == 403
    assert beat.delete("/api/donations/donors/D0002", csrf=False).status_code == 403
    anon = client_for()
    assert anon.get("/api/donations").status_code == 401
    assert anon.get(f"/api/donations/receipt.pdf?donor=D0001&year={YEAR}").status_code == 401


def test_settings_texts(client_for, demo):
    anna = client_for("anna")
    cfg = anna.get("/api/admin/settings").json()
    assert "Steuerverwaltung" in cfg["donation_exemption"] and cfg["donation_signer"] == "Beat Kassier, Kassier"
    body = {k: cfg[k] for k in ("name", "language")} | {"categories": [{k: c[k] for k in ("key", "label", "fee")} for c in cfg["categories"]]}
    assert anna.put("/api/admin/settings", body).status_code == 200   # without the fields: kept
    assert demo.settings["donation_signer"] == "Beat Kassier, Kassier"
    assert anna.put("/api/admin/settings", body | {"donation_exemption": " Neu ", "donation_signer": ""}).status_code == 200
    assert demo.settings["donation_exemption"] == "Neu" and demo.settings["donation_signer"] == ""
    assert anna.put("/api/admin/settings", body | {"donation_exemption": "x" * 2001}).status_code == 422


def test_switching_off_hides_routes_keeps_data(client_for, demo):
    anna = client_for("anna")
    mods = {m["key"]: m["chosen"] for m in anna.get("/api/admin/modules").json()["modules"]}
    assert anna.put("/api/admin/modules", {"modules": mods | {"donations": False}}).status_code == 200
    for url in ("/api/donations", "/api/donations/donors", "/api/donations/donors/D0001",
                f"/api/donations/receipt.pdf?donor=M0001&year={YEAR}", f"/api/donations/receipts.pdf?year={YEAR}"):
        assert anna.get(url).status_code == 404, url
    assert anna.post("/api/donations/donors", {"last_name": "X"}).status_code == 404
    assert anna.post("/api/donations/receipts", {"year": YEAR}).status_code == 404
    assert anna.get("/api/me").json()["donations"] == []
    assert anna.get("/api/me/export.json").json()["donations"]   # Art. 25 DSG: still exported
    assert (demo.path / "donors" / "D0001.yaml").exists() and D.donations(Ledger(demo))
    assert anna.put("/api/admin/modules", {"modules": mods}).status_code == 200
    assert anna.get("/api/donations").json()["total"] == "750.00"


def test_french(client_for):
    anna = client_for("anna")
    mods = {m["key"]: m for m in anna.get("/api/admin/modules?lang=fr").json()["modules"]}
    assert mods["donations"]["label"] == "Dons"
    r = client_for("beat").post("/api/donations/donors?lang=fr", {"first_name": "X"})
    assert r.status_code == 422 and r.json()["message"] == "Veuillez indiquer un nom de famille ou le nom de l'organisation."


# ---------------------------------------------------------------- supporter status

LEVELS = [{"key": "gold", "label": "Gold", "amount": "1000", "months": 12},
          {"key": "freund", "label": "Freund/in", "amount": "100", "months": 12},
          {"key": "jugend", "label": "Unterstützt die Jugend", "amount": "50", "months": 6, "project": "jugend"}]


def with_levels(repo, levels=LEVELS):
    with repo.write("Stufen"):
        cfg = dict(repo.settings)
        cfg["projects"] = [{"key": "jugend", "label": "Arbeitsgruppe Jugend"}]
        cfg["supporter_levels"] = levels
        repo.save_settings(cfg)


def test_supporter_level_from_the_donations_in_its_window(repo, setup):
    __, ledger = setup
    with_levels(repo)
    with repo.write("Spenden"):
        org = D.create(repo, {"organisation": "Verein XYZ", "email": "kasse@xyz.example"})
        D.book(ledger, repo.settings, org["id"], "Verein XYZ", date=TODAY - dt.timedelta(days=400), amount="900",
               money_account=bank(ledger))                       # too long ago
        D.book(ledger, repo.settings, org["id"], "Verein XYZ", date=TODAY - dt.timedelta(days=30), amount="80",
               money_account=bank(ledger), project="jugend")
        D.book(ledger, repo.settings, org["id"], "Verein XYZ", date=TODAY - dt.timedelta(days=10), amount="40",
               money_account=bank(ledger))
    found = D.supporters(ledger, repo.settings)
    assert [(s.donor, s.level["key"], s.total) for s in found] == [(org["id"], "freund", Decimal("120.00"))]
    # the newest donations first: 40 + 80 reach 100, so the status lasts 12 months from the 80 (last day)
    assert found[0].until == add_months_(TODAY - dt.timedelta(days=30), 12) - dt.timedelta(days=1)
    # only donations on the project count for its level
    xs = D.donations(ledger, donor=org["id"])
    youth = D._reached(D.levels(repo.settings)[0], xs, TODAY)
    assert D.levels(repo.settings)[0]["key"] == "jugend" and youth[0] == Decimal("80.00")
    # a reversed donation no longer counts: 80 on the project are left, enough for that level only
    with repo.write("Storno"):
        ledger.reverse(xs[-1].id, None, "falsch", "beat")
    assert [s.level["key"] for s in D.supporters(Ledger(repo), repo.settings)] == ["jugend"]


def add_months_(day, n):
    from zaeme.core.members import add_months
    return add_months(day, n)


def test_supporter_levels_are_validated(repo):
    from zaeme.core.errors import UserError
    for bad in ([{"key": "Gold!", "label": "x", "amount": "5"}], [{"key": "a", "label": "x", "amount": "0"}],
                [{"key": "a", "label": "", "amount": "5"}], [{"key": "a", "label": "x", "amount": "5"}] * 2):
        with pytest.raises(UserError):
            with_levels(repo, bad)


def test_supporters_api_for_tokens_and_permissions(client_for, demo):
    beat, dario = client_for("beat"), client_for("dario")
    r = beat.put("/api/donations/supporters/levels", {"levels": [{"key": "freund", "label": "Freund/in", "amount": "10"}]})
    assert r.status_code == 200, r.text
    view = r.json()
    assert view["levels"][0]["amount"] == "10.00" and view["rows"], view
    assert all(row["status"]["level"] == "freund" for row in view["rows"])
    donor = view["rows"][0]["donor"]
    assert beat.get(f"/api/donations/donors/{donor}").json()["supporter"]["label"] == "Freund/in"
    assert dario.get("/api/donations/supporters").status_code == 403
    assert client_for("carla").put("/api/donations/supporters/levels", {"levels": []}).status_code == 403
    r = beat.put("/api/donations/supporters/levels", {"levels": [{"key": "a", "label": "A", "amount": "5", "project": "nope"}]})
    assert r.status_code == 422
    # a read-only API token with finance.read reads the list (another system grants the perks)
    anna = client_for("anna")
    expires = (TODAY + dt.timedelta(days=30)).isoformat()
    tok = anna.post("/api/tokens", {"name": "Plattform", "scope": ["finance.read"], "expires": expires})
    assert tok.status_code == 201, tok.text
    r = client_for().get("/api/donations/supporters", headers={"Authorization": f"Bearer {tok.json()['secret']}"})
    assert r.status_code == 200 and r.json()["rows"]


def test_supporter_until_is_the_last_day_it_holds(repo, setup):
    __, ledger = setup
    with_levels(repo, [{"key": "m", "label": "M", "amount": "100", "months": 1}])
    xs = [D.Donation("1", dt.date(2026, 1, 31), "D0001", "", Decimal("100"), "", "", "", None)]
    s = D.supporter(repo.settings, xs, "D0001", today=dt.date(2026, 2, 1))
    assert s.until == dt.date(2026, 2, 28)
    assert D.supporter(repo.settings, xs, "D0001", today=s.until) is not None
    assert D.supporter(repo.settings, xs, "D0001", today=s.until + dt.timedelta(days=1)) is None
    xs = [D.Donation("2", dt.date(2026, 3, 15), "D0001", "", Decimal("100"), "", "", "", None)]
    s = D.supporter(repo.settings, xs, "D0001", today=dt.date(2026, 3, 20))
    assert s.until == dt.date(2026, 4, 14) and D.supporter(repo.settings, xs, "D0001", today=dt.date(2026, 4, 15)) is None


def test_supporter_amount_written_as_a_number(repo):
    with_levels(repo, [{"key": "a", "label": "A", "amount": 100}])
    assert repo.settings["supporter_levels"][0]["amount"] == "100.00"


def test_supporters_show_e_mail_only_with_members_read(client_for, demo):
    beat = client_for("beat")
    beat.put("/api/donations/supporters/levels", {"levels": [{"key": "f", "label": "F", "amount": "10"}]})
    with demo.write("E-Mail"):
        d = D.records(demo)[0]
        D.update(demo, d, {"email": "spender@example.org"})
    rows = {r["donor"]: r for r in beat.get("/api/donations/supporters").json()["rows"]}
    assert rows[d["id"]]["email"] == "spender@example.org"
    rows = {r["donor"]: r for r in client_for("carla").get("/api/donations/supporters").json()["rows"]}   # auditor
    assert rows[d["id"]]["email"] == ""
