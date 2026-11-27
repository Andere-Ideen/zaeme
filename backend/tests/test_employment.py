"""Module "employment": employments, the pay computation with its Swiss rules, bookings, payouts,
the year's figures, permissions and privacy."""

import datetime as dt
import xml.etree.ElementTree as ET
from decimal import Decimal

import pytest

from zaeme.testing import switch_on
from zaeme.core import events, modules as M, pain001
from zaeme.core.ledger import Ledger
from zaeme.core.members import Members
from zaeme.modules.employment import core as C
from zaeme.modules.employment import documents, hooks
from zaeme.modules.employment import rates as R

TODAY = dt.date.today()
YEAR = TODAY.year
IBAN = "CH93 0076 2011 6238 5295 7"
d = Decimal


def rates(**own) -> R.Rates:
    rt = R.defaults(YEAR)
    rt.values.update({k: d(v) for k, v in own.items()})
    return rt


def sit(**kw) -> C.Situation:
    base = dict(date=dt.date(YEAR, 1, 31), start=dt.date(YEAR, 1, 1), end=dt.date(YEAR, 1, 31),
                birthdate=dt.date(YEAR - 40, 5, 5), hours_per_week=d(3))
    base.update(kw)
    return C.Situation(**base)


def wage(amount, kind="wage", **kw):
    return {"type": kind, "text": "Lohn", "amount": f"{d(amount):.2f}", "field": C.LINE_TYPES[kind][1], **kw}


# ---------------------------------------------------------------- the computation

def test_rounding_to_five_rappen():
    assert C.r05(d("1.272")) == d("1.25") and C.r05(d("1.275")) == d("1.30") and C.r05(d("21.2")) == d("21.20")
    assert C.r05(d("-1.275")) == d("-1.30") and C.percent(d("400"), d("1.1")) == d("4.40")


def test_worked_example_choir_conductor():
    """A worked example: CHF 400 a month, 3 hours a week, a culture association."""
    r = C.compute([wage(400)], sit(kind="culture"), rates(fak="1.2", admin="3", bu="0.1", nbu="1.2"))
    assert r["employee"] == {"ahv": "21.20", "alv": "4.40", "nbu": "0.00", "bvg": "0.00", "withholding": "0.00"}
    assert r["employer"] == {"ahv": "21.20", "alv": "4.40", "fak": "4.80", "admin": "1.25", "bu": "0.40",
                             "nbu": "0.00", "bvg": "0.00"}
    assert (r["employee_total"], r["employer_total"], r["net"], r["payout"]) == ("25.60", "32.05", "374.40", "374.40")
    assert not r["small_wage"] and r["ahv_wage"] == "400.00"


def test_nbu_from_eight_hours_and_who_pays_it():
    rt = rates(bu="0.1", nbu="1.5")
    assert C.compute([wage(1000)], sit(hours_per_week=d("7.5")), rt)["employee"]["nbu"] == "0.00"
    r = C.compute([wage(1000)], sit(hours_per_week=d(8), kind="culture"), rt)
    assert r["employee"]["nbu"] == "15.00" and r["employer"]["nbu"] == "0.00"
    r = C.compute([wage(1000)], sit(hours_per_week=d(8), kind="culture", nbu_employer=True), rt)
    assert r["employee"]["nbu"] == "0.00" and r["employer"]["nbu"] == "15.00" and r["net"] == "936.00"


def test_small_wages_exempt_up_to_the_limit_then_the_whole_year_catches_up():
    rt = rates()
    first = C.compute([wage("2500.00")], sit(), rt)
    assert first["small_wage"] and first["ahv_wage"] == "0.00" and first["employee_total"] == "0.00"
    assert first["uvg_wage"] == "0.00"   # no UVG premiums on a small wage
    second = C.compute([wage("0.05")], sit(date=dt.date(YEAR, 2, 28), start=dt.date(YEAR, 2, 1),
                                          end=dt.date(YEAR, 2, 28), previous=[first]), rt)
    assert not second["small_wage"] and second["crossed"]
    assert second["catch_up"] == "2500.00" and second["ahv_wage"] == "0.05"
    assert second["employee"]["ahv"] == C.money(C.percent(d("2500.05"), d("5.3"))) == "132.50"
    assert second["employee"]["alv"] == "27.50"
    assert d(second["net"]) == d("0.05") - d("132.50") - d("27.50")   # the catch-up comes off this payslip
    # the association may carry the employee's share of the catch-up
    carried = C.compute([wage("0.05")], sit(date=dt.date(YEAR, 2, 28), start=dt.date(YEAR, 2, 1),
                                           end=dt.date(YEAR, 2, 28), previous=[first], catch_up_employer=True), rt)
    assert carried["employee"]["ahv"] == "0.00" and carried["employer"]["ahv"] == "265.00"
    # a third payslip does not catch up again
    third = C.compute([wage(100)], sit(previous=[first, second]), rt)
    assert third["catch_up"] == "0.00" and third["ahv_wage"] == "100.00"


def test_several_employments_add_up_and_expected_pay_or_request_end_the_exemption():
    rt = rates()
    small = C.compute([wage(1500)], sit(), rt)
    assert small["small_wage"]
    assert not C.compute([wage(1500)], sit(previous=[small]), rt)["small_wage"]   # 3000 with the other one
    assert not C.compute([wage(100)], sit(expected=d("2600")), rt)["small_wage"]
    assert C.compute([wage(100)], sit(expected=d("2500")), rt)["small_wage"]
    asked = C.compute([wage(100)], sit(requested_on=dt.date(YEAR, 1, 15)), rt)
    assert not asked["small_wage"] and asked["catch_up"] == "0.00"
    assert C.compute([wage(100)], sit(requested_on=dt.date(YEAR, 3, 1)), rt)["small_wage"]   # from its date on


def test_culture_never_exempt():
    r = C.compute([wage(100)], sit(kind="culture"), rates())
    assert not r["small_wage"] and r["employee"]["ahv"] == "5.30"


def test_young_people_pay_from_january_after_the_17th_birthday():
    rt = rates(bu="0.1")
    young = C.compute([wage(3000)], sit(birthdate=dt.date(YEAR - 17, 12, 31), kind="culture"), rt)
    assert young["young"] and young["ahv_wage"] == "0.00" and young["alv_wage"] == "0.00" and young["employee_total"] == "0.00"
    assert young["uvg_wage"] == "3000.00" and young["employer"]["bu"] == "3.00"   # the UVG still applies
    adult = C.compute([wage(3000)], sit(birthdate=dt.date(YEAR - 18, 1, 1), kind="culture"), rt)
    assert not adult["young"] and adult["ahv_wage"] == "3000.00"


def test_reference_age_allowance_year_to_date_no_alv_waiver_and_no_small_wage_exemption():
    birth = dt.date(YEAR - 66, 3, 10)
    start = C.pension_start(birth)
    assert start == dt.date(YEAR - 1, 4, 1)
    rt = rates()
    # a December fee of 3000 for someone employed all year stays free (12 × 1400 = 16'800)
    dec = sit(birthdate=birth, pension_start=start, date=dt.date(YEAR, 12, 20), start=dt.date(YEAR, 12, 1),
              end=dt.date(YEAR, 12, 31), pensioner_months=12)
    r = C.compute([wage(3000)], dec, rt)
    assert r["pensioner"] and r["ahv_wage"] == "0.00" and r["allowance"] == "3000.00" and r["alv_wage"] == "0.00"
    assert not r["small_wage"]
    # one month: 1'400 free, the rest is liable, no ALV
    jan = sit(birthdate=birth, pension_start=start, pensioner_months=1)
    r = C.compute([wage(2000)], jan, rt)
    assert r["ahv_wage"] == "600.00" and r["employee"]["ahv"] == "31.80" and r["employee"]["alv"] == "0.00"
    # waived: everything liable
    r = C.compute([wage(2000)], sit(birthdate=birth, pension_start=start, pensioner_months=1, waives_allowance=True), rt)
    assert r["ahv_wage"] == "2000.00" and r["allowance"] == "0.00"
    # a small pension-age wage is never small-wage exempt: the allowance applies instead
    r = C.compute([wage(2000)], sit(birthdate=birth, pension_start=start, pensioner_months=2), rt)
    assert r["ahv_wage"] == "0.00" and not r["small_wage"]


