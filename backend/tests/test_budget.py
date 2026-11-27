"""Module "budget": budget per fiscal year in budget/<year>.yaml, budget and difference in the reports."""

import datetime as dt
from decimal import Decimal

import pytest

from zaeme.core import modules as M
from zaeme.core.ledger import Ledger
from zaeme.core.setup import create_association
from zaeme.modules.budget import core as budget

YEAR = dt.date.today().year
FY, PREV = str(YEAR), str(YEAR - 1)


def acc(ledger, number):
    return ledger.by_number(number)


# ---------------------------------------------------------------- core

def test_save_and_load_leave_zero_lines_out_and_the_ledger_alone(repo, ledger):
    fees, rent = acc(ledger, 3000), acc(ledger, 6000)
    ledger_before = sorted(p.name for p in (repo.path / "ledger").rglob("*"))
    with repo.write("Budget"):
        saved = budget.save(repo, ledger, "2026", {fees: "1'200.50", rent: "800", acc(ledger, 3100): "0", acc(ledger, 3200): " "})
    assert saved == {fees: Decimal("1200.50"), rent: Decimal("800.00")}
    text = (repo.path / "budget" / "2026.yaml").read_text(encoding="utf-8")
    assert f"{fees}: '1200.50'" in text and "3100" not in text and text.startswith("# Budget 2026 (CHF)")
    assert budget.load(repo, "2026") == saved
    assert budget.totals(ledger, saved) == {"sum_income": Decimal("1200.50"), "sum_expenses": Decimal("800.00"),
                                            "result": Decimal("400.50")}
    assert sorted(p.name for p in (repo.path / "ledger").rglob("*")) == ledger_before   # beancount stays untouched
    assert repo.history()[0]["subject"] == "Budget"
    with repo.write("leer"):
        assert budget.save(repo, ledger, "2026", {fees: ""}) == {}
    assert not (repo.path / "budget" / "2026.yaml").exists() and budget.load(repo, "2026") == {}


def test_only_income_and_expense_accounts_with_positive_amounts(repo, ledger):
    with pytest.raises(ValueError, match="Kein Ertrags- oder Aufwandkonto"):
        with repo.write("x"):
            budget.save(repo, ledger, "2026", {acc(ledger, 1020): "10"})
    with pytest.raises(ValueError, match="Kein Ertrags- oder Aufwandkonto"):
        with repo.write("x"):
            budget.save(repo, ledger, "2026", {"Income:Erfunden": "10"})
    with pytest.raises(ValueError, match="positiv"):
        with repo.write("x"):
            budget.save(repo, ledger, "2026", {acc(ledger, 6000): "-10"})
    with pytest.raises(ValueError, match="Ungültiger Betrag"):
        with repo.write("x"):
            budget.save(repo, ledger, "2026", {acc(ledger, 6000): "viel"})
    assert not (repo.path / "budget").exists()


def test_fiscal_year_labels_and_file_names(repo, tmp_path):
    assert budget.check_label(repo, " 2026 ") == "2026"
    for bad in ("2025/26", "../settings", "26", "", "2026.yaml"):
        with pytest.raises(ValueError, match="Ungültiges Geschäftsjahr"):
            budget.check_label(repo, bad)
    other, *__ = create_association(tmp_path / "juli", name="Ruderclub", first_name="A", last_name="B")
    cfg = other.settings
    cfg["fiscal_year_start_month"] = 7
    with other.write("Geschäftsjahr ab Juli"):
        other.save_settings(cfg)
    assert budget.check_label(other, "2025/26") == "2025/26"
    with pytest.raises(ValueError):
        budget.check_label(other, "2025")
    assert budget.filename("2025/26") == "2025-26.yaml" and budget.previous(other, "2025/26") == "2024/25"
    with other.write("Budget"):
        budget.save(other, Ledger(other), "2025/26", {Ledger(other).by_number(3000): "100"})
    assert (other.path / "budget" / "2025-26.yaml").exists()
    assert "2025/26" in budget.years(other, Ledger(other))


def test_years_offer_the_next_one_to_plan(repo, ledger):
    with repo.write("alt"):
        budget.save(repo, ledger, "2019", {acc(ledger, 3000): "100"})
    years = budget.years(repo, ledger)
    assert years[0] == str(YEAR + 1) and FY in years and "2019" in years


def test_copy_previous_year_only_into_an_empty_budget(repo, ledger):
    fees = acc(ledger, 3000)
    with pytest.raises(ValueError, match=f"Für {PREV} gibt es kein Budget"):
        with repo.write("x"):
            budget.copy_previous(repo, ledger, FY)
    with repo.write("Vorjahr"):
        budget.save(repo, ledger, PREV, {fees: "500", acc(ledger, 6000): "300"})
    with repo.write("übernehmen"):
        assert budget.copy_previous(repo, ledger, FY) == budget.load(repo, PREV)
    with pytest.raises(ValueError, match="hat schon Beträge"):
        with repo.write("nochmal"):
            budget.copy_previous(repo, ledger, FY)


