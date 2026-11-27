"""Module "households": members linked into households, one fee invoice per household."""

import datetime as dt
from decimal import Decimal

import pytest

from zaeme.core import modules as M
from zaeme.core.ledger import Ledger
from zaeme.core.members import Members
from zaeme.core.setup import create_association
from zaeme.modules.households import core as H

TODAY = dt.date.today().isoformat()
CATS = {"aktiv": {"label": "Aktiv", "fee": "50.00"}, "jugend": {"label": "Jugend", "fee": "20.00"},
        "ehren": {"label": "Ehren", "fee": "0.00"},
        "familie": {"label": "Familie", "fee": "80.00", "household": True},
        "paar": {"label": "Paar", "fee": "70.00", "household": True}}


def person(mid, cat, last="Muster", first=None):
    return {"id": mid, "category": cat, "first_name": first or mid, "last_name": last}


@pytest.fixture
def people(repo):
    members = Members(repo)
    with repo.write("Mitglieder"):
        for first, last in (("Anna", "Muster"), ("Beat", "Muster"), ("Lea", "Muster"), ("Dario", "Beispiel")):
            members.create({"first_name": first, "last_name": last})
    return members


# ---------------------------------------------------------------- core

def test_create_link_unlink_keep_history(repo, people):
    with repo.write("Haushalt"):
        h = H.create(repo, people, " Familie Muster ", ["M0001", "M0002"])
    assert h["id"] == "H0001" and h["name"] == "Familie Muster" and h["contact"] == "M0001"
    assert H.current(h) == ["M0001", "M0002"] and (repo.path / "households" / "H0001.yaml").exists()
    assert repo.history()[0]["subject"] == "Haushalt"
    with repo.write("Lea dazu"):
        H.link(repo, people, h, "M0003")
    with repo.write("Anna weg"):
        h = H.unlink(repo, H.get(repo, "H0001"), "M0001")
    assert H.current(h) == ["M0002", "M0003"] and h["contact"] == "M0002"   # the next one is the contact
    assert [x for x in h["members"] if x["id"] == "M0001"] == [{"id": "M0001", "since": TODAY, "until": TODAY}]
    assert H.of_member(repo, "M0001") is None and H.of_member(repo, "M0003")["id"] == "H0001"
    with repo.write("Anna wieder"):   # linked again: a new entry, the old one stays
        h = H.link(repo, people, h, "M0001")
    assert [x.get("until") for x in h["members"] if x["id"] == "M0001"] == [TODAY, None]
    assert H.personal_data(repo, "M0001") == [
        {"household": "H0001", "name": "Familie Muster", "since": TODAY, "until": TODAY, "contact": False},
        {"household": "H0001", "name": "Familie Muster", "since": TODAY, "until": "", "contact": False}]


@pytest.mark.parametrize("name, ids, contact, message", [
    ("", ["M0001"], "", "Namen"),
    ("x" * 101, ["M0001"], "", "zu lang"),
    ("Leer", [], "", "mindestens ein Mitglied"),
    ("Falsch", ["M0001"], "M0002", "Kontaktperson"),
    ("Fremd", ["M0099"], "", "Mitglied nicht gefunden"),
])
def test_create_checks_its_input(repo, people, name, ids, contact, message):
    with pytest.raises(ValueError, match=message):
        with repo.write("x"):
            H.create(repo, people, name, ids, contact)
    assert not H.records(repo)


def test_a_member_is_in_one_household_at_a_time(repo, people):
    with repo.write("zwei"):
        first = H.create(repo, people, "Muster", ["M0001"])
        second = H.create(repo, people, "Beispiel", ["M0004"])
    with pytest.raises(ValueError, match="schon zum Haushalt Muster"):
        with repo.write("x"):
            H.link(repo, people, second, "M0001")
    with pytest.raises(ValueError, match="schon zu diesem Haushalt"):
        with repo.write("x"):
            H.link(repo, people, first, "M0001")
    with pytest.raises(ValueError, match="nicht zu diesem Haushalt"):
        with repo.write("x"):
            H.unlink(repo, first, "M0004")
    with pytest.raises(ValueError, match="Kontaktperson"):
        with repo.write("x"):
            H.update(repo, first, contact="M0004")