def test_alv_ceiling_pro_rata_and_uvg_maximum():
    rt = rates(bu="0.1")
    r = C.compute([wage(20000)], sit(kind="culture"), rt)
    assert r["alv_wage"] == "12350.00" and r["ahv_wage"] == "20000.00"
    prev = [{"alv_wage": "12350.00", "uvg_wage": "148000.00", "base": "20000"}]
    r = C.compute([wage(20000)], sit(kind="culture", end=dt.date(YEAR, 2, 28), previous=prev), rt)
    assert r["alv_wage"] == "12350.00" and r["uvg_wage"] == "200.00"


def test_bvg_fixed_amounts_and_simplified_procedure_tax():
    r = C.compute([wage(2000)], sit(kind="culture", bvg=(d("45"), d("50"))), rates())
    assert r["employee"]["bvg"] == "45.00" and r["employer"]["bvg"] == "50.00"
    r = C.compute([wage(1000)], sit(kind="culture", procedure="simplified"), rates())
    assert r["employee"]["withholding"] == "50.00" and r["payout"] == C.money(d(1000) - d("53") - d("11") - d(50))


def _sums(results, *keys):
    return {k: sum((d(r[k]) for r in results), d(0)) for k in keys}


def test_pensioner_correction_down_gives_back_what_is_no_longer_liable():
    """A pensioner's 3'000 corrected to 2'000 gives back 1'000 AHV wage; a positive payslip
    still never pays back because the allowance grew."""
    birth = dt.date(YEAR - 66, 3, 10)
    rt = rates(fak="1.2", admin="3")
    jan = sit(birthdate=birth, pension_start=C.pension_start(birth), pensioner_months=1)
    first = C.compute([wage(3000)], jan, rt)
    assert (first["ahv_wage"], first["allowance"]) == ("1600.00", "1400.00")
    corr = C.compute([wage(-3000), wage(2000)], C.Situation(**{**jan.__dict__, "previous": [first]}), rt)
    assert corr["gross"] == "-1000.00" and corr["ahv_wage"] == "-1000.00" and corr["allowance"] == "0.00"
    assert corr["employee"]["ahv"] == "-53.00" and corr["employer"]["fak"] == "-12.00" and corr["employer"]["admin"] == "-3.20"
    assert _sums([first, corr], "gross", "ahv_wage", "allowance") == {"gross": d(2000), "ahv_wage": d(600), "allowance": d(1400)}
    # corrected below the allowance: back to 0 liable, never below
    corr = C.compute([wage(-3000), wage(500)], C.Situation(**{**jan.__dict__, "previous": [first]}), rt)
    assert corr["ahv_wage"] == "-1600.00" and _sums([first, corr], "ahv_wage", "allowance") == {"ahv_wage": d(0), "allowance": d(500)}
    # a March payslip after three months of allowance does not give back January's contributions
    march = C.compute([wage(1000)], C.Situation(**{**jan.__dict__, "pensioner_months": 3, "previous": [first]}), rt)
    assert march["ahv_wage"] == "0.00" and march["allowance"] == "1000.00"


def test_back_at_the_small_wage_limit_after_contributions_stays_liable_and_warns():
    """2'600 corrected to 2'300 gives back 300 (AHV, ALV, UVG), stays liable with a warning,
    and a later payslip does not declare more than the gross."""
    rt = rates(bu="0.1", nbu="1.2")
    jan = C.compute([wage(2600)], sit(), rt)
    assert not jan["small_wage"] and jan["ahv_wage"] == jan["alv_wage"] == jan["uvg_wage"] == "2600.00"
    s = sit(previous=[jan])
    corr = C.compute([wage(-2600), wage(2300)], s, rt)
    assert not corr["small_wage"] and corr["back"]
    assert corr["ahv_wage"] == corr["alv_wage"] == corr["uvg_wage"] == "-300.00" and corr["employee"]["ahv"] == "-15.90"
    keys = C.warnings_for({}, {}, corr, s, rt, C.Settings())
    assert "small_wage_back" in keys and "small_wage" not in keys
    apr = C.compute([wage(500)], sit(date=dt.date(YEAR, 4, 25), start=dt.date(YEAR, 4, 1), end=dt.date(YEAR, 4, 30),
                                     previous=[jan, corr]), rt)
    assert apr["ahv_wage"] == "500.00" and apr["catch_up"] == "0.00" and not apr["back"]
    assert _sums([jan, corr, apr], "gross", "ahv_wage", "alv_wage") == {"gross": d(2800), "ahv_wage": d(2800), "alv_wage": d(2800)}
    # a small-wage year corrected down stays small (nothing was liable)
    small = C.compute([wage(2000)], sit(), rt)
    again = C.compute([wage(-2000), wage(1500)], sit(previous=[small]), rt)
    assert again["small_wage"] and again["ahv_wage"] == "0.00" and not again["back"]


def test_correction_after_a_catch_up_declares_no_more_than_the_gross():
    rt = rates()
    feb = dict(date=dt.date(YEAR, 2, 28), start=dt.date(YEAR, 2, 1), end=dt.date(YEAR, 2, 28))
    jan = C.compute([wage(2000)], sit(), rt)
    second = C.compute([wage(1000)], sit(**feb, previous=[jan]), rt)
    assert second["catch_up"] == "2000.00" and second["ahv_wage"] == "1000.00"
    corr = C.compute([wage(-1000), wage(400)], sit(**feb, previous=[jan, second]), rt)
    assert corr["ahv_wage"] == "-600.00" and corr["catch_up"] == "0.00" and corr["back"] and not corr["small_wage"]
    total = _sums([jan, second, corr], "gross", "ahv_wage", "catch_up", "alv_wage")
    assert total["gross"] == d(2400) and total["ahv_wage"] + total["catch_up"] == d(2400) and total["alv_wage"] == d(2400)


def test_correction_down_above_the_alv_ceiling_and_the_uvg_maximum():
    """A correction gives back ALV and UVG wages only below the ceiling / maximum."""
    rt = rates(bu="0.1")
    jan = C.compute([wage(15000)], sit(kind="culture"), rt)
    assert jan["alv_wage"] == "12350.00"
    corr = C.compute([wage(-15000), wage(14000)], sit(kind="culture", previous=[jan]), rt)
    assert corr["ahv_wage"] == "-1000.00" and corr["alv_wage"] == "0.00" and corr["employee"]["alv"] == "0.00"
    corr = C.compute([wage(-15000), wage(10000)], sit(kind="culture", previous=[jan]), rt)
    assert corr["alv_wage"] == "-2350.00"   # the year: 10'000, below the ceiling
    # a correction dated later counts the ceiling of its date: two months of 15'000, January corrected in March
    feb = C.compute([wage(15000)], sit(kind="culture", end=dt.date(YEAR, 2, 28), previous=[jan]), rt)
    assert feb["alv_wage"] == "12350.00"
    corr = C.compute([wage(-15000), wage(14000)], sit(kind="culture", date=dt.date(YEAR, 3, 31), previous=[jan, feb]), rt)
    assert corr["alv_wage"] == "0.00"
    # UVG: at the maximum, a correction gives back only what goes below it
    top = rt.get("uvg_max")
    prev = [{"gross": C.money(top + 300), "uvg_wage": C.money(top), "base": C.money(top + 300),
             "ahv_wage": C.money(top + 300), "alv_wage": "12350.00"}]
    corr = C.compute([wage(-1000)], sit(kind="culture", previous=prev), rt)
    assert corr["uvg_wage"] == "-700.00" and corr["employer"]["bu"] == "-0.70"