def test_closed_year_keeps_its_budget(repo, ledger):
    with repo.write("Budget"):
        budget.save(repo, ledger, "2025", {acc(ledger, 3000): "100"})
    cfg = repo.settings
    cfg["closed_through"] = "2025-12-31"
    with repo.write("close"):
        repo.save_settings(cfg)
    assert budget.is_closed(repo, "2025") and not budget.is_closed(repo, "2026")
    with pytest.raises(ValueError, match="abgeschlossen"):
        with repo.write("x"):
            budget.save(repo, ledger, "2025", {acc(ledger, 3000): "200"})
    assert budget.load(repo, "2025") == {acc(ledger, 3000): Decimal("100.00")}


def test_closed_account_of_last_years_budget_does_not_block_saving(repo, ledger):
    """The page shows a closed account that last year's budget names; its empty field is no error."""
    fees, donations = acc(ledger, 3000), acc(ledger, 3100)
    with repo.write("Vorjahr"):
        budget.save(repo, ledger, PREV, {fees: "500", donations: "200"})
    with repo.write("Konto geschlossen"):
        with (repo.path / "ledger" / "accounts.beancount").open("a", encoding="utf-8") as f:
            f.write(f"\n{YEAR - 1}-12-31 close {donations}\n")
    ledger = Ledger(repo)
    shown = [a.name for a in budget.accounts(ledger, budget.load(repo, PREV))]
    assert donations in shown and donations not in [a.name for a in budget.accounts(ledger)]
    with repo.write("Budget"):
        assert budget.save(repo, ledger, FY, {fees: "600", donations: ""}) == {fees: Decimal("600.00")}
    with pytest.raises(ValueError, match="Kein Ertrags- oder Aufwandkonto"):
        with repo.write("x"):
            budget.save(repo, ledger, FY, {donations: "50"})
    with repo.write("übernehmen"):
        budget.save(repo, ledger, FY, {})
        assert budget.copy_previous(repo, ledger, FY) == {fees: Decimal("500.00")}   # closed account dropped


