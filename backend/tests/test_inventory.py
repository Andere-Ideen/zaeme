"""Module "inventory": items with serial number, value and location, lent to members with a history."""

import datetime as dt
from decimal import Decimal

import pytest

from zaeme.core import modules as M
from conftest import PW
from zaeme.core.auth import Users, has_perm
from zaeme.core.members import Members
from zaeme.core.setup import create_association
from zaeme.modules.inventory import core as I

TODAY = dt.date.today()
DAY = TODAY.isoformat()
AGO = (TODAY - dt.timedelta(days=10)).isoformat()


@pytest.fixture
def people(repo):
    members = Members(repo)
    with repo.write("Mitglieder"):
        for first, last in (("Anna", "Muster"), ("Beat", "Muster")):
            members.create({"first_name": first, "last_name": last})
    return members


# ---------------------------------------------------------------- core

def test_create_lend_return_keep_history(repo, people):
    with repo.write("Inventar"):
        item = I.create(repo, {"name": " Trompete ", "category": "Instrumente", "serial": "YTR-1", "value": "1'250.5",
                               "location": "Probelokal"})
    assert item["id"] == "I0001" and item["name"] == "Trompete" and item["value"] == "1250.50" and item["loans"] == []
    assert (repo.path / "inventory" / "I0001.yaml").exists() and repo.history()[0]["subject"] == "Inventar"
    with repo.write("ausgeliehen"):
        I.lend(repo, people, item, "M0001", AGO, " mit Koffer ")
    assert I.current_loan(I.get(repo, "I0001")) == {"member": "M0001", "since": AGO, "note": "mit Koffer"}
    assert [i["id"] for i in I.lent_to(repo, "M0001")] == ["I0001"]
    with repo.write("zurück"):
        I.give_back(repo, I.get(repo, "I0001"))
    with repo.write("wieder ausgeliehen"):
        item = I.lend(repo, people, I.get(repo, "I0001"), "M0002")
    assert [(x["member"], x.get("until")) for x in item["loans"]] == [("M0001", DAY), ("M0002", None)]
    assert I.lent_to(repo, "M0001") == [] and I.loans_of(repo, "M0001") == [
        {"item": "I0001", "name": "Trompete", "category": "Instrumente", "serial": "YTR-1", "since": AGO,
         "until": DAY, "note": "mit Koffer"}]
    assert I.personal_data(repo, "M0002")[0]["until"] == "" and I.personal_data(repo, "") == []


def test_update_keeps_missing_fields_and_retires(repo, people):
    with repo.write("x"):
        item = I.create(repo, {"name": "Zelt", "value": "1800", "notes": "gross"})
        item = I.update(repo, item, {"location": "Werkhof", "value": ""})
    assert (item["name"], item["notes"], item["location"], item["value"]) == ("Zelt", "gross", "Werkhof", "")
    with repo.write("x"):
        I.lend(repo, people, item, "M0001")
    with pytest.raises(ValueError, match="zuerst die Rückgabe"):
        with repo.write("x"):
            I.update(repo, I.get(repo, "I0001"), {}, retired=True)
    with repo.write("x"):
        item = I.give_back(repo, I.get(repo, "I0001"))
        item = I.update(repo, item, {}, retired=True)
    assert item["retired"] == DAY
    with pytest.raises(ValueError, match="ausgemustert"):
        with repo.write("x"):
            I.lend(repo, people, item, "M0002")
    with repo.write("x"):
        item = I.update(repo, item, {}, retired=False)
    assert "retired" not in item


@pytest.mark.parametrize("data, message", [
    ({"name": ""}, "Bezeichnung"),
    ({"name": "x" * 101}, "zu lang"),
    ({"name": "Pauke", "value": "-5"}, "negativ"),
    ({"name": "Pauke", "value": "viel"}, "Ungültiger Betrag"),
    ({"name": "Pauke", "notes": "x" * 2001}, "zu lang"),
])
def test_create_checks_its_input(repo, data, message):
    with pytest.raises(ValueError, match=message):
        with repo.write("x"):
            I.create(repo, data)
    assert not I.records(repo)