def test_december_paid_in_january_counts_the_alv_ceiling_up_to_the_payment():
    dec = dict(date=dt.date(YEAR, 1, 5), start=dt.date(YEAR - 1, 12, 1), end=dt.date(YEAR - 1, 12, 31))
    r = C.compute([wage(20000)], sit(kind="culture", **dec), rates())
    assert r["alv_wage"] == "12350.00" and r["ahv_wage"] == "20000.00"


def test_simplified_procedure_tax_includes_the_catch_up():
    """BGSA withholds 5% of the AHV wage declared, the catch-up included."""
    rt = rates()
    jan = C.compute([wage(2000)], sit(procedure="simplified"), rt)
    assert jan["small_wage"] and jan["employee"]["withholding"] == "0.00"
    feb = dict(date=dt.date(YEAR, 2, 28), start=dt.date(YEAR, 2, 1), end=dt.date(YEAR, 2, 28), procedure="simplified",
               previous=[jan])
    r = C.compute([wage(1000)], sit(**feb), rt)
    assert r["catch_up"] == "2000.00" and r["employee"]["withholding"] == "150.00"
    assert r["payout"] == C.money(d(1000) - d("159.00") - d("33.00") - d(150))
    # the association carries the employee's share of the catch-up: the tax stays the employee's
    r = C.compute([wage(1000)], sit(**feb, catch_up_employer=True), rt)
    assert r["employee"]["withholding"] == "150.00" and r["payout"] == C.money(d(1000) - d("53.00") - d("11.00") - d(150))
    # a correction down gives the tax back with the AHV wage
    corr = C.compute([wage(-1000), wage(800)], sit(**{**feb, "previous": [jan, r]}), rt)
    assert corr["ahv_wage"] == "-200.00" and corr["employee"]["withholding"] == "-10.00"


def test_expenses_and_manual_withholding_lines():
    lines = [wage(500), wage("38.40", "expense"), wage("20.00", "withholding")]
    r = C.compute(lines, sit(kind="culture"), rates())
    assert r["gross"] == "500.00" and r["expenses"] == "38.40"
    assert r["payout"] == C.money(d(500) - d("26.50") - d("5.50") - d(20) + d("38.40"))


# ---------------------------------------------------------------- data, booking and the ledger

@pytest.fixture
def setup(repo, ledger):
    """A culture association with a conductor (member) on CHF 400 a month."""
    with repo.write("Mitglied"):
        m = Members(repo).create({"first_name": "Dora", "last_name": "Dirigentin", "birthdate": f"{YEAR - 40}-05-05",
                                  "street": "Gasse", "house_no": "3", "postcode": "3000", "city": "Bern", "iban": IBAN})
    with repo.write("Einstellungen"):
        repo.save_settings({**repo.settings, "city": "Bern", "employment": {
            "employer_kind": "culture", "accident_insurer": "Versicherung AG", "signer": "Beat Kassier"}})
        R.save(repo, YEAR, {"fak": "1.2", "admin": "3", "bu": "0.1", "nbu": "1.2"})
        e = C.create(repo, Members(repo), {"person": m["id"], "function": "Dirigent/in", "start": f"{YEAR}-01-01",
                                           "pay": {"type": "monthly", "rate": "400"}, "hours_per_week": "3",
                                           "ahv_number": "756.1234.5678.97", "informed_on": f"{YEAR}-01-05"}, user="beat")
    return m, e


def run_and_book(repo, ledger, month=1, user="beat"):
    with repo.write("Lauf"):
        made, __ = C.run(repo, ledger, period=f"{YEAR}-{month:02d}", date=f"{YEAR}-{month:02d}-25", user=user)
    with repo.write("Buchen"):
        return C.book(repo, ledger, Members(repo), [x["id"] for x in made], user=user)


def test_employment_record_events_and_checks(repo, setup):
    m, e = setup
    assert e["id"] == "E0001" and e["iban"] == IBAN and e["pay"] == {"type": "monthly", "rate": "400.00", "holiday_pct": None}
    assert [x["kind"] for x in events.query(repo, member=m["id"])] == ["employment-started"]
    with pytest.raises(ValueError, match="AHV-Nummer"):
        with repo.write("x"):
            C.update(repo, "E0001", {"ahv_number": "756.1234.5678.90"}, user="beat")
    with pytest.raises(ValueError, match="vor dem Beginn"):
        with repo.write("x"):
            C.update(repo, "E0001", {"end": f"{YEAR - 1}-12-31"}, user="beat")
    with repo.write("ok"):
        rec, changed = C.update(repo, "E0001", {"end": f"{YEAR}-12-31", "waives_allowance": True}, user="beat")
    assert changed == ["end", "waives_allowance"] or set(changed) == {"end", "waives_allowance"}
    kinds = [x["kind"] for x in events.query(repo, member=m["id"])]
    assert kinds[1:] == ["employment-allowance-waived", "employment-changed", "employment-ended"]
    assert all("amount" not in x and "rate" not in x for x in events.query(repo, member=m["id"]))   # IDs only


def test_book_the_worked_example_to_the_cent(repo, ledger, setup):
    m, e = setup
    (number,) = run_and_book(repo, ledger)
    assert number == f"L{YEAR}-0001"
    L = Ledger(repo)
    ps = C.payslip(repo, L, number)
    assert ps.status == C.BOOKED and ps.payable and ps.payout == d("374.40")
    t = L.txn(ps.txn_id)
    postings = {p.account.split(":")[1].split("-")[0] if p.account.count(":") == 1 else p.account.rsplit(":", 1)[1]: p.amount
                for p in t.postings}
    assert postings == {"5000": d("400.00"), "5700": d("32.05"), "2270": d("-57.25"), "2271": d("-0.40"),
                        m["id"]: d("-374.40")}
    assert t.kind == C.WAGE and t.meta["payslip"] == number and t.meta["member"] == m["id"] and t.meta["employment"] == "E0001"
    assert t.document is None   # never a document: the finance voucher route would show the breakdown
    assert L.errors() == [] and not (repo.path / "employment" / "drafts").exists() or not list((repo.path / "employment" / "drafts").iterdir())
    assert L.account_by_role("social_payable").number == "2270"
    rec = ps.record
    assert rec["rates_used"]["fak"] == "1.2" and rec["result"]["net"] == "374.40"
    assert [x["kind"] for x in events.query(repo, "employment-payslip-booked")] == ["employment-payslip-booked"]


def test_numbers_without_gaps_and_rates_snapshot(repo, ledger, setup):
    run_and_book(repo, ledger, 1)
    with repo.write("Lauf"):
        made, __ = C.run(repo, ledger, period=f"{YEAR}-02", date=f"{YEAR}-02-25", user="beat")
        C.discard_draft(repo, made[0]["id"])         # a discarded draft never had a number
    with repo.write("Sätze"):
        R.save(repo, YEAR, {"fak": "2.0"})
    (number,) = run_and_book(repo, ledger, 3)
    assert number == f"L{YEAR}-0002"
    assert C.payslip(repo, ledger, f"L{YEAR}-0001").record["rates_used"]["fak"] == "1.2"   # unchanged
    assert C.payslip(repo, ledger, number).record["result"]["employer"]["fak"] == "8.00"