def test_hand_edited_budget_file_keeps_amounts_exact(repo, ledger):
    (repo.path / "budget").mkdir()
    (repo.path / "budget" / f"{FY}.yaml").write_text(
        f"{acc(ledger, 3000)}: 2500.10\n{acc(ledger, 6000)}: 1'234.55\n", encoding="utf-8")
    assert budget.load(repo, FY) == {acc(ledger, 3000): Decimal("2500.10"), acc(ledger, 6000): Decimal("1234.55")}
    (repo.path / "budget" / f"{FY}.yaml").write_text("- 1\n- 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="ungültig"):
        budget.load(repo, FY)

def test_compare_gives_budget_and_difference(repo, ledger):
    fees, rent, material = acc(ledger, 3000), acc(ledger, 6000), acc(ledger, 4400)
    with repo.write("b"):
        ledger.book("2026-03-01", "Miete", [(rent, 650), (acc(ledger, 1020), -650)])
        ledger.book("2026-03-02", "Beiträge", [(acc(ledger, 1020), 900), (fees, -900)])
    stmt = ledger.income_statement(dt.date(2026, 1, 1), dt.date(2026, 12, 31))
    cmp = budget.compare(ledger, {fees: Decimal("1000.00"), rent: Decimal("600.00")}, stmt)
    assert cmp["accounts"][fees] == {"budget": Decimal("1000.00"), "diff": Decimal("-100.00")}
    assert cmp["accounts"][rent] == {"budget": Decimal("600.00"), "diff": Decimal("50.00")}
    assert cmp["accounts"][material] == {"budget": Decimal("0.00"), "diff": Decimal("0.00")}
    assert cmp["result"] == {"budget": Decimal("400.00"), "diff": Decimal("-150.00")}


def test_new_associations_start_without_budget(tmp_path):
    repo, *__ = create_association(tmp_path / "v", name="Jassclub", first_name="A", last_name="B")
    assert "budget" not in M.enabled(repo.settings)
    assert M.MODULES["budget"].default_new is False


# ---------------------------------------------------------------- API

def test_treasurer_edits_others_read_or_get_403(client_for, demo):
    beat, carla, dario, anna = client_for("beat"), client_for("carla"), client_for("dario"), client_for("anna")
    fees = Ledger(demo).by_number(3000)
    view = carla.get(f"/api/budget?fy={FY}").json()            # the auditor reads
    assert view["fy"] == FY and not view["empty"] and view["sums"]["sum_income"] == "1850.00"
    line = next(x for x in view["income"] if x["account"]["name"] == fees)
    assert line["amount"] == "250.00" and line["prev_budget"] is None and line["prev_actual"] == "0.00"
    assert view["fys"][0] == str(YEAR + 1) and view["prev_empty"] and not view["closed"]
    assert anna.get("/api/budget").json()["fy"] == FY                # default: the current fiscal year
    assert dario.get("/api/budget").status_code == 403
    assert client_for().get("/api/budget").status_code == 401
    body = {"fy": FY, "amounts": {fees: "300"}}
    assert carla.put("/api/budget", body).status_code == 403
    assert dario.post("/api/budget/copy", {"fy": str(YEAR + 1)}).status_code == 403
    assert beat.c.put("/api/budget", json=body).status_code == 403   # no CSRF header
    r = beat.put("/api/budget", body)
    assert r.status_code == 200, r.text
    assert r.json() == {"fy": FY, "lines": 1, "message": f"Budget {FY} gespeichert."}
    assert demo.history()[0]["subject"] == f"Budget {FY} gespeichert [beat]"
    assert budget.load(demo, FY) == {fees: Decimal("300.00")}


def test_copy_last_year_and_plan_the_next(client_for, demo):
    beat = client_for("beat")
    nxt = str(YEAR + 1)
    r = beat.post("/api/budget/copy", {"fy": nxt})
    assert r.status_code == 200, r.text
    assert r.json()["lines"] == 6 and FY in r.json()["message"]
    assert demo.history()[0]["subject"] == f"Budget {FY} nach {nxt} übernommen [beat]"
    view = beat.get(f"/api/budget?fy={nxt}").json()
    assert view["sums"]["sum_income"] == "1850.00" and not view["prev_empty"]
    r = beat.post("/api/budget/copy", {"fy": nxt})
    assert r.status_code == 422 and "hat schon Beträge" in r.json()["message"]
    for bad in ({"fy": "20x6"}, {"fy": "../x"}):
        assert beat.post("/api/budget/copy", bad).status_code == 422
    assert beat.get("/api/budget?fy=1999/00").status_code == 422
    r = beat.put("/api/budget", {"fy": nxt, "amounts": {"Assets:1020-Bank": "5"}})
    assert r.status_code == 422 and "Kein Ertrags- oder Aufwandkonto" in r.json()["message"]


def test_reports_show_budget_and_difference(client_for, demo):
    beat = client_for("beat")
    L = Ledger(demo)
    rep = beat.get(f"/api/finance/reports?fy={FY}").json()
    b = rep["budget"]
    assert not b["empty"]
    assert b["accounts"][L.by_number(6000)] == {"budget": "1200.00", "diff": "-600.00"}   # 600 spent of 1200
    assert b["accounts"][L.by_number(3400)] == {"budget": "1200.00", "diff": "80.00"}     # 1280 earned
    assert b["sum_expenses"]["budget"] == "1530.00"
    assert b["result"]["budget"] == "320.00"
    assert Decimal(b["result"]["diff"]) == Decimal(rep["income"]["result"]) - Decimal("320.00")
    assert beat.put("/api/budget", {"fy": FY, "amounts": {}}).status_code == 200       # budget removed
    b = beat.get(f"/api/finance/reports?fy={FY}").json()["budget"]
    assert b["empty"] and b["sum_income"] == {"budget": "0.00", "diff": rep["income"]["sum_income"]}


def test_switching_budget_off_hides_it_and_keeps_the_file(client_for, demo):
    anna, beat = client_for("anna"), client_for("beat")
    assert anna.put("/api/admin/modules", {"modules": {"budget": False}}).status_code == 200
    assert "budget" not in anna.get("/api/session").json()["modules"]
    assert beat.get("/api/budget").status_code == 404
    assert beat.put("/api/budget", {"fy": FY, "amounts": {}}).status_code == 404
    assert beat.post("/api/budget/copy", {"fy": FY}).status_code == 404
    rep = beat.get(f"/api/finance/reports?fy={FY}")
    assert rep.status_code == 200 and rep.json()["budget"] is None
    assert (demo.path / "budget" / f"{FY}.yaml").exists()
    assert anna.put("/api/admin/modules", {"modules": {"budget": True}}).status_code == 200
    assert beat.get(f"/api/budget?fy={FY}").json()["sums"]["sum_expenses"] == "1530.00"
    assert beat.get(f"/api/finance/reports?fy={FY}").json()["budget"]["sum_expenses"]["budget"] == "1530.00"


def test_closed_year_budget_is_read_only(client_for, demo):
    cfg = demo.settings
    cfg["closed_through"] = f"{YEAR}-12-31"
    with demo.write("close"):
        demo.save_settings(cfg)
    beat = client_for("beat")
    assert beat.get(f"/api/budget?fy={FY}").json()["closed"] is True
    r = beat.put("/api/budget", {"fy": FY, "amounts": {}})
    assert r.status_code == 422 and "abgeschlossen" in r.json()["message"]
    assert (demo.path / "budget" / f"{FY}.yaml").exists()


def test_budget_messages_in_french(client_for):
    beat = client_for("beat")
    r = beat.put("/api/budget?lang=fr", {"fy": FY, "amounts": {"Assets:1020-Bank": "5"}})
    assert r.status_code == 422 and "Kein" not in r.json()["message"]
    mods = {m["key"]: m for m in client_for("anna").get("/api/admin/modules?lang=fr").json()["modules"]}
    assert mods["budget"]["description"] != M.MODULES["budget"].description


def test_demo_has_a_budget(demo):
    assert budget.totals(Ledger(demo), budget.load(demo, FY))["result"] == Decimal("320.00")
