"""Cost centres / projects: defined in the settings, the beancount tag #projekt-<key> on the booking,
result per project in the reports, correction by reversal."""

import datetime as dt
from decimal import Decimal

import pytest

from zaeme.core import projects as P
from zaeme.core.errors import UserError
from zaeme.core.ledger import Ledger, LedgerError
from zaeme.core.settings import validate

YEAR = dt.date.today().year
D = Decimal


def setup_projects(repo, ledger, rows=None):
    with repo.write("Projekte"):
        P.save(repo, ledger, rows or [{"label": "Sommerfest 2026"}, {"key": "jugend", "label": "Jugendlager"}])


def book(ledger, repo, text, amount, income=True, project=None, day=None):
    n = ledger.by_number
    postings = [(n(1020), amount), (n(3400), -amount)] if income else [(n(6000), amount), (n(1020), -amount)]
    with repo.write(text):
        return ledger.book(day or f"{YEAR}-03-01", text, postings, tags=P.tags(repo.settings, project))


# ---------------------------------------------------------------- core

def test_settings_check_keys_labels_and_duplicates(repo):
    base = dict(repo.settings)
    assert validate({**base, "projects": [{"key": "fest-26", "label": " Fest "}]})["projects"] == \
        [{"key": "fest-26", "label": "Fest", "active": True}]
    for bad, msg in ((["Fest"], "Ungültiger Projekt-Schlüssel"), (["-x"], "Ungültiger Projekt-Schlüssel"),
                     (["a_b"], "Ungültiger Projekt-Schlüssel")):
        with pytest.raises(UserError, match=msg):
            validate({**base, "projects": [{"key": bad[0], "label": "x"}]})
    with pytest.raises(UserError, match="Bezeichnung"):
        validate({**base, "projects": [{"key": "fest", "label": " "}]})
    with pytest.raises(UserError, match="doppelt"):
        validate({**base, "projects": [{"key": "fest", "label": "A"}, {"key": "fest", "label": "B"}]})
    assert validate({**base, "projects": None})["projects"] == []


def test_new_keys_come_from_the_label():
    assert P.new_key("Sommerfest 2026") == "sommerfest-2026"
    assert P.new_key("Jubiläum: 100 Jahre!") == "jubilaeum-100-jahre"
    assert P.new_key("Fête d'été", {"fete-d-ete"}) == "fete-d-ete-2"
    assert P.new_key("???") == "projekt"


def test_booking_carries_the_project_as_beancount_tag(repo, ledger):
    setup_projects(repo, ledger)
    assert [p["key"] for p in P.defined(repo.settings)] == ["sommerfest-2026", "jugend"]
    txn_id = book(ledger, repo, "Festwirtschaft", 900, project="sommerfest-2026")
    assert ledger.txn(txn_id).project == "sommerfest-2026"
    text = (repo.path / "ledger" / "years" / f"{YEAR}.beancount").read_text(encoding="utf-8")
    assert '"Festwirtschaft" #projekt-sommerfest-2026' in text
    assert [t.id for t in ledger.transactions(project="sommerfest-2026")] == [txn_id]
    with pytest.raises(LedgerError, match="Unbekanntes oder abgeschlossenes Projekt"):
        book(ledger, repo, "x", 10, project="gibts-nicht")


def test_result_per_project_adds_up_to_the_income_statement(repo, ledger):
    setup_projects(repo, ledger)
    book(ledger, repo, "Festwirtschaft", D("900.50"), project="sommerfest-2026")
    book(ledger, repo, "Zeltmiete", 300, income=False, project="sommerfest-2026")
    book(ledger, repo, "Lagerbeitrag", 200, project="jugend")
    book(ledger, repo, "Miete", 100, income=False)
    with repo.write("Umbuchung"):   # money only: no effect on any result
        ledger.book(f"{YEAR}-03-02", "Bareinzahlung", [(ledger.by_number(1020), 50), (ledger.by_number(1000), -50)],
                    tags=P.tags(repo.settings, "jugend"))
    start, end = dt.date(YEAR, 1, 1), dt.date(YEAR, 12, 31)
    r = P.results(ledger, repo.settings, start, end)
    lines = {x["key"]: (x["income"], x["expenses"], x["result"], x["count"]) for x in r["projects"]}
    assert lines == {"sommerfest-2026": (D("900.50"), D("300.00"), D("600.50"), 2), "jugend": (D("200.00"), D("0.00"), D("200.00"), 1)}
    assert (r["none"]["income"], r["none"]["expenses"], r["none"]["result"]) == (D("0.00"), D("100.00"), D("-100.00"))
    stmt = ledger.income_statement(start, end)
    assert (r["total"]["income"], r["total"]["expenses"], r["total"]["result"]) == \
        (stmt["sum_income"], stmt["sum_expenses"], stmt["result"])