def test_correct_unpaid_reverses_and_paid_makes_a_correction(repo, ledger, setup):
    (number,) = run_and_book(repo, ledger)
    ps = C.payslip(repo, ledger, number)
    with repo.write("Korrektur"):
        new = C.correct(repo, ledger, ps, reason="falscher Ansatz", user="beat")
    assert C.payslip(repo, Ledger(repo), number).status == C.CANCELLED and new["replaces"] == number
    L = Ledger(repo)
    storno = L.txn(L.txn(ps.txn_id).reversed_by)
    assert storno.meta["payslip"] == number and storno.meta["employment"] == "E0001"   # ledger_links copied
    with repo.write("Neu"):
        C.update_draft(repo, new["id"], {"lines": [wage(450)]})
        (second,) = C.book(repo, L, Members(repo), [new["id"]], user="beat")
    ps2 = C.payslip(repo, Ledger(repo), second)
    with repo.write("Bezahlt"):
        C.pay(Ledger(repo), [ps2], date=TODAY, money_account=Ledger(repo).by_number("1020"), user="beat")
    ps2 = C.payslip(repo, Ledger(repo), second)
    assert ps2.status == C.PAID
    with pytest.raises(ValueError, match="ausbezahlt"):   # the payment blocks reversing the wage
        with repo.write("x"):
            Ledger(repo).reverse(ps2.txn_id)
    with repo.write("Korrektur bezahlt"):
        corr = C.correct(repo, Ledger(repo), ps2, reason="Nachtrag", user="beat")
    assert corr["corrects"] == second and len(corr["lines"]) == 2 and corr["lines"][0]["locked"]
    with repo.write("ändern"):
        corr = C.update_draft(repo, corr["id"], {"lines": [wage(500)]})    # the locked negated line stays
        (third,) = C.book(repo, Ledger(repo), Members(repo), [corr["id"]], user="beat")
    r3 = C.payslip(repo, Ledger(repo), third).record
    assert r3["result"]["gross"] == "50.00" and r3["corrects"] == second
    summ = C.summary(repo, Ledger(repo), Members(repo), YEAR)
    assert summ["people"][0]["gross"] == d("500.00")   # 450 and the correction add up


def test_correcting_a_paid_payslip_charges_no_bvg_again(repo, ledger, setup):
    """The fund's monthly amounts were booked with the paid payslip; a correction of +100
    pays out the difference and leaves BVG, the 2272 liability and Form 11 field 10.1 alone."""
    m, e = setup
    with repo.write("BVG"):
        C.update(repo, "E0001", {"pay": {"type": "monthly", "rate": "2500"},
                                 "bvg": {"employee": "150", "employer": "150"}}, user="beat")
    (number,) = run_and_book(repo, ledger, 3)
    ps = C.payslip(repo, Ledger(repo), number)
    assert ps.payout == d("2190.00") and ps.record["result"]["employee"]["bvg"] == "150.00"
    with repo.write("Bezahlt"):
        C.pay(Ledger(repo), [ps], date=TODAY, money_account=Ledger(repo).by_number("1020"), user="beat")
    with repo.write("Korrektur"):
        corr = C.correct(repo, Ledger(repo), C.payslip(repo, Ledger(repo), number), reason="Lohnerhöhung", user="beat")
        corr = C.update_draft(repo, corr["id"], {"lines": [wage(2600)]})
    ev = C.evaluate(repo, Ledger(repo), Members(repo), corr)
    res = ev["result"]
    assert res["gross"] == "100.00" and res["employee"]["bvg"] == res["employer"]["bvg"] == "0.00"
    assert res["payout"] == "93.60" and "negative_payout" not in ev["warnings"]
    assert "bvg_threshold" not in ev["warnings"]   # still insured
    # unchanged amount: nothing at all
    same = C.compute([*corr["lines"][:1], wage(2500)], ev["situation"], ev["rates"])
    assert same["payout"] == "0.00" and same["employee_total"] == "0.00"
    with repo.write("Buchen"):
        (second,) = C.book(repo, Ledger(repo), Members(repo), [corr["id"]], user="beat")
    L = Ledger(repo)
    pension = L.account_by_role("pension_payable").name
    assert L.balances().get(pension) == d("-300.00")   # 150 + 150 for March, once
    cert = C.certificate(repo, L, Members(repo), C.employment(repo, "E0001"), YEAR)
    assert cert["fields"]["8"] == "2600.00" and cert["fields"]["10.1"] == "150.00" and cert["fields"]["9"] == "166.40"
    # recomputing the booked correction (as the API's view does) gives the same figures
    s = C.situation(repo, L, Members(repo), C.employment(repo, "E0001"), C.payslip(repo, L, second).record, exclude=second)
    assert s.bvg == (d(0), d(0))


def test_december_paid_in_january_year_boundaries(repo, ledger, setup):
    """A pensioner's December wage paid on 5 January gets the allowance of January only,
    the next payslip no negative allowance, and the declaration and Form 11 a period from <= to."""
    m, e = setup
    birth = f"{YEAR - 67}-03-10"
    with repo.write("Rentner"):
        Members(repo).update(m["id"], {"birthdate": birth}, board=True)
        C.update(repo, "E0001", {"start": f"{YEAR - 1}-01-01", "pay": {"type": "monthly", "rate": "3000"}}, user="beat")
        dec = C.new_draft(repo, C.employment(repo, "E0001"), start=f"{YEAR - 1}-12-01", end=f"{YEAR - 1}-12-31",
                          date=f"{YEAR}-01-05", lines=[wage(3000)], user="beat")
    ev = C.evaluate(repo, ledger, Members(repo), dec)
    assert ev["situation"].pensioner_months == 1
    assert ev["result"]["ahv_wage"] == "1600.00" and ev["result"]["allowance"] == "1400.00"
    assert "previous_year" in ev["warnings"]
    with repo.write("Buchen"):
        C.book(repo, ledger, Members(repo), [dec["id"]], user="beat")
    L = Ledger(repo)
    (row,) = C.summary(repo, L, Members(repo), YEAR)["people"]
    assert (row["from"], row["to"]) == (dt.date(YEAR, 1, 1), dt.date(YEAR, 1, 5))
    declared, __ = C.declaration(C.summary(repo, L, Members(repo), YEAR))
    assert declared[0]["from"] <= declared[0]["to"]
    cert = C.certificate(repo, L, Members(repo), C.employment(repo, "E0001"), YEAR)
    assert cert["E"] == {"from": f"{YEAR}-01-01", "to": f"{YEAR}-01-05"}
    # the January payslip: one month of allowance so far, no negative allowance
    with repo.write("Januar"):
        jan = C.new_draft(repo, C.employment(repo, "E0001"), start=f"{YEAR}-01-01", end=f"{YEAR}-01-31",
                          date=f"{YEAR}-01-25", lines=[wage(3000)], user="beat")
    r = C.evaluate(repo, Ledger(repo), Members(repo), jan)["result"]
    assert r["ahv_wage"] == "3000.00" and r["allowance"] == "0.00"
    assert "previous_year" not in C.evaluate(repo, Ledger(repo), Members(repo), jan)["warnings"]


def test_no_birthdate_blocks_booking(repo, ledger, setup):
    m, e = setup
    with repo.write("Geburtsdatum weg"):
        Members(repo).update(m["id"], {"birthdate": ""}, board=True)
    with repo.write("Lauf"):
        made, __ = C.run(repo, ledger, period=f"{YEAR}-01", date=f"{YEAR}-01-25", user="beat")
    assert "no_birthdate" in C.evaluate(repo, ledger, Members(repo), made[0])["warnings"]
    with pytest.raises(ValueError, match="Geburtsdatum"):
        with repo.write("Buchen"):
            C.book(repo, ledger, Members(repo), [made[0]["id"]], user="beat")
    assert C.payslips(repo, Ledger(repo)) == []