def test_forget_member_removes_links_and_empty_households(repo, people):
    with repo.write("zwei"):
        H.create(repo, people, "Muster", ["M0001", "M0002"])
        H.create(repo, people, "Beispiel", ["M0004"])
    with repo.write("weg"):
        H.forget_member(repo, "M0001")
        H.forget_member(repo, "M0004")
    assert [h["name"] for h in H.records(repo)] == ["Muster"]
    h = H.get(repo, "H0001")
    assert [x["id"] for x in h["members"]] == ["M0002"] and h["contact"] == "M0002"
    assert H.get(repo, "../settings") is None and H.get(repo, "H0002") is None


def test_plan_fees_one_invoice_per_household():
    anna, beat, lea = person("M0001", "familie"), person("M0002", "familie"), person("M0003", "jugend")
    dario, fritz = person("M0004", "aktiv", "Beispiel"), person("M0005", "ehren", "Ehrenmann")
    current = [dario, fritz, anna, beat, lea]
    chosen = set(CATS)
    # without households: one invoice per member with a fee (the honorary member pays nothing)
    plan, skipped = H.plan_fees(current, CATS, chosen, set())
    assert [(i.payer["id"], i.amount) for i in plan] == [("M0004", Decimal("50.00")), ("M0001", Decimal("80.00")),
                                                         ("M0002", Decimal("80.00")), ("M0003", Decimal("20.00"))]
    assert skipped == 0 and all(i.household is None for i in plan)
    # the family: the household fee once, the youth member's fee on top, to the contact (Beat)
    family = {"id": "H0001", "name": "Muster", "contact": "M0002",
              "members": [{"id": "M0001"}, {"id": "M0002"}, {"id": "M0003"}, {"id": "M0005", "until": TODAY}]}
    plan, skipped = H.plan_fees(current, CATS, chosen, set(), [family])
    assert [(i.payer["id"], i.amount, [m["id"] for m in i.covers]) for i in plan] == [
        ("M0004", Decimal("50.00"), ["M0004"]), ("M0002", Decimal("100.00"), ["M0001", "M0002", "M0003"])]
    assert plan[1].household is family
    # only the chosen categories count; an unlinked member pays alone
    plan, __ = H.plan_fees(current, CATS, {"jugend"}, set(), [family])
    assert [(i.payer["id"], i.amount) for i in plan] == [("M0002", Decimal("20.00"))]


def test_plan_fees_takes_the_highest_household_fee_and_a_contact_who_left():
    a, b = person("M0001", "paar"), person("M0002", "familie")
    h = {"id": "H0001", "contact": "M0009", "members": [{"id": "M0009"}, {"id": "M0001"}, {"id": "M0002"}]}
    plan, __ = H.plan_fees([a, b], CATS, set(CATS), set(), [h])
    assert [(i.payer["id"], i.amount) for i in plan] == [("M0001", Decimal("80.00"))]   # M0009 is no current member


def test_plan_fees_skips_what_was_invoiced_in_the_period():
    anna, beat, lea = person("M0001", "familie"), person("M0002", "familie"), person("M0003", "jugend")
    family = {"id": "H0001", "contact": "M0001", "members": [{"id": "M0001"}, {"id": "M0002"}, {"id": "M0003"}]}
    # the household fee is paid (Anna's invoice): Beat, who joined later, is covered; Lea still pays her own fee
    plan, skipped = H.plan_fees([anna, beat, lea], CATS, set(CATS), {"M0001"}, [family])
    assert [(i.payer["id"], i.amount, [m["id"] for m in i.covers]) for i in plan] == [
        ("M0001", Decimal("20.00"), ["M0003"])]
    assert skipped == 2
    plan, skipped = H.plan_fees([anna, beat, lea], CATS, set(CATS), {"M0001", "M0002", "M0003"}, [family])
    assert plan == [] and skipped == 3


def test_household_category_is_stored_only_when_set(repo):
    cfg = repo.settings
    cfg["categories"]["familie"] = {"label": "Familie", "fee": "80", "household": True}
    with repo.write("Familie"):
        repo.save_settings(cfg)
    text = (repo.path / "settings.yaml").read_text(encoding="utf-8")
    assert text.count("household") == 1 and repo.settings["categories"]["familie"]["household"] is True
    assert H.household_categories(repo.settings) == {"familie"}