def test_reversal_keeps_the_project_so_it_nets_to_zero(repo, ledger):
    setup_projects(repo, ledger)
    txn_id = book(ledger, repo, "Festwirtschaft", 900, project="sommerfest-2026")
    with repo.write("Storno"):
        storno = ledger.reverse(txn_id, f"{YEAR}-03-05")
    assert ledger.txn(storno).project == "sommerfest-2026"
    line = P.results(ledger, repo.settings, dt.date(YEAR, 1, 1), dt.date(YEAR, 12, 31))["projects"][0]
    assert (line["income"], line["result"], line["count"]) == (D("0.00"), D("0.00"), 2)


def test_move_reverses_and_books_again_on_the_new_project(repo, ledger):
    setup_projects(repo, ledger)
    txn_id = book(ledger, repo, "Lagerbeitrag", 200, project="sommerfest-2026")
    before = len(repo.history())
    with repo.write("Projekt geändert"):
        storno, new = P.move(ledger, repo.settings, txn_id, "jugend", reason="falsches Projekt", user="beat")
    assert len(repo.history()) == before + 1   # one commit for both entries
    old, rev, moved = ledger.txn(txn_id), ledger.txn(storno), ledger.txn(new)
    assert old.reversed_by == storno and rev.project == "sommerfest-2026" and "falsches Projekt" in rev.narration
    assert moved.project == "jugend" and moved.date == old.date and moved.narration == old.narration
    assert moved.meta["replaces"] == txn_id and moved.meta["user"] == "beat"
    assert [(p.account, p.amount) for p in moved.postings] == [(p.account, p.amount) for p in old.postings]
    r = {x["key"]: x["result"] for x in P.results(ledger, repo.settings, dt.date(YEAR, 1, 1), dt.date(YEAR, 12, 31))["projects"]}
    assert r == {"sommerfest-2026": D("0.00"), "jugend": D("200.00")}
    # and off any project again
    with repo.write("ohne"):
        __, plain = P.move(ledger, repo.settings, new, "")
    assert ledger.txn(plain).project is None
    with pytest.raises(LedgerError, match="bereits mit"):
        with repo.write("nochmals"):
            P.move(ledger, repo.settings, txn_id, "jugend")
    with pytest.raises(LedgerError, match="bereits zu diesem Projekt"):
        with repo.write("gleich"):
            P.move(ledger, repo.settings, plain, "")


def test_move_into_a_closed_period_books_today_and_skips_invoices(repo, ledger):
    setup_projects(repo, ledger)
    txn_id = book(ledger, repo, "Alt", 50, day=f"{YEAR - 1}-06-01")
    with repo.write("Abschluss"):
        repo.save_settings({**repo.settings, "closed_through": f"{YEAR - 1}-12-31"})
    with repo.write("Projekt"):
        __, new = P.move(ledger, repo.settings, txn_id, "jugend")
    assert ledger.txn(new).date == dt.date.today()
    member = {"id": "M0001", "first_name": "A", "last_name": "B"}
    with repo.write("Rechnung"):
        number = ledger.create_invoice(member, 30, f"{YEAR}-02-01", "Beitrag")
    with pytest.raises(LedgerError, match="nicht hier geändert"):
        with repo.write("x"):
            P.move(ledger, repo.settings, ledger.invoice(number).txn_id, "jugend")