def test_closed_period_is_refused(repo, ledger, setup):
    with repo.write("Abschluss"):
        repo.save_settings({**repo.settings, "closed_through": f"{YEAR}-01-31"})
    with repo.write("Lauf"):
        made, __ = C.run(repo, ledger, period=f"{YEAR}-01", date=f"{YEAR}-01-25", user="beat")
    with pytest.raises(ValueError, match="abgeschlossen"):
        with repo.write("Buchen"):
            C.book(repo, ledger, Members(repo), [made[0]["id"]], user="beat")


def test_warning_keys(repo, ledger, setup):
    m, e = setup
    with repo.write("ändern"):
        repo.save_settings({**repo.settings, "employment": {"employer_kind": "sport", "procedure": "simplified"}})
        C.update(repo, "E0001", {"pay": {"type": "monthly", "rate": "2500"}, "ahv_number": "", "informed_on": None,
                                 "withholding": True, "iban": ""}, user="beat")
    rec = {"employment": "E0001", "person": m["id"], "period": {"from": f"{YEAR}-03-01", "to": f"{YEAR}-03-31"},
           "date": f"{YEAR}-03-25", "lines": [wage(70000)]}
    keys = C.evaluate(repo, ledger, Members(repo), rec)["warnings"]
    for key in ("simplified_limit_person", "simplified_limit_total", "bvg_threshold", "sport_uvg_limit",
                "no_accident_insurer", "fak_claim", "no_ahv_number", "informed_late", "no_iban"):
        assert key in keys, key
    assert "withholding_ordinary" not in keys   # simplified: the 5% tax is computed
    assert set(keys) <= set(C.WARNINGS)
    with repo.write("ordentlich"):
        repo.save_settings({**repo.settings, "employment": {"employer_kind": "other"}})
        R.save(repo, YEAR, {"fak": ""})
        C.update(repo, "E0001", {"pay": {"type": "monthly", "rate": "100"}}, user="beat")
    keys = C.evaluate(repo, ledger, Members(repo), {**rec, "lines": [wage(100)]})["warnings"]
    assert "withholding_ordinary" in keys and "small_wage" in keys and "uvg_all_small" in keys
    keys = C.evaluate(repo, ledger, Members(repo), {**rec, "lines": [wage(3000)]})["warnings"]
    assert "rates_missing" in keys and "culture_no_exemption" not in keys


def test_ended_employments_and_yearly_allowances_do_not_mislead(repo, ledger, setup):
    m, e = setup
    with repo.write("ändern"):
        repo.save_settings({**repo.settings, "employment": {"employer_kind": "other", "accident_insurer": "V AG"}})
        # last year a big allowance, ended: it says nothing about this year's small wage
        C.create(repo, Members(repo), {"person": m["id"], "function": "Alt", "start": f"{YEAR - 1}-01-01",
                                       "end": f"{YEAR - 1}-12-31", "pay": {"type": "allowance", "rate": "9000"}},
                 user="beat")
        C.update(repo, "E0001", {"pay": {"type": "hourly", "rate": "30"}}, user="beat")
    rec = {"employment": "E0001", "person": m["id"], "period": {"from": f"{YEAR}-03-01", "to": f"{YEAR}-03-31"},
           "date": f"{YEAR}-03-25", "lines": [wage(300)]}
    ev = C.evaluate(repo, ledger, Members(repo), rec)
    assert ev["situation"].expected is None and ev["result"]["small_wage"] is True
    # a yearly allowance of 3'000 paid in December: no BVG or family-allowance hint from one month
    with repo.write("Pauschale"):
        C.update(repo, "E0001", {"pay": {"type": "allowance", "rate": "3000"}}, user="beat")
    dec = {**rec, "period": {"from": f"{YEAR}-12-01", "to": f"{YEAR}-12-31"}, "date": f"{YEAR}-12-20",
           "lines": [wage(3000)]}
    keys = C.evaluate(repo, ledger, Members(repo), dec)["warnings"]
    assert "bvg_threshold" not in keys and "fak_claim" not in keys
    # the same 3'000 as one month of a monthly wage without an end: both hints
    with repo.write("Monat"):
        C.update(repo, "E0001", {"pay": {"type": "monthly", "rate": "3000"}}, user="beat")
    keys = C.evaluate(repo, ledger, Members(repo), dec)["warnings"]
    assert "bvg_threshold" in keys and "fak_claim" in keys


def test_hourly_entries_with_holiday_supplement_and_runs_skip_what_exists(repo, ledger, setup):
    m, __ = setup
    with repo.write("Stundenlohn"):
        e = C.create(repo, Members(repo), {"person": m["id"], "function": "Reinigung", "start": f"{YEAR}-01-01",
                                           "pay": {"type": "hourly", "rate": "30", "holiday_pct": "8.33"}}, user="beat")
        C.add_entry(repo, e["id"], date=f"{YEAR}-01-10", units="2.5", text="Probelokal", user="beat")
        C.add_entry(repo, e["id"], date=f"{YEAR}-01-20", units="1.5", text="", user="beat")
        C.add_entry(repo, e["id"], date=f"{YEAR}-02-02", units="2", text="", user="beat")
    with pytest.raises(ValueError, match="läuft die Anstellung nicht"):
        with repo.write("x"):
            C.add_entry(repo, e["id"], date=f"{YEAR - 1}-12-31", units="1", text="", user="beat")
    with repo.write("Lauf"):
        made, skipped = C.run(repo, ledger, period=f"{YEAR}-01", date=f"{YEAR}-01-31", user="beat")
    hourly = next(x for x in made if x["employment"] == e["id"])
    assert hourly["lines"][0]["units"] == "4.0" and hourly["lines"][0]["amount"] == "120.00"
    assert hourly["lines"][1] == {"type": "holiday", "text": "Ferienentschädigung 8.33%", "amount": "10.00", "field": "1"}
    with repo.write("nochmals"):
        made2, skipped2 = C.run(repo, ledger, period=f"{YEAR}-01", date=f"{YEAR}-01-31", user="beat")
    assert made2 == [] and len(skipped2) == 2
    with repo.write("März"):
        made3, skipped3 = C.run(repo, ledger, period=f"{YEAR}-03", date=f"{YEAR}-03-31", user="beat")
    assert [x["employment"] for x in made3] == ["E0001"] and skipped3[0]["employment"] == e["id"]


def test_pay_social_payment_and_pain001(repo, ledger, setup):
    (number,) = run_and_book(repo, ledger)
    L = Ledger(repo)
    with repo.write("AHV bezahlt"):
        txn = C.social_payment(L, target="ahv", amount="57.25", date=TODAY, money_account=L.by_number("1020"), user="beat")
    L = Ledger(repo)
    assert L.txn(txn).kind == C.SOCIAL and L.account_balance(L.account_by_role("social_payable").name) == 0
    with pytest.raises(ValueError, match="wofür"):
        with repo.write("x"):
            C.social_payment(L, target="x", amount="1", date=TODAY, money_account=L.by_number("1020"), user="beat")
    ps = C.payslip(repo, L, number)
    xml = pain001.build(pain001.PaymentFile(pain001.debtor(repo.settings, pain001.normalize_iban("CH5604835012345678009")),
                                            TODAY, "CHF", [pain001.Transfer(ps.number, ps.payout, pain001.Party(
                                                "Dora Dirigentin", pain001.normalize_iban(IBAN), city="Bern"))]))
    root = ET.fromstring(xml)
    ns = {"p": pain001.NS}
    assert root.find(".//p:EndToEndId", ns).text == number and root.find(".//p:InstdAmt", ns).text == "374.40"