def test_off_for_new_associations_and_needs_invoices(tmp_path):
    repo, *__ = create_association(tmp_path / "neu", name="Neu", first_name="A", last_name="B")
    assert "households" not in M.enabled(repo.settings)
    assert M.MODULES["households"].requires == ("invoices",)
    with pytest.raises(ValueError, match="braucht"):
        M.check_change({"households"})
    assert "households" not in M.enabled({"modules": {"households": True, "invoices": False}})


# ---------------------------------------------------------------- API

def test_demo_has_a_household(client_for):
    anna = client_for("anna")
    rows = anna.get("/api/households").json()["rows"]
    assert [(h["id"], h["contact"], [m["id"] for m in h["members"]]) for h in rows] == [("H0001", "M0004", ["M0004", "M0005"])]
    assert rows[0]["contact_name"] == "Dario Beispiel" and rows[0]["members"][1]["category_label"] == "Jugendmitglied"
    member = anna.get("/api/members/M0005").json()
    assert member["household"]["id"] == "H0001" and member["household"]["contact_name"] == "Dario Beispiel"
    assert anna.get("/api/members/M0001").json()["household"] is None
    cats = {c["key"]: c for c in anna.get("/api/meta").json()["categories"]}
    assert cats["familie"]["household"] is True and cats["aktiv"]["household"] is False


def test_fee_run_invoices_the_household_once(client_for, demo):
    anna, beat = client_for("anna"), client_for("beat")
    hid = anna.post("/api/households", {"name": "Familie Muster", "members": ["M0001", "M0002"], "contact": "M0002"}).json()
    assert hid["household"]["id"] == "H0002"
    r = beat.post("/api/invoices/fee-run", {"period": "2099", "categories": ["aktiv", "passiv", "jugend"]})
    assert r.status_code == 201, r.text
    assert r.json()["created"] == 3 and r.json()["households"] == 2 and "an Haushalte" in r.json()["message"]
    L = Ledger(demo)
    invs = {t.meta["member"]: t for t in L.transactions(kind="invoice") if t.meta.get("period") == "2099"}
    assert set(invs) == {"M0002", "M0003", "M0004"}   # Beat for the Musters, Carla alone, Dario for his family
    assert invs["M0002"].meta["covers"] == "M0002 M0001" and invs["M0002"].meta["household"] == "H0002"
    assert L.invoice(invs["M0002"].meta["invoice"]).amount == Decimal("100.00")
    assert L.invoice(invs["M0004"].meta["invoice"]).amount == Decimal("70.00")
    assert "(Dario Beispiel, Erika Jung)" in invs["M0004"].narration
    again = beat.post("/api/invoices/fee-run", {"period": "2099", "categories": ["aktiv", "passiv", "jugend"]}).json()
    assert again["created"] == 0 and again["skipped"] == 5
    # the covered member sees the household invoice on the member page; the contact has it as their own
    erika = beat.get("/api/members/M0005").json()["invoices"]
    assert invs["M0004"].meta["invoice"] in [i["number"] for i in erika]
    view = anna.get("/api/households/H0001").json()
    assert [i["number"] for i in view["invoices"]] == [invs["M0004"].meta["invoice"]]
    assert client_for("anna").get("/api/households/H0001").json()["history"]


def test_contact_who_only_received_the_invoice_is_still_billed_later(client_for, demo):
    beat = client_for("beat")
    # first run: only the youth fee, Erika's invoice goes to Dario (the contact) but does not cover him
    r = beat.post("/api/invoices/fee-run", {"period": "2099", "categories": ["jugend"]}).json()
    assert r["created"] == 1 and r["households"] == 1
    # second run of the same period: Dario's own fee is still due
    r = beat.post("/api/invoices/fee-run", {"period": "2099", "categories": ["aktiv"]}).json()
    invs = [t for t in Ledger(demo).transactions(kind="invoice") if t.meta.get("period") == "2099"]
    assert sorted(t.meta.get("covers", "") for t in invs if t.meta["member"] == "M0004") == ["M0004", "M0005"]
    assert r["skipped"] == 0