def test_closed_projects_are_not_offered_and_used_ones_cannot_be_removed(repo, ledger):
    setup_projects(repo, ledger)
    book(ledger, repo, "Fest", 100, project="sommerfest-2026")
    with pytest.raises(UserError, match="Sommerfest 2026 hat Buchungen"):
        with repo.write("weg"):
            P.save(repo, ledger, [{"key": "jugend", "label": "Jugendlager"}])
    with repo.write("abschliessen"):
        P.save(repo, ledger, [{"key": "sommerfest-2026", "label": "Sommerfest", "active": False}])   # jugend unused: gone
    assert P.defined(repo.settings) == [{"key": "sommerfest-2026", "label": "Sommerfest", "active": False}]
    assert P.active(repo.settings) == []
    with pytest.raises(LedgerError, match="abgeschlossenes Projekt"):
        book(ledger, repo, "y", 10, project="sommerfest-2026")
    # the closed project stays in the result of the year it has bookings in, not in others
    assert [x["key"] for x in P.results(ledger, repo.settings, dt.date(YEAR, 1, 1), dt.date(YEAR, 12, 31))["projects"]] == ["sommerfest-2026"]
    assert P.results(ledger, repo.settings, dt.date(YEAR - 1, 1, 1), dt.date(YEAR - 1, 12, 31))["projects"] == []


def test_tag_typed_by_hand_shows_with_its_key(repo, ledger):
    with repo.write("Hand"):
        ledger.book(f"{YEAR}-04-01", "Von Hand", [(ledger.by_number(1020), 10), (ledger.by_number(3400), -10)],
                    tags=["projekt-altlast", "anderes"])
    r = P.results(Ledger(repo), repo.settings, dt.date(YEAR, 1, 1), dt.date(YEAR, 12, 31))
    assert [(x["key"], x["label"], x["active"]) for x in r["projects"]] == [("altlast", "altlast", False)]
    assert P.label(repo.settings, "altlast") == "altlast" and P.label(repo.settings, None) is None
    # a new project named like the hand-typed tag gets its own key, it does not take over those bookings
    with repo.write("Projekte"):
        P.save(repo, Ledger(repo), [{"label": "Altlast"}])
    assert [p["key"] for p in P.defined(repo.settings)] == ["altlast-2"]


# ---------------------------------------------------------------- API

def test_demo_has_two_projects_and_the_concert_on_its_tag(demo):
    ledger = Ledger(demo)
    assert [p["key"] for p in P.defined(demo.settings)] == ["konzert", "sommerfest"]
    assert len(ledger.transactions(project="konzert")) == 2


def test_book_with_project_and_see_it_on_the_voucher(client_for, demo):
    beat = client_for("beat")
    accounts = beat.get("/api/finance/accounts").json()
    assert [p["key"] for p in accounts["projects"]] == ["konzert", "sommerfest"]
    n = {a["number"]: a["name"] for a in accounts["accounts"]}
    form = {"kind": "expense", "date": f"{YEAR}-06-01", "amount": "80", "text": "Festzelt", "money": n["1020"],
            "category": n["6000"], "project": "sommerfest"}
    r = beat.post("/api/finance/bookings", data=form)
    assert r.status_code == 201, r.text
    view = beat.get(f"/api/finance/transactions/{r.json()['id']}").json()
    assert view["txn"]["project"] == "sommerfest" and view["project_label"] == "Sommerfest" and view["movable"]
    r = beat.post("/api/finance/bookings", data={**form, "project": "erfunden"})
    assert r.status_code == 422 and "Projekt" in r.json()["message"]
    j = beat.get("/api/finance/journal", params={"project": "konzert"}).json()
    assert len(j["rows"]) == 2 and j["project_label"] == "Jahreskonzert"
    csv_text = beat.get("/api/finance/journal", params={"format": "csv"}).text
    assert csv_text.splitlines()[0].endswith(";Projekt") and ";konzert" in csv_text