def test_bank_matching_of_payslips(repo, ledger, setup):
    from zaeme.modules.bank import core as bank

    (number,) = run_and_book(repo, ledger)
    due = [bank.Due(number, d("374.40"), "CH9300762011623852957", "Dora Dirigentin", module="employment")]
    from test_bank import camt053, debit
    st = bank.parse(camt053(debit("374.40", "L1", name="Dora", e2e=number),
                            debit("374.40", "L2", name="Dora", iban="CH9300762011623852957")))
    props = bank.match(st, [], set(), {}, claims=due)
    assert props[0].action == bank.CLAIM and props[0].how == bank.BY_PAYSLIP and not props[0].needs_review
    assert props[1].action == bank.BOOKING and props[1].claim is None   # the payslip is taken by the first line


def test_year_summary_declaration_and_certificate(repo, ledger, setup):
    m, e = setup
    for month in (1, 2, 3):
        run_and_book(repo, ledger, month)
    L = Ledger(repo)
    summ = C.summary(repo, L, Members(repo), YEAR)
    (row,) = summ["people"]
    assert row["gross"] == d("1200.00") and row["ahv_total"] == d("1200.00") and row["ee_ahv"] == d("63.60")
    assert row["from"] == dt.date(YEAR, 1, 1) and row["to"] == dt.date(YEAR, 3, 31) and row["ahv_number"] == "756.1234.5678.97"
    declared, small = C.declaration(summ)
    assert [r["name"] for r in declared] == ["Dora Dirigentin"] and small == []
    cert = C.certificate(repo, L, Members(repo), e, YEAR)
    f = cert["fields"]
    assert f["1"] == "1200.00" and f["8"] == "1200.00" and f["9"] == "76.80" and f["11"] == "1123.20"
    assert cert["C"]["ahv_number"] == "756.1234.5678.97" and cert["I"] == "Beat Kassier"
    for data in (documents.certificate(repo.settings, cert, m),
                 documents.declaration(repo.settings, YEAR, declared, small, "Kasse"),
                 documents.payslip(repo.settings, C.payslip(repo, L, f"L{YEAR}-0001").record, m, number=f"L{YEAR}-0001")):
        assert data.startswith(b"%PDF")


def test_pdfs_render_in_every_language(repo, ledger, setup):
    m, __ = setup
    (number,) = run_and_book(repo, ledger)
    rec = C.payslip(repo, ledger, number).record
    for lang in ("de", "fr", "it", "en"):
        assert documents.payslip(repo.settings, rec, {**m, "language": lang}, number=number).startswith(b"%PDF")


def test_rates_defaults_with_source_and_copy_for_unknown_years(repo):
    rt = R.defaults(2027)
    assert rt.values["bgsa_person"] == d("23040") and "Bundesrat" in rt.sources["bgsa_person"]
    assert rt.values["fak"] is None and not rt.copied
    assert R.defaults(2031).copied and R.defaults(2031).values["ahv_employee"] == d("5.3")
    with repo.write("2030"):
        R.save(repo, 2027, {"fak": "1.5"})
    assert R.get(repo, 2027).stored and R.get(repo, 2027).values["fak"] == d("1.5")
    with repo.write("Standard"):
        restored = R.save(repo, 2027, {"ahv_employee": "6"})
        restored = R.save(repo, 2027, restore=True)
    assert restored.values["ahv_employee"] == d("5.3") and restored.values["fak"] == d("1.5")   # own rates stay
    with pytest.raises(ValueError, match="Ungültiger Wert"):
        R.save(repo, 2027, {"ahv_employee": "120"})


def test_retention_export_and_forgetting(repo, ledger, setup):
    m, __ = setup
    run_and_book(repo, ledger)
    until = C.keep_until(repo, m["id"])
    assert until == dt.date(YEAR + 10, 12, 31)
    data = C.personal_data(repo, m["id"])
    assert data["employments"][0]["id"] == "E0001" and data["payslips"][0]["number"] == f"L{YEAR}-0001"
    assert C.personal_data(repo, None)["payslips"] == []
    with repo.write("Person"):
        p = C.save_person(repo, {"first_name": "Paul", "last_name": "Putz", "birthdate": "1980-01-01"})
    with repo.write("weg"):
        C.delete_person(repo, p["id"])   # no payslips, no employment: may go
    assert C.person_file(repo, p["id"]) is None


def test_module_is_off_for_new_associations_and_registered():
    mod = M.MODULES["employment"]
    assert not mod.default_new and set(mod.permissions) == {"employment.read", "employment.write"}
    assert set(mod.ledger_links) == {"payslip", "employment", "person"} and "employment-archive" in mod.jobs
    assert mod.permissions["employment.read"].roles == ("treasurer", "auditor", "admin")
    assert "board" not in mod.permissions["employment.write"].roles
    assert "employment" not in M.enabled({})


def test_hooks(repo, ledger, setup):
    m, __ = setup
    (number,) = run_and_book(repo, ledger)

    class Ctx:
        def __init__(self):
            self.repo, self.ledger, self.members = repo, Ledger(repo), Members(repo)
    ctx = Ctx()
    assert hooks.personal_data(ctx, m["id"])["employment"]["payslips"][0]["number"] == number
    assert hooks.keep_until(ctx, m["id"]).year == YEAR + 10
    assert hooks.delete_blockers(ctx, m["id"])   # a running employment
    (due,) = hooks.bank_candidates(ctx)
    assert due.id == number and due.amount == d("374.40") and due.module == "employment" and due.iban.startswith("CH93")
    with repo.write("Bank"):
        hooks.bank_pay(ctx, ctx.ledger, number, date=TODAY, money_account=ctx.ledger.by_number("1020"), user="beat",
                       meta={"bank_ref": "B1"})
    assert C.payslip(repo, Ledger(repo), number).status == C.PAID


# ---------------------------------------------------------------- API

def _new(client, **kw):
    body = {"new_person": {"first_name": "Paula", "last_name": "Probst", "birthdate": f"{YEAR - 35}-02-02",
                           "street": "Weg", "house_no": "1", "postcode": "3000", "city": "Bern", "iban": IBAN},
            "function": "Dirigent/in", "start": f"{YEAR}-01-01", "pay_type": "monthly", "rate": "400",
            "hours_per_week": "3", "ahv_number": "756.1234.5678.97", "informed_on": f"{YEAR}-01-02"}
    body.update(kw)
    r = client.post("/api/employment", body)
    assert r.status_code == 201, r.text
    return r.json()


def _configure(client):
    r = client.put("/api/employment/settings", {"employer_kind": "culture", "accident_insurer": "Versicherung AG",
                                                 "compensation_office": "AK Bern", "signer": "Beat Kassier"})
    assert r.status_code == 200, r.text
    r = client.put(f"/api/employment/rates/{YEAR}", {"values": {"fak": "1.2", "admin": "3", "bu": "0.1", "nbu": "1.2"}})
    assert r.status_code == 200, r.text


def _book(client, month=1, employments=None):
    r = client.post("/api/employment/runs", {"period": f"{YEAR}-{month:02d}", "date": f"{YEAR}-{month:02d}-25",
                                             **({"employments": employments} if employments else {})})
    assert r.status_code == 201, r.text
    ids = [x["id"] for x in r.json()["drafts"]]
    r = client.post("/api/employment/drafts/book", {"ids": ids})
    assert r.status_code == 200, r.text
    return r.json()["numbers"]