def test_lending_rules(repo, people):
    with repo.write("x"):
        item = I.create(repo, {"name": "Pauke"})
    tomorrow = (TODAY + dt.timedelta(days=1)).isoformat()
    for member, since, message in (("M0099", "", "Mitglied nicht gefunden"), ("M0001", tomorrow, "Zukunft"),
                                   ("M0001", "gestern", "Ungültiges Datum")):
        with pytest.raises(ValueError, match=message):
            with repo.write("x"):
                I.lend(repo, people, I.get(repo, "I0001"), member, since)
    with pytest.raises(ValueError, match="nicht ausgeliehen"):
        with repo.write("x"):
            I.give_back(repo, item)
    with repo.write("x"):
        item = I.lend(repo, people, item, "M0001", AGO)
    with pytest.raises(ValueError, match=r"schon an Anna Muster \(M0001\)"):
        with repo.write("x"):
            I.lend(repo, people, I.get(repo, "I0001"), "M0002")
    with pytest.raises(ValueError, match="vor dem Beginn"):
        with repo.write("x"):
            I.give_back(repo, I.get(repo, "I0001"), (TODAY - dt.timedelta(days=11)).isoformat())
    with repo.write("x"):
        I.give_back(repo, I.get(repo, "I0001"))
    with pytest.raises(ValueError, match="erst dann beginnen"):   # no overlapping loans in the history
        with repo.write("x"):
            I.lend(repo, people, I.get(repo, "I0001"), "M0002", AGO)
    with repo.write("ausgetreten"):
        people.update("M0002", {"status": "resigned", "left": DAY}, board=True)
    with pytest.raises(ValueError, match="aktuelle Mitglieder"):
        with repo.write("x"):
            I.lend(repo, people, I.get(repo, "I0001"), "M0002")


def test_totals_categories_and_forget_member(repo, people):
    with repo.write("x"):
        a = I.create(repo, {"name": "Pauke", "category": "Instrumente", "value": "900"})
        I.create(repo, {"name": "Zelt", "category": "Zubehör", "value": "100.50"})
        old = I.create(repo, {"name": "Alte Fahne", "category": "Material", "value": "50"})
        I.update(repo, old, {}, retired=True)
        I.create(repo, {"name": "Kabel"})
        I.lend(repo, people, a, "M0001")
    items = I.records(repo)
    assert I.total_value(items) == Decimal("1000.50") and I.categories(items) == ["Instrumente", "Material", "Zubehör"]
    assert [i["name"] for i in items] == ["Kabel", "Pauke", "Alte Fahne", "Zelt"]
    with pytest.raises(I.InventoryError, match="Pauke \\(I0001\\)"), repo.write("weg"):   # still has it: a current loan blocks forgetting the member
        I.forget_member(repo, "M0001")
    assert I.current_loan(I.get(repo, "I0001"))["member"] == "M0001"
    with repo.write("zurück"):
        I.give_back(repo, I.get(repo, "I0001"))
    with repo.write("weg"):
        I.forget_member(repo, "M0001")
    assert I.get(repo, "I0001")["loans"] == [] and I.get(repo, "../settings") is None and I.get(repo, "I0099") is None


def test_off_for_new_associations_with_its_permission(tmp_path):
    repo, *__ = create_association(tmp_path / "neu", name="Neu", first_name="A", last_name="B")
    assert "inventory" not in M.enabled(repo.settings)
    assert tuple(M.MODULES["inventory"].permissions) == ("inventory.manage",)
    assert "inventory.manage" in M.hidden_permissions(repo.settings)
    assert has_perm(["board"], "inventory.manage") and not has_perm(["treasurer", "auditor", "member"], "inventory.manage")


# ---------------------------------------------------------------- API

def test_demo_inventory(client_for):
    beat = client_for("beat")
    r = beat.get("/api/inventory").json()
    assert [(i["id"], i["holder"] and i["holder"]["id"]) for i in r["rows"]] == [
        ("I0001", "M0004"), ("I0004", None), ("I0003", None), ("I0002", "M0005")]
    assert r["total_value"] == "3220.00" and r["lent"] == 2 and r["categories"] == ["Instrumente", "Material", "Uniformen"]
    assert r["rows"][0]["holder"]["name"] == "Dario Beispiel" and r["rows"][0]["value"] == "850.00"
    assert r["rows"][2]["value"] == "250.00" and r["rows"][2]["serial"] == ""
    view = beat.get("/api/inventory/I0004").json()
    assert [(x["member"], x["name"], x["until"] is not None) for x in view["loans"]] == [("M0001", "Anna Muster", True)]
    assert view["history"]
    csv = beat.get("/api/inventory/export.csv")
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv")
    assert "Nummer;Bezeichnung" in csv.text and "I0001;Trompete Yamaha YTR-2330;Instrumente;YTR-551208;850.00" in csv.text
    assert "Dario Beispiel" in csv.text
    member = beat.get("/api/members/M0004").json()
    assert [x["item"] for x in member["loans"]] == ["I0001"]