def test_household_category_counts_once(client_for, demo):
    anna, beat = client_for("anna"), client_for("beat")
    for mid in ("M0004", "M0005"):
        assert anna.put(f"/api/members/{mid}", {"category": "familie"}).status_code == 200
    r = beat.post("/api/invoices/fee-run", {"period": "2099", "categories": ["familie"]}).json()
    assert r["created"] == 1 and r["households"] == 1
    inv = [t for t in Ledger(demo).transactions(kind="invoice") if t.meta.get("period") == "2099"]
    assert Ledger(demo).invoice(inv[0].meta["invoice"]).amount == Decimal("80.00")


def test_edit_link_unlink(client_for, demo):
    anna = client_for("anna")
    r = anna.post("/api/households/H0001/members", {"member": "M0001"})
    assert r.status_code == 200 and [m["id"] for m in r.json()["household"]["members"]] == ["M0004", "M0005", "M0001"]
    r = anna.put("/api/households/H0001", {"name": "Familie Neu", "contact": "M0001"})
    assert r.status_code == 200 and r.json()["household"]["name"] == "Familie Neu" and r.json()["household"]["contact"] == "M0001"
    r = anna.post("/api/households/H0001/members/M0001/unlink")
    assert r.status_code == 200 and "Geschichte" in r.json()["message"]
    h = r.json()["household"]
    assert h["contact"] == "M0004" and [m["id"] for m in h["former"]] == ["M0001"] and h["former"][0]["until"] == TODAY
    assert anna.post("/api/households/H0001/members/M0001/unlink").status_code == 422
    assert anna.post("/api/households", {"name": "Doppelt", "members": ["M0005"]}).status_code == 422
    assert anna.get("/api/households/H0099").status_code == 404
    assert anna.get("/api/households/..%2Fsettings").status_code == 404
    assert anna.put("/api/households/H0099", {"name": "x"}).status_code == 404
    assert demo.history()[0]["subject"].startswith("M0001 aus dem Haushalt H0001 gelöst")


def test_permissions_and_csrf(client_for):
    carla, dario = client_for("carla"), client_for("dario")
    assert client_for("beat").get("/api/households").status_code == 200   # board
    for c in (carla, dario, client_for("erika")):   # the auditors and plain members see no member list
        assert c.get("/api/households").status_code == 403
        assert c.get("/api/households/H0001").status_code == 403
        assert c.post("/api/households", {"name": "X", "members": ["M0001"]}).status_code == 403
        assert c.put("/api/households/H0001", {"name": "X"}).status_code == 403
        assert c.post("/api/households/H0001/members", {"member": "M0001"}).status_code == 403
        assert c.post("/api/households/H0001/members/M0005/unlink").status_code == 403
    anna = client_for("anna")
    assert anna.post("/api/households", {"name": "X", "members": ["M0001"]}, csrf=False).status_code == 403
    assert anna.post("/api/households/H0001/members/M0005/unlink", csrf=False).status_code == 403
    assert client_for().get("/api/households").status_code == 401


def test_member_sees_own_household_and_export(client_for):
    erika = client_for("erika")
    me = erika.get("/api/me").json()
    assert me["household"]["name"] == "Familie Beispiel-Jung" and me["household"]["contact_name"] == "Dario Beispiel"
    assert erika.get("/api/me/export.json").json()["households"][0]["household"] == "H0001"
    assert client_for("anna").get("/api/me").json()["household"] is None


def test_settings_keep_the_household_flag(client_for, demo):
    anna = client_for("anna")
    cfg = anna.get("/api/admin/settings").json()
    assert {c["key"]: c["household"] for c in cfg["categories"]}["familie"] is True
    body = {k: v for k, v in cfg.items() if k in ("name", "language")}
    # without the flag (module off, the column isn't on the page) the stored value stays
    body["categories"] = [{k: c[k] for k in ("key", "label", "fee")} for c in cfg["categories"]]
    assert anna.put("/api/admin/settings", body).status_code == 200
    assert demo.settings["categories"]["familie"]["household"] is True
    body["categories"] = [{**c, "household": c["key"] == "aktiv"} for c in body["categories"]]
    assert anna.put("/api/admin/settings", body).status_code == 200
    cats = demo.settings["categories"]
    assert cats["aktiv"]["household"] is True and "household" not in cats["familie"]