def test_api_full_flow_employment_run_book_payout_bank_import(client_for, demo):
    from test_bank import camt053, debit

    beat = client_for("beat")
    _configure(beat)
    created = _new(beat)
    eid, pid = created["id"], created["person"]   # the demo has its conductor already (E0001, P0001)
    assert eid == "E0002" and pid == "P0002"
    view = beat.get(f"/api/employment/{eid}").json()
    assert view["employment"]["rate"] == "400.00" and view["person"]["name"] == "Paula Probst"
    assert view["expected_yearly"] == "4800.00"
    # a draft, its computation, a line changed, the draft PDF
    r = beat.post("/api/employment/runs", {"period": f"{YEAR}-01", "date": f"{YEAR}-01-25"})
    (draft,) = r.json()["drafts"]   # the demo's January is booked already: skipped
    assert [s["employment"] for s in r.json()["skipped"]] == ["E0001"]
    dv = beat.get(f"/api/employment/drafts/{draft['id']}").json()
    assert dv["draft"]["result"]["net"] == "374.40" and dv["draft"]["result"]["employer_total"] == "32.05"
    assert {lt["key"] for lt in dv["line_types"]} >= {"wage", "expense", "withholding"}
    lines = [{k: v for k, v in ln.items() if k in ("type", "text", "units", "rate", "amount", "field")} for ln in dv["draft"]["lines"]]
    r = beat.put(f"/api/employment/drafts/{draft['id']}", {"period_from": f"{YEAR}-01-01", "period_to": f"{YEAR}-01-31",
                                                           "date": f"{YEAR}-01-25",
                                                           "lines": lines + [{"type": "expense", "text": "Bahn", "amount": "38.40"}]})
    assert r.status_code == 200, r.text and r.json()["draft"]["result"]["payout"] == "412.80"
    assert beat.get(f"/api/employment/drafts/{draft['id']}/pdf").content.startswith(b"%PDF")
    r = beat.post("/api/employment/drafts/book", {"ids": [draft["id"]]})
    assert r.status_code == 200, r.text
    (number,) = r.json()["numbers"]
    assert demo.jobs.waiting("employment-archive")
    ps = beat.get(f"/api/employment/payslips/{number}").json()["payslip"]
    assert ps["status"] == "gebucht" and ps["result"]["payout"] == "412.80" and ps["lines"][-1]["type"] == "expense"
    assert beat.get(f"/api/employment/payslips/{number}/pdf").content.startswith(b"%PDF")
    listed = beat.get("/api/employment/payslips").json()
    assert listed["payable_count"] == 1 and listed["payable_sum"] == "412.80" and listed["payable_without_iban"] == []
    # the payment file: the payslip number is the end-to-end id
    r = beat.get("/api/employment/payouts", params={"iban": "CH5209000000250012345", "date": TODAY.isoformat()})
    assert r.status_code == 200, r.text
    root = ET.fromstring(r.content)
    ns = {"p": pain001.NS}
    assert root.find(".//p:EndToEndId", ns).text == number and root.find(".//p:InstdAmt", ns).text == "412.80"
    assert root.find(".//p:Cdtr/p:Nm", ns).text == "Paula Probst"
    # the bank import recognises the payout and books it
    xml = camt053(debit("412.80", "W1", name="Paula Probst", e2e=number, iban=IBAN.replace(" ", "")))
    up = beat.post("/api/bank/imports", files={"file": ("auszug.xml", xml, "application/xml")})
    assert up.status_code == 201, up.text
    token = up.json()["token"]
    line = beat.get(f"/api/bank/imports/{token}").json()["lines"][0]
    assert line["action"] == "claim" and line["claim"]["module"] == "employment" and line["claim"]["id"] == number
    assert not line["needs_review"]
    r = beat.post(f"/api/bank/imports/{token}", {"money": Ledger(demo).by_number(1020), "lines": [{"index": 0, "take": True}]})
    assert r.status_code == 200, r.text
    assert r.json()["wages"] == 1 and "Lohnzahlungen" in r.json()["message"]
    assert beat.get(f"/api/employment/payslips/{number}").json()["payslip"]["status"] == "bezahlt"
    L = Ledger(demo)
    assert L.errors() == [] and L.account_balance(L.payable_account(pid, create=False)) == 0
    # the journal shows the booking with the total, never a document with the breakdown
    t = L.txn(ps["txn_id"])
    assert t.document is None and t.payee == "Paula Probst"
    # the year: summary, declaration, Lohnausweis figures
    y = beat.get(f"/api/employment/year/{YEAR}").json()
    paula = next(r for r in y["people"] if r["name"] == "Paula Probst")
    assert paula["gross"] == "400.00" and paula["ahv_number"] == "756.1234.5678.97" and paula["payslips"] == 1
    assert {"employment": eid, "person_name": "Paula Probst", "function": "Dirigent/in"} in y["certificates"]
    assert y["total"]["gross"] == C.money(sum(d(r["gross"]) for r in y["people"]))
    csv_text = beat.get(f"/api/employment/year/{YEAR}/declaration/csv").content.decode("utf-8-sig")
    assert "756.1234.5678.97;Paula Probst" in csv_text and ";400.00;" in csv_text
    assert beat.get(f"/api/employment/year/{YEAR}/declaration/pdf").content.startswith(b"%PDF")
    assert beat.post(f"/api/employment/year/{YEAR}/declaration").status_code == 200
    assert beat.get(f"/api/employment/year/{YEAR}").json()["declaration_submitted"]
    cert = beat.get(f"/api/employment/{eid}/certificate/{YEAR}").json()
    assert cert["fields"]["8"] == "400.00" and cert["fields"]["13.1.1"] == "38.40" and cert["fields"]["11"] == "374.40"
    assert beat.get(f"/api/employment/{eid}/certificate/{YEAR}/pdf").content.startswith(b"%PDF")
    # paid: a correction payslip, booked like any other
    r = beat.post(f"/api/employment/payslips/{number}/correct", {"reason": "Spesen doppelt"})
    assert r.status_code == 201, r.text
    assert beat.get(f"/api/employment/drafts/{r.json()['id']}").json()["draft"]["corrects"] == number