def test_board_enters_lends_and_takes_back(client_for, demo):
    anna = client_for("anna")
    r = anna.post("/api/inventory", {"name": "Pauke", "category": "Instrumente", "value": "2400", "serial": "P-7"})
    assert r.status_code == 201, r.text
    assert r.json()["item"]["id"] == "I0005" and "I0005" in r.json()["message"]
    assert demo.history()[0]["subject"].startswith("Inventar erfasst")
    r = anna.post("/api/inventory/I0005/lend", {"member": "M0003", "since": AGO, "note": "für das Konzert"})
    assert r.status_code == 200 and r.json()["item"]["holder"] == {"id": "M0003", "name": "Carla Revisorin"}
    assert r.json()["item"]["since"] == AGO and "Carla Revisorin" in r.json()["message"]
    assert demo.history()[0]["subject"].startswith("I0005 an M0003 ausgeliehen")
    assert anna.post("/api/inventory/I0005/lend", {"member": "M0004"}).status_code == 422
    assert anna.put("/api/inventory/I0005", {"retired": True}).status_code == 422
    r = anna.post("/api/inventory/I0005/return", {})
    assert r.status_code == 200 and r.json()["item"]["holder"] is None and "Geschichte" in r.json()["message"]
    r = anna.put("/api/inventory/I0005", {"location": "Keller", "value": ""})
    assert r.status_code == 200 and r.json()["item"]["location"] == "Keller" and r.json()["item"]["value"] is None
    assert r.json()["item"]["name"] == "Pauke"
    r = anna.put("/api/inventory/I0005", {"retired": True})
    assert r.status_code == 200 and r.json()["item"]["retired"] == DAY and "ausgemustert" in r.json()["message"]
    view = anna.get("/api/inventory/I0005").json()
    assert [(x["member"], x["note"], x["until"]) for x in view["loans"]] == [("M0003", "für das Konzert", DAY)]
    assert anna.post("/api/inventory", {"name": ""}).status_code == 422
    assert anna.get("/api/inventory/I0099").status_code == 404
    assert anna.get("/api/inventory/..%2Fsettings").status_code == 404
    assert anna.put("/api/inventory/I0099", {"name": "x"}).status_code == 404
    assert anna.post("/api/inventory/I0099/lend", {"member": "M0001"}).status_code == 404


def test_permissions_and_csrf(client_for, demo):
    with demo.write("Kassierin ohne Vorstand"):
        Users(demo).create("tina", None, ["treasurer"], password=PW)
    tina = client_for("tina")   # reads the inventory (members.read), doesn't change it
    assert tina.get("/api/inventory").status_code == 200 and tina.get("/api/inventory/I0001").status_code == 200
    assert tina.post("/api/inventory", {"name": "X"}).status_code == 403
    assert tina.post("/api/inventory/I0001/return", {}).status_code == 403
    assert "inventory.manage" not in tina.get("/api/session").json()["user"]["permissions"]
    carla, dario = client_for("carla"), client_for("dario")
    for c in (carla, dario):   # the auditor and plain members neither change nor see the inventory
        assert c.post("/api/inventory", {"name": "X"}).status_code == 403
        assert c.put("/api/inventory/I0001", {"name": "X"}).status_code == 403
        assert c.post("/api/inventory/I0003/lend", {"member": "M0004"}).status_code == 403
        assert c.post("/api/inventory/I0001/return", {}).status_code == 403
    for c in (carla, dario, client_for("erika")):
        assert c.get("/api/inventory").status_code == 403
        assert c.get("/api/inventory/I0001").status_code == 403
        assert c.get("/api/inventory/export.csv").status_code == 403
    anna = client_for("anna")
    assert anna.post("/api/inventory", {"name": "X"}, csrf=False).status_code == 403
    assert anna.post("/api/inventory/I0001/return", {}, csrf=False).status_code == 403
    assert anna.put("/api/inventory/I0001", {"name": "X"}, csrf=False).status_code == 403
    assert client_for().get("/api/inventory").status_code == 401
    assert "inventory.manage" in anna.get("/api/session").json()["user"]["permissions"]
    assert "inventory.manage" not in carla.get("/api/session").json()["user"]["permissions"]