def test_switching_off_hides_routes_keeps_data(client_for, demo):
    anna, beat, erika = client_for("anna"), client_for("beat"), client_for("erika")
    assert anna.put("/api/admin/modules", {"modules": {"households": False, "invoices": True}}).status_code == 200
    for url in ("/api/households", "/api/households/H0001"):
        assert anna.get(url).status_code == 404
    assert anna.post("/api/households", {"name": "X", "members": ["M0001"]}).status_code == 404
    assert anna.get("/api/members/M0005").json()["household"] is None
    r = beat.post("/api/invoices/fee-run", {"period": "2099", "categories": ["aktiv", "passiv", "jugend"]}).json()
    assert r["households"] == 0 and r["created"] == 5            # one invoice per member again
    assert erika.get("/api/me/export.json").json()["households"]   # Art. 25 DSG: still exported
    assert (demo.path / "households" / "H0001.yaml").exists()
    assert anna.put("/api/admin/modules", {"modules": {"households": True, "invoices": True}}).status_code == 200
    assert len(anna.get("/api/households").json()["rows"]) == 1


def test_purging_a_member_drops_the_household_links(client_for, demo):
    from zaeme.modules.households import core as hh

    members = Members(demo)
    with demo.write("Erika ausgetreten, Frist abgelaufen"):
        members.update("M0005", {"status": "resigned", "left": "2001-12-31"}, board=True)
    anna = client_for("anna")
    assert anna.post("/api/inventory/I0002/return", {}).status_code == 200   # her uniform first: a member with a current loan cannot be deleted
    assert anna.delete("/api/members/M0005").status_code == 200
    assert hh.current(hh.get(demo, "H0001")) == ["M0004"]
    assert all(x["id"] != "M0005" for x in hh.get(demo, "H0001")["members"])


def test_french_labels(client_for):
    mods = {m["key"]: m for m in client_for("anna").get("/api/admin/modules?lang=fr").json()["modules"]}
    assert mods["households"]["label"] == "Ménages"
    r = client_for("anna").post("/api/households?lang=fr", {"name": "", "members": ["M0001"]})
    assert r.status_code == 422 and r.json()["message"] == "Le ménage a besoin d'un nom"


def test_covered_member_sees_the_household_invoice_read_only(client_for, demo):
    beat, erika, dario = client_for("beat"), client_for("erika"), client_for("dario")
    assert erika.get("/api/me").json()["household_invoices"] == []
    r = beat.post("/api/invoices/fee-run", {"period": "2099", "categories": ["aktiv", "jugend"]})
    assert r.status_code == 201, r.text
    number = next(t.meta["invoice"] for t in Ledger(demo).transactions(kind="invoice")
                  if t.meta.get("period") == "2099" and t.meta.get("household") == "H0001")
    me = erika.get("/api/me").json()
    # not her own invoice (it goes to Dario, the contact), but listed apart with the payer's name
    assert number not in [i["number"] for i in me["invoices"]]
    assert [(i["number"], i["member_id"], i["member_name"]) for i in me["household_invoices"]] == [
        (number, "M0004", "Dario Beispiel")]
    dash = erika.get("/api/dashboard").json()
    assert [i["number"] for i in dash["household_invoices"]] == [number]
    assert number not in [i["number"] for i in dash["my_invoices"]]
    # the contact has it as their own invoice, not twice
    assert number in [i["number"] for i in dario.get("/api/me").json()["invoices"]]
    assert dario.get("/api/me").json()["household_invoices"] == []
    # read-only: the invoice page and its PDF stay the contact's
    assert erika.get(f"/api/invoices/{number}").status_code == 403
    assert erika.get(f"/api/invoices/{number}/pdf").status_code == 403
    # once paid it leaves the dashboard, stays on "My data"
    money = beat.get(f"/api/invoices/{number}").json()["money"][0]["name"]
    assert beat.post(f"/api/invoices/{number}/payments", {"amount": "70.00", "money": money}).status_code == 201
    assert erika.get("/api/dashboard").json()["household_invoices"] == []
    assert [i["status"] for i in erika.get("/api/me").json()["household_invoices"]] == ["bezahlt"]
    # module off: nothing about the household
    anna = client_for("anna")
    assert anna.put("/api/admin/modules", {"modules": {"households": False, "invoices": True}}).status_code == 200
    assert erika.get("/api/me").json()["household_invoices"] == []
    assert erika.get("/api/dashboard").json()["household_invoices"] == []