def test_api_permissions_board_member_auditor_and_own_payslips(client_for, demo):
    from zaeme.core.auth import Users
    from zaeme.testing import PW

    with demo.write("Vorstand"):
        Users(demo).create("vera", "M0006", ["board"], password=PW)
        Members(demo).update("M0004", {"birthdate": f"{YEAR - 30}-04-04", "iban": IBAN}, board=True)
    beat = client_for("beat")
    _configure(beat)
    r = beat.post("/api/employment", {"person": "M0004", "function": "Trainer/in", "start": f"{YEAR}-01-01",
                                      "pay_type": "monthly", "rate": "300"})
    assert r.status_code == 201, r.text
    eid = r.json()["id"]
    (number,) = _book(beat)
    reads = ["/api/employment", "/api/employment/E0001", "/api/employment/payslips", "/api/employment/drafts",
             f"/api/employment/year/{YEAR}", f"/api/employment/rates/{YEAR}", "/api/employment/settings",
             "/api/employment/people", f"/api/employment/year/{YEAR}/declaration/csv"]
    writes = [("post", "/api/employment/runs", {"period": f"{YEAR}-02"}), ("post", "/api/employment/drafts/book", {"ids": []}),
              ("put", "/api/employment/settings", {}), ("post", "/api/employment/payslips/pay", {"numbers": [], "money": ""}),
              ("post", "/api/employment", {}), ("put", f"/api/employment/rates/{YEAR}", {"values": {}}),
              ("post", "/api/employment/social-payments", {"target": "ahv", "amount": "1", "money": ""})]
    for who in ("vera", "dario"):
        c = client_for(who)
        for url in reads:
            assert c.get(url).status_code == 403, (who, url)
        for method, url, body in writes:
            assert getattr(c, method)(url, body).status_code == 403, (who, url)
        assert c.get("/api/employment/payouts").status_code == 403
    carla = client_for("carla")   # the auditor reads, never writes
    for url in reads:
        assert carla.get(url).status_code == 200, url
    for method, url, body in writes:
        assert getattr(carla, method)(url, body).status_code == 403, url
    # the employee sees their own payslips and Lohnausweis, nobody else does
    dario = client_for("dario")
    mine = dario.get("/api/employment/mine").json()
    assert [p["number"] for p in mine["payslips"]] == [number] and mine["employments"][0]["certificate_years"] == [YEAR]
    assert dario.get(f"/api/employment/payslips/{number}").json()["payslip"]["own"]
    assert dario.get(f"/api/employment/payslips/{number}/pdf").status_code == 200
    assert dario.get(f"/api/employment/{eid}/certificate/{YEAR}").status_code == 200
    assert dario.get(f"/api/employment/E0001/certificate/{YEAR}").status_code == 404   # the demo's conductor
    assert dario.get("/api/employment/dashboard").json()["newest"]["number"] == number
    erika, vera = client_for("erika"), client_for("vera")
    for c in (erika, vera):
        assert c.get(f"/api/employment/payslips/{number}").status_code == 404
        assert c.get(f"/api/employment/payslips/{number}/pdf").status_code == 404
        assert c.get(f"/api/employment/{eid}/certificate/{YEAR}").status_code == 404
        assert c.get("/api/employment/mine").json()["payslips"] == []
    assert vera.get("/api/employment/dashboard").json() == {"warnings": [], "drafts": 0, "payable": 0, "newest": None}
    # the board's finance.read sees the booking in the journal, never the breakdown
    rows = vera.get("/api/finance/journal").json()["rows"]
    (txn,) = [r["txn"] for r in rows if r["txn"]["meta"].get("payslip") == number]
    assert txn["document"] is None and txn["payee"] == "Dario Beispiel"


def test_api_csrf_tokens_and_module_off(client_for, demo):
    beat = client_for("beat")
    _configure(beat)
    assert beat.c.post("/api/employment/runs", json={"period": f"{YEAR}-01"}).status_code == 403   # no CSRF header
    _new(beat)
    (number,) = _book(beat)
    # an API token never reads payroll, whatever its scope
    tok = beat.post("/api/tokens", {"name": "Tabelle", "scope": ["finance.read", "members.read"],
                                    "expires": (TODAY + dt.timedelta(days=30)).isoformat()}).json()["secret"]
    anon = client_for()
    for url in ("/api/employment", "/api/employment/payslips", f"/api/employment/payslips/{number}",
                "/api/employment/mine", f"/api/employment/year/{YEAR}"):
        assert anon.get(url, headers={"Authorization": f"Bearer {tok}"}).status_code in (401, 403), url
    anna = client_for("anna")
    mods = anna.get("/api/admin/modules").json()["modules"]
    assert anna.put("/api/admin/modules", {"modules": {m["key"]: m["chosen"] and m["key"] != "employment"
                                                       for m in mods}}).status_code == 200
    assert beat.get("/api/employment").status_code == 404
    assert beat.get(f"/api/employment/payslips/{number}").status_code == 404
    assert "employment.read" not in beat.get("/api/session").json()["user"]["permissions"]
    assert anna.put("/api/admin/modules", {"modules": {m["key"]: m["chosen"] for m in mods}}).status_code == 200
    assert beat.get(f"/api/employment/payslips/{number}").json()["payslip"]["status"] == "gebucht"


def test_api_export_while_off_and_retention_blocks_member_deletion(client_for, demo):
    with demo.write("Geburtsdatum"):
        Members(demo).update("M0004", {"birthdate": f"{YEAR - 30}-04-04"}, board=True)
    beat = client_for("beat")
    _configure(beat)
    beat.post("/api/employment", {"person": "M0004", "function": "Trainer/in", "start": f"{YEAR}-01-01",
                                  "end": f"{YEAR}-01-31", "pay_type": "monthly", "rate": "300"})
    (number,) = _book(beat)
    with demo.write("aus"):
        demo.save_settings({**demo.settings, "modules": {**demo.settings["modules"], "employment": False}})
    export = client_for("dario").get("/api/me/export.json").json()
    assert export["employment"]["payslips"][0]["number"] == number
    assert any(e["kind"] == "employment-payslip-booked" for e in export["events"])
    assert any(b["id"] for b in export["bookings"])
    # long gone, but payroll vouchers are kept 10 years
    with demo.write("ausgetreten"):
        Members(demo).update("M0004", {"status": "resigned", "left": f"{YEAR - 20}-12-31"}, board=True)
    r = client_for("anna").delete("/api/members/M0004")
    assert r.status_code == 422 and str(YEAR + 10) in r.json()["message"]


def test_api_external_person_export_and_validation(client_for, demo):
    beat = client_for("beat")
    r = beat.post("/api/employment/people", {"first_name": "Ida", "last_name": "", "birthdate": "1990-01-01"})
    assert r.status_code == 422 and "Nachname" in r.json()["message"]
    r = beat.post("/api/employment/people", {"first_name": "Ida", "last_name": "Iseli", "iban": "CH00 123"})
    assert r.status_code == 422 and "IBAN" in r.json()["message"]
    pid = beat.post("/api/employment/people", {"first_name": "Ida", "last_name": "Iseli", "birthdate": "1990-01-01"}).json()["id"]
    assert beat.post("/api/employment", {"person": pid, "function": "", "start": f"{YEAR}-01-01", "pay_type": "monthly",
                                         "rate": "100"}).status_code == 422
    assert beat.post("/api/employment", {"person": "P0999", "function": "X", "start": f"{YEAR}-01-01",
                                         "pay_type": "monthly", "rate": "100"}).status_code == 404
    e = beat.post("/api/employment", {"person": pid, "function": "Reinigung", "start": f"{YEAR}-01-01",
                                      "pay_type": "hourly", "rate": "28"}).json()
    assert beat.post(f"/api/employment/{e['id']}/entries", {"date": f"{YEAR}-01-05", "units": "3"}).status_code == 201
    entries = beat.get(f"/api/employment/{e['id']}/entries", params={"year": YEAR}).json()["entries"]
    assert entries[0]["units"] == "3"
    r = beat.put(f"/api/employment/{e['id']}", {"hours_per_week": "9"})
    assert r.json()["changed"] == ["hours_per_week"] and r.json()["inform"]
    r = beat.post(f"/api/employment/{e['id']}/contributions-request", {"on": f"{YEAR}-01-01"})
    assert r.status_code == 200
    assert beat.post(f"/api/employment/{e['id']}/contributions-request", {"on": f"{YEAR}-01-01"}).status_code == 422
    exported = beat.get(f"/api/employment/people/{pid}/export").json()
    assert exported["person"]["last_name"] == "Iseli" and exported["employments"][0]["id"] == e["id"]
    assert {x["kind"] for x in exported["events"]} >= {"employment-started", "employment-contributions-requested"}
    assert beat.delete(f"/api/employment/people/{pid}").status_code == 422   # a running employment


def test_api_texts_in_french(client_for):
    beat = client_for("beat")
    assert beat.put("/api/employment/settings", {"employer_kind": "culture"}).status_code == 200   # no insurer
    data = beat.get("/api/employment?lang=fr").json()
    assert any(w["key"] == "no_accident_insurer" and "LAA" in w["text"] for w in data["warnings"])
    assert data["pay_types"]["monthly"] == "par mois"