def test_member_sees_only_own_loans(client_for):
    dario, erika = client_for("dario"), client_for("erika")
    loans = dario.get("/api/me").json()["loans"]
    assert [(x["item"], x["name"], x["serial"], x["until"]) for x in loans] == [
        ("I0001", "Trompete Yamaha YTR-2330", "YTR-551208", None)]
    assert set(loans[0]) == {"item", "name", "category", "serial", "since", "until", "note"}   # no value, location, notes
    assert [x["item"] for x in erika.get("/api/me").json()["loans"]] == ["I0002"]
    export = dario.get("/api/me/export.json").json()
    assert [x["item"] for x in export["inventory_loans"]] == ["I0001"]
    assert dario.get("/api/members/M0005").status_code == 403
    anna = client_for("anna").get("/api/me").json()["loans"]
    assert [(x["item"], x["until"] is not None) for x in anna] == [("I0004", True)]   # the tent is back


def test_switching_off_hides_routes_keeps_data(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    assert anna.put("/api/admin/modules", {"modules": {"inventory": False, "invoices": True}}).status_code == 200
    for url in ("/api/inventory", "/api/inventory/I0001", "/api/inventory/export.csv"):
        assert anna.get(url).status_code == 404
    assert anna.post("/api/inventory", {"name": "X"}).status_code == 404
    assert anna.post("/api/inventory/I0001/return", {}).status_code == 404
    assert "inventory.manage" not in anna.get("/api/session").json()["user"]["permissions"]
    assert dario.get("/api/me").json()["loans"] == [] and anna.get("/api/members/M0004").json()["loans"] == []
    assert dario.get("/api/me/export.json").json()["inventory_loans"]   # Art. 25 DSG: still exported
    assert (demo.path / "inventory" / "I0001.yaml").exists()
    assert anna.put("/api/admin/modules", {"modules": {"inventory": True, "invoices": True}}).status_code == 200
    assert len(anna.get("/api/inventory").json()["rows"]) == 4


def test_purging_a_member_drops_their_loans(client_for, demo):
    members = Members(demo)
    with demo.write("Anna ausgetreten, Frist abgelaufen"):
        members.update("M0006", {"status": "resigned", "left": "2001-12-31"}, board=True)
    anna = client_for("anna")
    assert anna.post("/api/inventory/I0003/lend", {"member": "M0006"}).status_code == 422   # former member
    with demo.write("Ausleihe von früher"):
        item = I.get(demo, "I0003")
        item["loans"] = [{"member": "M0006", "since": "2001-01-01", "until": "2001-06-01"}]
        demo.write_data("inventory/I0003.yaml", item)
    assert anna.delete("/api/members/M0006").status_code == 200
    assert I.get(demo, "I0003")["loans"] == []


def test_french_labels(client_for):
    anna = client_for("anna")
    mods = {m["key"]: m for m in anna.get("/api/admin/modules?lang=fr").json()["modules"]}
    assert mods["inventory"]["label"] == "Inventaire"
    r = anna.post("/api/inventory?lang=fr", {"name": ""})
    assert r.status_code == 422 and r.json()["message"] == "L'objet a besoin d'une désignation"
    assert "Numéro;Désignation" in anna.get("/api/inventory/export.csv?lang=fr").text
    mods = {m["key"]: m for m in anna.get("/api/admin/modules?lang=it").json()["modules"]}
    assert mods["inventory"]["label"] == "Inventario"
    r = anna.post("/api/inventory/I0001/lend?lang=it", {"member": "M0005"})
    assert r.status_code == 422 and r.json()["message"].startswith("L'oggetto è già in prestito a Dario Beispiel (M0004)")


def test_dashboard_shows_loans(client_for, demo):
    beat, dario, anna = client_for("beat"), client_for("dario"), client_for("anna")
    board = beat.get("/api/dashboard").json()
    assert board["inventory"]["lent"] == 2 and board["inventory"]["items"] == 4
    assert [(i["id"], i["holder"]["name"]) for i in board["inventory"]["rows"]] in (
        [("I0001", "Dario Beispiel"), ("I0002", "Erika Jung")], [("I0002", "Erika Jung"), ("I0001", "Dario Beispiel")])
    since = [i["since"] for i in board["inventory"]["rows"]]
    assert since == sorted(since)                                   # the longest out first
    mine = dario.get("/api/dashboard").json()
    assert "inventory" not in mine or mine["inventory"] is None     # members.read only
    assert [x["item"] for x in mine["my_loans"]] == ["I0001"]
    assert anna.get("/api/dashboard").json().get("my_loans", []) == []      # the tent is back
    assert anna.put("/api/admin/modules", {"modules": {"inventory": False, "invoices": True}}).status_code == 200
    off = beat.get("/api/dashboard").json()
    assert off.get("inventory") is None and dario.get("/api/dashboard").json().get("my_loans", []) == []