def test_reports_and_csv_show_the_result_per_project(client_for, demo):
    carla = client_for("carla")   # the auditor reads
    rep = carla.get("/api/finance/reports").json()["projects"]
    lines = {x["key"]: x for x in rep["projects"]}
    assert (lines["konzert"]["income"], lines["konzert"]["expenses"], lines["konzert"]["result"]) == ("1280.00", "245.50", "1034.50")
    assert lines["sommerfest"]["count"] == 0
    stmt = carla.get("/api/finance/reports").json()["income"]
    assert rep["total"]["result"] == stmt["result"]
    r = carla.get("/api/finance/projects/results.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    rows = r.text.lstrip("﻿").splitlines()
    assert rows[0] == "Projekt;Bezeichnung;Ertrag;Aufwand;Ergebnis;Buchungen"
    assert rows[1] == "konzert;Jahreskonzert;1280.00;245.50;1034.50;2" and rows[-2].startswith(";Ohne Projekt;")
    view = carla.get("/api/finance/projects/results").json()
    assert view["fy"] == str(YEAR) and view["projects"][0]["key"] == "konzert"


def test_reports_without_projects_have_no_section(client_for, demo):
    with demo.write("keine Projekte"):
        demo.save_settings({**demo.settings, "projects": []})
    beat = client_for("beat")
    # the tagged demo bookings still show, with their key, after the definitions are gone
    assert [x["key"] for x in beat.get("/api/finance/reports").json()["projects"]["projects"]] == ["konzert"]


def test_no_section_without_projects(repo, ledger):
    from zaeme.api.routes.projects import report_section

    class Ctx:   # what report_section reads
        settings = repo.settings
    Ctx.ledger = ledger
    assert report_section(Ctx, dt.date(YEAR, 1, 1), dt.date(YEAR, 12, 31)) is None


def test_treasurer_edits_projects_others_read_or_get_403(client_for, demo):
    beat, carla, dario = client_for("beat"), client_for("carla"), client_for("dario")
    body = {"projects": [{"key": "konzert", "label": "Konzert 2026"}, {"key": "sommerfest", "label": "Sommerfest", "active": False},
                         {"label": "Vereinsreise"}]}
    assert carla.get("/api/finance/projects").status_code == 200
    assert dario.get("/api/finance/projects").status_code == 403
    assert dario.get("/api/finance/projects/results.csv").status_code == 403
    assert client_for().get("/api/finance/projects").status_code == 401
    assert carla.put("/api/finance/projects", body).status_code == 403
    assert beat.put("/api/finance/projects", body, csrf=False).status_code == 403
    r = beat.put("/api/finance/projects", body)
    assert r.status_code == 200, r.text
    assert [(p["key"], p["label"], p["active"], p["in_use"]) for p in r.json()["projects"]] == [
        ("konzert", "Konzert 2026", True, True), ("sommerfest", "Sommerfest", False, False),
        ("vereinsreise", "Vereinsreise", True, False)]
    assert demo.history()[0]["subject"].startswith("Projekte geändert")
    r = beat.put("/api/finance/projects", {"projects": [{"key": "sommerfest", "label": "Sommerfest"}]})
    assert r.status_code == 422 and "Konzert 2026" in r.json()["message"]


def test_change_the_project_of_a_booking(client_for, demo):
    beat, carla = client_for("beat"), client_for("carla")
    txn_id = Ledger(demo).transactions(project="konzert")[0].id
    url = f"/api/finance/transactions/{txn_id}/project"
    assert carla.post(url, {"project": "sommerfest"}).status_code == 403
    assert beat.post(url, {"project": "sommerfest"}, csrf=False).status_code == 403
    assert beat.post("/api/finance/transactions/2000-9999/project", {"project": ""}).status_code == 404
    r = beat.post(url, {"project": "sommerfest", "reason": "falsch zugeordnet"})
    assert r.status_code == 201, r.text
    new = beat.get(f"/api/finance/transactions/{r.json()['id']}").json()
    assert new["txn"]["project"] == "sommerfest" and new["txn"]["meta"]["replaces"] == txn_id
    old = beat.get(f"/api/finance/transactions/{txn_id}").json()
    assert old["txn"]["reversed_by"] == r.json()["storno"] and not old["movable"]
    assert beat.post(url, {"project": "konzert"}).status_code == 422


def test_project_messages_in_french(client_for, demo):
    beat = client_for("beat")
    r = beat.post("/api/finance/bookings?lang=fr", data={"kind": "income", "date": f"{YEAR}-06-01", "amount": "5",
                                                          "text": "x", "money": "a", "category": "b", "project": "nix"})
    assert r.status_code == 422 and r.json()["message"] == "Projet inconnu ou clôturé nix"
    rows = beat.get("/api/finance/projects/results.csv?lang=fr").text.lstrip("﻿").splitlines()
    assert rows[0] == "Projet;Désignation;Produits;Charges;Résultat;Écritures"
    assert any(row.startswith(";Sans projet;") for row in rows)
