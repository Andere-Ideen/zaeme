"""Module "expenses": claims with receipt, approval books the expense, payment, pain.001 (SPS)."""

import datetime as dt
import io
import xml.etree.ElementTree as ET
from decimal import Decimal

import pytest

from zaeme.core import modules as M
from zaeme.core.ledger import Ledger
from zaeme.core.members import Members
from zaeme.core.setup import create_association
from zaeme.modules.expenses import core as E
from zaeme.core import pain001

NS = {"p": pain001.NS}
TODAY = dt.date.today()
YESTERDAY = (TODAY - dt.timedelta(days=1)).isoformat()
PDF = b"%PDF-1.4\n% Quittung\n"


def photo(size=(3000, 2000)) -> bytes:
    from PIL import Image

    out = io.BytesIO()
    Image.effect_noise(size, 60).convert("RGB").save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def member(repo):
    with repo.write("Mitglied"):
        return Members(repo).create({"first_name": "Dario", "last_name": "Beispiel", "street": "Gasse",
                                     "house_no": "3", "postcode": "3000", "city": "Bern",
                                     "iban": "CH93 0076 2011 6238 5295 7"})


def submit(repo, member, amount="48.00", text="Notenständer", filename="q.pdf", data=PDF, date=YESTERDAY):
    with repo.write("Spesen"):
        return E.submit(repo, member, date=date, amount=amount, text=text, filename=filename, data=data, user="dario")


# ---------------------------------------------------------------- core

def test_submit_stores_claim_and_receipt_but_books_nothing(repo, ledger, member):
    before = len(ledger.transactions())
    rec = submit(repo, member, amount="1'234.5", text="  Noten   und Ständer ")
    assert rec["id"] == f"S{TODAY.year if YESTERDAY[:4] == str(TODAY.year) else TODAY.year - 1}-0001"
    assert rec["amount"] == "1234.50" and rec["text"] == "Noten und Ständer" and rec["status"] == "submitted"
    assert (repo.path / rec["receipt"]).read_bytes() == PDF and rec["receipt"].startswith("documents/")
    assert (repo.path / "expenses" / f"{rec['id']}.yaml").exists()
    assert len(Ledger(repo).transactions()) == before
    c = E.get(repo, ledger, rec["id"])
    assert c.status == E.SUBMITTED and not c.payable and c.amount == Decimal("1234.50")
    assert E.next_id(repo, int(rec["id"][1:5])).endswith("-0002")


def test_receipt_photos_are_made_small(repo, member):
    rec = submit(repo, member, filename="IMG_0001.PNG", data=photo())
    assert rec["receipt"].endswith(".jpg") and rec["receipt_name"] == "IMG_0001.PNG"
    from PIL import Image
    with Image.open(repo.path / rec["receipt"]) as img:
        assert max(img.size) <= 2000


@pytest.mark.parametrize("kw, message", [
    ({"amount": "0"}, "grösser als 0"), ({"amount": "-5"}, "grösser als 0"), ({"amount": "abc"}, "Ungültiger Betrag"),
    ({"amount": "100000.01"}, "zu gross"), ({"text": " "}, "wofür"), ({"text": "x" * 201}, "zu lang"),
    ({"date": ""}, "Datum fehlt"), ({"date": (TODAY + dt.timedelta(days=2)).isoformat()}, "Zukunft"),
    ({"filename": "q.exe"}, "PDF oder Foto"), ({"data": b""}, "Quittung fehlt"),
])
def test_submit_checks_its_input(repo, member, kw, message):
    with pytest.raises(ValueError, match=message):
        submit(repo, member, **kw)
    assert not E.records(repo)


def test_approve_books_expense_against_what_is_owed_to_the_member(repo, ledger, member):
    c = E.get(repo, ledger, submit(repo, member)["id"])
    with repo.write("ok"):
        txn_id = E.approve(repo, ledger, c, member, account=ledger.by_number("4400"), user="beat")
    t = Ledger(repo).txn(txn_id)
    assert t.kind == "claim" and t.meta["claim"] == c.id and t.meta["member"] == member["id"]
    assert t.document == c.receipt                       # the receipt is the voucher of the booking
    assert {p.account: p.amount for p in t.postings} == {ledger.by_number("4400"): Decimal("48.00"),
                                                         f"{ledger.by_number('2000')}:{member['id']}": Decimal("-48.00")}
    c = E.get(repo, ledger, c.id)
    assert c.status == E.APPROVED and c.payable and c.txn_id == txn_id and c.record["decided_by"] == "beat"
    with pytest.raises(ValueError, match="schon erledigt"):
        with repo.write("nochmals"):
            E.approve(repo, ledger, c, member, account=ledger.by_number("4400"), user="beat")


def test_approve_needs_an_open_expense_account_and_period(repo, ledger, member):
    c = E.get(repo, ledger, submit(repo, member)["id"])
    for account in (ledger.by_number("1020"), "Expenses:Erfunden", ""):
        with pytest.raises(ValueError, match="Aufwandkonto"):
            with repo.write("x"):
                E.approve(repo, ledger, c, member, account=account, user="beat")
    cfg = repo.settings
    cfg["closed_through"] = YESTERDAY
    with repo.write("Abschluss"):
        repo.save_settings(cfg)
    with pytest.raises(ValueError, match="abgeschlossen"):
        with repo.write("x"):
            E.approve(repo, ledger, c, member, account=ledger.by_number("4400"), user="beat")
    assert E.get(repo, ledger, c.id).status == E.SUBMITTED   # nothing stays half done
    with repo.write("heute"):
        E.approve(repo, ledger, c, member, account=ledger.by_number("4400"), date=TODAY, user="beat")
    assert E.get(repo, ledger, c.id).status == E.APPROVED


def test_approve_puts_the_expense_on_a_project(repo, ledger, member):
    from zaeme.core import projects as P

    with repo.write("Projekte"):
        P.save(repo, ledger, [{"key": "lager", "label": "Lager"}, {"key": "alt", "label": "Alt", "active": False}])
    c = E.get(repo, ledger, submit(repo, member)["id"])
    for bad in ("erfunden", "alt"):
        with pytest.raises(ValueError, match="Projekt"):
            with repo.write("x"):
                E.approve(repo, ledger, c, member, account=ledger.by_number("4400"), user="beat", project=bad)
    assert E.get(repo, ledger, c.id).status == E.SUBMITTED
    with repo.write("ok"):
        txn_id = E.approve(repo, ledger, c, member, account=ledger.by_number("4400"), user="beat", project="lager")
    assert Ledger(repo).txn(txn_id).project == "lager" and E.get(repo, ledger, c.id).project == "lager"
    with repo.write("bezahlt"):   # the payment has no effect on the result: no project
        (pay_id,) = E.pay(ledger, [E.get(repo, ledger, c.id)], date=TODAY, money_account=ledger.by_number("1020"),
                          user="beat", meta={"bank_ref": "X1"})
    t = Ledger(repo).txn(pay_id)
    assert t.project is None and t.meta["bank_ref"] == "X1" and t.kind == "claim-payment"
    r = {x["key"]: x["expenses"] for x in P.results(ledger, repo.settings, dt.date(TODAY.year - 1, 1, 1),
                                                     dt.date(TODAY.year, 12, 31))["projects"]}
    assert r["lager"] == Decimal("48.00")


def test_reject_needs_a_reason_and_books_nothing(repo, ledger, member):
    c = E.get(repo, ledger, submit(repo, member)["id"])
    with pytest.raises(ValueError, match="Grund"):
        with repo.write("x"):
            E.reject(repo, c, reason="  ", user="beat")
    with repo.write("nein"):
        E.reject(repo, c, reason="Kein Vereinsanlass", user="beat")
    c = E.get(repo, ledger, c.id)
    assert c.status == E.REJECTED and c.record["reason"] == "Kein Vereinsanlass" and not c.txn_id
    assert not [t for t in Ledger(repo).transactions() if t.kind.startswith("claim")]


def test_withdraw_books_nothing_and_closes_the_claim(repo, ledger, member):
    c = E.get(repo, ledger, submit(repo, member)["id"])
    with repo.write("zurück"):
        E.withdraw(repo, c, user="dario")
    c = E.get(repo, ledger, c.id)
    assert c.status == E.WITHDRAWN and c.record["withdrawn_by"] == "dario" and not c.payable
    assert (repo.path / c.receipt).exists()                   # the file and the receipt stay
    assert E.open_claims(repo, ledger) == ([], [])
    for action in (lambda: E.withdraw(repo, c, user="dario"),
                   lambda: E.approve(repo, ledger, c, member, account=ledger.by_number("4400"), user="beat"),
                   lambda: E.reject(repo, c, reason="nein", user="beat")):
        with pytest.raises(ValueError, match="schon erledigt"):
            with repo.write("x"):
                action()
    assert not [t for t in Ledger(repo).transactions() if t.kind.startswith("claim")]
    assert E.next_id(repo, int(c.id[1:5])).endswith("-0002")   # its number is not given again
    # a decided claim can't be withdrawn any more
    other = E.get(repo, ledger, submit(repo, member)["id"])
    with repo.write("ok"):
        E.approve(repo, ledger, other, member, account=ledger.by_number("4400"), user="beat")
    other = E.get(repo, ledger, other.id)
    assert E.open_claims(repo, ledger) == ([], [other])
    with pytest.raises(ValueError, match="schon erledigt"):
        with repo.write("x"):
            E.withdraw(repo, other, user="dario")


def test_pay_and_reversals_derive_the_status_from_the_ledger(repo, ledger, member):
    c = E.get(repo, ledger, submit(repo, member)["id"])
    bank = ledger.by_number("1020")
    with pytest.raises(ValueError, match="nicht zur Zahlung offen"):
        with repo.write("x"):
            E.pay(ledger, [c], date=TODAY, money_account=bank, user="beat")
    with repo.write("ok"):
        E.approve(repo, ledger, c, member, account=ledger.by_number("4400"), user="beat")
    c = E.get(repo, ledger, c.id)
    with pytest.raises(ValueError, match="Geldkonto"):
        with repo.write("x"):
            E.pay(ledger, [c], date=TODAY, money_account=ledger.by_number("4400"), user="beat")
    with repo.write("bezahlt"):
        (pay_id,) = E.pay(ledger, [c], date=TODAY, money_account=bank, user="beat")
    c = E.get(repo, ledger, c.id)
    assert c.status == E.PAID and c.payment_id == pay_id
    assert ledger.account_balance(ledger.payable_account(member["id"], create=False)) == 0
    with repo.write("Storno Zahlung"):
        ledger.reverse(pay_id, user="beat")
    assert E.get(repo, ledger, c.id).status == E.APPROVED      # unpaid again
    with repo.write("Storno Genehmigung"):
        ledger.reverse(c.txn_id, user="beat")
    assert E.get(repo, ledger, c.id).status == E.CANCELLED


def test_older_charts_without_role_use_account_2000(repo, ledger, member):
    path = repo.path / "ledger" / "accounts.beancount"
    text = path.read_text(encoding="utf-8")
    assert 'role: "payable"' in text
    path.write_text(text.replace('  role: "payable"\n', ""), encoding="utf-8")
    fresh = Ledger(repo)
    assert fresh.payable_account("M0001", create=False) == f"{fresh.by_number('2000')}:M0001"


def test_member_iban_is_validated_and_stored_compact(repo, member):
    assert member["iban"] == "CH9300762011623852957"
    with pytest.raises(ValueError, match="Ungültige IBAN"):
        with repo.write("x"):
            Members(repo).update(member["id"], {"iban": "CH93 0076 2011 6238 5295 8"})
    with repo.write("leer"):
        m, changed = Members(repo).update(member["id"], {"iban": ""})
    assert m["iban"] == "" and changed == ["iban"]


def test_off_for_new_associations(tmp_path):
    repo, *__ = create_association(tmp_path / "v", name="Jassclub", first_name="A", last_name="B")
    assert "expenses" not in M.enabled(repo.settings)
    assert M.MODULES["expenses"].default_new is False


# ---------------------------------------------------------------- pain.001

def payment_file(**kw):
    debtor = pain001.Party("Musikverein Zäme", "CH5209000000250012345", "Dorfstrasse", "1", "3000", "Bern")
    transfers = [
        pain001.Transfer("S2026-0001", Decimal("32.40"), pain001.Party("Erika Jung", "CH5604835012345678009",
                         "Bahnhofstrasse", "14", "3000", "Bern"), "Spesen S2026-0001: Zugbillett"),
        pain001.Transfer("S2026-0002", Decimal("48.00"), pain001.Party("Dario Beispiel", "CH9300762011623852957"),
                         "Spesen S2026-0002: Notenständer\x07 " + "x" * 200),
    ]
    return pain001.build(pain001.PaymentFile(debtor, dt.date(2026, 11, 30), "CHF", transfers,
                                             msg_id="MSG-1", created=dt.datetime(2026, 11, 24, 10, 0), **kw))


def test_pain001_follows_the_swiss_payment_standards():
    xml = payment_file()
    assert xml.startswith(b"<?xml version='1.0' encoding='UTF-8'?>")
    root = ET.fromstring(xml)
    assert root.tag == f"{{{pain001.NS}}}Document"
    hdr = root.find("p:CstmrCdtTrfInitn/p:GrpHdr", NS)
    assert [e.tag.split("}")[1] for e in hdr] == ["MsgId", "CreDtTm", "NbOfTxs", "CtrlSum", "InitgPty"]
    assert hdr.findtext("p:NbOfTxs", namespaces=NS) == "2" and hdr.findtext("p:CtrlSum", namespaces=NS) == "80.40"
    assert hdr.findtext("p:CreDtTm", namespaces=NS) == "2026-11-24T10:00:00"
    inf = root.find("p:CstmrCdtTrfInitn/p:PmtInf", NS)
    assert [e.tag.split("}")[1] for e in inf][:10] == ["PmtInfId", "PmtMtd", "BtchBookg", "NbOfTxs", "CtrlSum",
                                                       "ReqdExctnDt", "Dbtr", "DbtrAcct", "DbtrAgt", "CdtTrfTxInf"]
    assert inf.findtext("p:BtchBookg", namespaces=NS) == "false"   # one statement line per claim
    assert inf.findtext("p:ReqdExctnDt/p:Dt", namespaces=NS) == "2026-11-30"
    assert inf.findtext("p:DbtrAcct/p:Id/p:IBAN", namespaces=NS) == "CH5209000000250012345"
    assert inf.findtext("p:DbtrAgt/p:FinInstnId/p:ClrSysMmbId/p:MmbId", namespaces=NS) == "09000"
    assert inf.findtext("p:Dbtr/p:PstlAdr/p:TwnNm", namespaces=NS) == "Bern"
    first, second = inf.findall("p:CdtTrfTxInf", NS)
    assert first.findtext("p:PmtId/p:EndToEndId", namespaces=NS) == "S2026-0001"
    amt = first.find("p:Amt/p:InstdAmt", NS)
    assert amt.text == "32.40" and amt.get("Ccy") == "CHF"
    adr = first.find("p:Cdtr/p:PstlAdr", NS)
    assert [e.tag.split("}")[1] for e in adr] == ["StrtNm", "BldgNb", "PstCd", "TwnNm", "Ctry"]
    assert first.findtext("p:CdtrAcct/p:Id/p:IBAN", namespaces=NS) == "CH5604835012345678009"
    assert second.find("p:Cdtr/p:PstlAdr", NS) is None          # no town: no address at all
    text = second.findtext("p:RmtInf/p:Ustrd", namespaces=NS)
    assert len(text) == 140 and "\x07" not in text and "Notenständer" in text


def test_pain001_text_cleaning():
    assert pain001.clean("Zoë & Søren\n\tFoo", 70) == "Zoë & S.ren Foo"
    assert pain001.clean("x" * 80, 70) == "x" * 70


# ---------------------------------------------------------------- API

def upload(client, amount="25.00", text="Kopien", name="beleg.pdf", data=PDF, **extra):
    return client.post("/api/expenses", data={"date": YESTERDAY, "amount": amount, "text": text, **extra},
                       files={"receipt": (name, data, "application/pdf")})


def test_demo_has_claims(client_for):
    beat = client_for("beat")
    data = beat.get("/api/expenses").json()
    by_status = {c["status"]: c for c in data["claims"]}
    assert set(by_status) == {"eingereicht", "genehmigt"}
    assert data["payable_count"] == 1 and data["payable_sum"] == "32.40" and data["payable_without_iban"] == []
    assert data["debtor_accounts"] == [{"iban": "CH52 0900 0000 2500 1234 5", "account": "Assets:1020-Bank"}]
    assert by_status["genehmigt"]["account_label"].startswith("4000") and by_status["genehmigt"]["has_iban"]
    assert by_status["eingereicht"]["receipt_image"]           # the demo receipts are pictures


def test_demo_in_french_maps_its_own_bank_account(tmp_path):
    from zaeme.cli import main
    from zaeme.core.repo import DataRepo

    assert main(["demo", "--lang", "fr", str(tmp_path / "fr")]) == 0
    repo = DataRepo(tmp_path / "fr")
    assert repo.settings["bank_accounts"] == {"CH5209000000250012345": Ledger(repo).by_number("1020")}
    assert Ledger(repo).by_number("1020") != "Assets:1020-Bank"


def test_member_submits_and_sees_only_their_own(client_for):
    dario, erika = client_for("dario"), client_for("erika")
    r = upload(dario)
    assert r.status_code == 201, r.text
    claim_id = r.json()["id"]
    mine = dario.get("/api/expenses/mine").json()
    assert mine["member"] and mine["iban"] == "CH93 0076 2011 6238 5295 7"
    assert {c["id"] for c in mine["claims"]} >= {claim_id} and all(c["member_id"] == "M0004" for c in mine["claims"])
    assert all(c["member_id"] == "M0005" for c in erika.get("/api/expenses/mine").json()["claims"])
    assert dario.get(f"/api/expenses/{claim_id}").json()["claim"]["status_label"] == "eingereicht"
    assert dario.get(f"/api/expenses/{claim_id}").json()["expense_accounts"] == []
    assert dario.get(f"/api/expenses/{claim_id}/receipt").content == PDF
    assert not dario.get(f"/api/expenses/{claim_id}").json()["claim"]["receipt_image"]   # a PDF is a link
    # someone else's claim does not exist for a plain member
    assert erika.get(f"/api/expenses/{claim_id}").status_code == 404
    assert erika.get(f"/api/expenses/{claim_id}/receipt").status_code == 404
    assert client_for("carla").get(f"/api/expenses/{claim_id}/receipt").status_code == 200   # auditor reads
    assert erika.get("/api/expenses/S2026-9999").status_code == 404
    assert erika.get("/api/expenses/..%2Fsettings").status_code == 404


def test_only_the_treasurer_may_submit_for_someone_else(client_for):
    assert upload(client_for("dario"), member="M0005").status_code == 403
    r = upload(client_for("beat"), member="M0005")
    assert r.status_code == 201
    assert client_for("erika").get(f"/api/expenses/{r.json()['id']}").status_code == 200
    assert upload(client_for("beat"), member="M0999").status_code == 404


def test_submit_errors_are_user_errors(client_for):
    dario = client_for("dario")
    assert upload(dario, amount="0").status_code == 422
    assert upload(dario, name="x.exe").status_code == 422
    r = dario.post("/api/expenses", data={"date": YESTERDAY, "amount": "5", "text": "ohne"})
    assert r.status_code == 422 and "Quittung" in r.json()["message"]


def test_permissions_and_csrf(client_for):
    dario, carla, anna = client_for("dario"), client_for("carla"), client_for("anna")
    claim_id = upload(dario).json()["id"]
    assert dario.get("/api/expenses").status_code == 403
    assert carla.get("/api/expenses").status_code == 200          # auditors read everything
    for c in (dario, carla, client_for("erika")):
        assert c.post(f"/api/expenses/{claim_id}/approve", {"account": "Expenses:4400-Material"}).status_code == 403
        assert c.post(f"/api/expenses/{claim_id}/reject", {"reason": "nein"}).status_code == 403
        assert c.post("/api/expenses/pay", {"ids": [claim_id], "money": "Assets:1020-Bank"}).status_code == 403
        assert c.get("/api/expenses/pain001?iban=CH5209000000250012345").status_code == 403
    assert anna.get("/api/expenses").status_code == 200          # board + admin
    beat = client_for("beat")
    r = beat.post(f"/api/expenses/{claim_id}/approve", {"account": "Expenses:4400-Material"}, csrf=False)
    assert r.status_code == 403
    r = dario.post("/api/expenses", data={"date": YESTERDAY, "amount": "5", "text": "x"},
                   files={"receipt": ("q.pdf", PDF, "application/pdf")}, csrf=False)
    assert r.status_code == 403
    assert client_for().get("/api/expenses/mine").status_code == 401


def test_approve_pay_and_payment_file(client_for, demo):
    beat, dario = client_for("beat"), client_for("dario")
    claim_id = upload(dario, amount="25.00").json()["id"]
    r = beat.post(f"/api/expenses/{claim_id}/approve", {"account": "Expenses:4400-Material"})
    assert r.status_code == 201, r.text
    txn = beat.get(f"/api/finance/transactions/{r.json()['id']}").json()["txn"]
    assert txn["meta"]["claim"] == claim_id and txn["document"].startswith("documents/")
    assert beat.get(f"/api/finance/transactions/{txn['id']}/document").content == PDF
    assert beat.post(f"/api/expenses/{claim_id}/reject", {"reason": "zu spät"}).status_code == 422

    data = beat.get("/api/expenses").json()
    assert data["payable_count"] == 2 and data["payable_sum"] == "57.40"
    r = beat.get("/api/expenses/pain001?iban=CH5209000000250012345")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    assert "attachment" in r.headers["content-disposition"]
    root = ET.fromstring(r.content)
    ids = [e.text for e in root.iterfind(".//p:EndToEndId", NS)]
    assert sorted(ids) == sorted(c["id"] for c in data["claims"] if c["status"] == "genehmigt")
    assert root.findtext(".//p:GrpHdr/p:CtrlSum", namespaces=NS) == "57.40"
    assert len(demo.history(5)) and demo.history(1)[0]["subject"].startswith("Spesen")   # the download wrote nothing

    for bad, message in (("CH4431999123000889012", "QR-IBAN"), ("CH00 1234", "Ungültige IBAN")):
        r = beat.get(f"/api/expenses/pain001?iban={bad}")
        assert r.status_code == 422 and message in r.json()["message"]
    past = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    assert beat.get(f"/api/expenses/pain001?iban=CH5209000000250012345&date={past}").status_code == 422

    payable = [c["id"] for c in data["claims"] if c["status"] == "genehmigt"]
    r = beat.post("/api/expenses/pay", {"ids": payable, "money": "Assets:1020-Bank"})
    assert r.status_code == 200, r.text
    assert len(r.json()["ids"]) == 2 and "57.40" in r.json()["message"]
    data = beat.get("/api/expenses").json()
    assert data["payable_count"] == 0
    assert beat.get("/api/expenses/pain001?iban=CH5209000000250012345").status_code == 422
    assert beat.post("/api/expenses/pay", {"ids": payable, "money": "Assets:1020-Bank"}).status_code == 422
    assert beat.post("/api/expenses/pay", {"ids": ["S1999-0001"], "money": "Assets:1020-Bank"}).status_code == 404
    mine = {c["id"]: c for c in dario.get("/api/expenses/mine").json()["claims"]}
    assert mine[claim_id]["status"] == "bezahlt" and mine[claim_id]["payment_id"]


def test_approve_with_a_project(client_for, demo):
    beat, dario = client_for("beat"), client_for("dario")
    claim_id = upload(dario).json()["id"]
    assert dario.get(f"/api/expenses/{claim_id}").json()["projects"] == []
    view = beat.get(f"/api/expenses/{claim_id}").json()
    assert [p["key"] for p in view["projects"]] == ["konzert", "sommerfest"] and view["claim"]["project"] is None
    r = beat.post(f"/api/expenses/{claim_id}/approve", {"account": "Expenses:4400-Material", "project": "erfunden"})
    assert r.status_code == 422 and "Projekt" in r.json()["message"]
    r = beat.post(f"/api/expenses/{claim_id}/approve", {"account": "Expenses:4400-Material", "project": "konzert"})
    assert r.status_code == 201, r.text
    claim = beat.get(f"/api/expenses/{claim_id}").json()["claim"]
    assert claim["project"] == "konzert" and claim["project_label"] == "Jahreskonzert"
    assert beat.get(f"/api/finance/transactions/{claim['txn_id']}").json()["txn"]["project"] == "konzert"


def test_claims_without_iban_are_left_out_of_the_file(client_for, demo):
    anna, beat = client_for("anna"), client_for("beat")
    assert anna.put("/api/members/M0005", {"iban": ""}).status_code == 200
    data = beat.get("/api/expenses").json()
    erika = [c for c in data["claims"] if c["member_id"] == "M0005"]
    assert data["payable_without_iban"] == [erika[0]["id"]] and not erika[0]["has_iban"]
    r = beat.get("/api/expenses/pain001?iban=CH5209000000250012345")
    assert r.status_code == 422 and "IBAN" in r.json()["message"]


def test_reject_shows_the_reason_to_the_member(client_for):
    beat, dario = client_for("beat"), client_for("dario")
    claim_id = upload(dario).json()["id"]
    assert beat.post(f"/api/expenses/{claim_id}/reject", {"reason": ""}).status_code == 422
    r = beat.post(f"/api/expenses/{claim_id}/reject", {"reason": "Bitte Originalquittung"})
    assert r.status_code == 200
    c = dario.get(f"/api/expenses/{claim_id}").json()["claim"]
    assert c["status"] == "abgelehnt" and c["reason"] == "Bitte Originalquittung" and c["decided_by"] == "beat"


def test_member_withdraws_their_own_open_claim(client_for):
    beat, dario, erika = client_for("beat"), client_for("dario"), client_for("erika")
    claim_id = upload(dario).json()["id"]
    assert erika.post(f"/api/expenses/{claim_id}/withdraw").status_code == 404     # not theirs: doesn't exist
    assert beat.post(f"/api/expenses/{claim_id}/withdraw").status_code == 403      # the treasurer sees it, can't
    assert dario.post(f"/api/expenses/{claim_id}/withdraw", csrf=False).status_code == 403
    r = dario.post(f"/api/expenses/{claim_id}/withdraw")
    assert r.status_code == 200 and claim_id in r.json()["message"]
    c = dario.get(f"/api/expenses/{claim_id}").json()["claim"]
    assert c["status"] == "zurückgezogen" and c["withdrawn"]
    assert dario.post(f"/api/expenses/{claim_id}/withdraw").status_code == 422
    assert beat.post(f"/api/expenses/{claim_id}/approve", {"account": "Expenses:4400-Material"}).status_code == 422
    assert beat.get("/api/expenses?lang=fr").json()["statuses"]["zurückgezogen"] == "retirée"
    # an approved claim stays
    other = upload(dario).json()["id"]
    assert beat.post(f"/api/expenses/{other}/approve", {"account": "Expenses:4400-Material"}).status_code == 201
    r = dario.post(f"/api/expenses/{other}/withdraw")
    assert r.status_code == 422 and "erledigt" in r.json()["message"]
    assert dario.get(f"/api/expenses/{other}").json()["claim"]["withdrawn"] is None


def test_dashboard_shows_open_claims_to_the_treasurer(client_for):
    beat, dario = client_for("beat"), client_for("dario")
    card = beat.get("/api/dashboard").json()["expenses"]
    assert card["submitted_count"] == 1 and card["payable_count"] == 1 and card["payable_sum"] == "32.40"
    claim_id = upload(dario, amount="10.00").json()["id"]
    card = beat.get("/api/dashboard").json()["expenses"]
    assert card["submitted_count"] == 2 and card["submitted"][-1]["id"] == claim_id      # oldest first
    assert card["submitted"][-1]["member_name"] == "Dario Beispiel" and card["submitted"][-1]["amount"] == "10.00"
    for who in ("dario", "carla", "erika"):        # only those who decide: not the auditor, not members
        assert "expenses" not in client_for(who).get("/api/dashboard").json()
    assert client_for("anna").get("/api/dashboard").json()["expenses"]["submitted_count"] == 2   # admin


def test_new_claim_mails_the_treasurer(demo):
    from conftest import Client, make_app

    app = make_app(demo.path, smtp={"dry_run": True})
    beat, dario = Client(app), Client(app)
    for c, name in ((beat, "beat"), (dario, "dario")):
        assert c.login(name).status_code == 200

    def notices():
        return [j.payload for j in demo.jobs.pending() if j.kind == "mail" and j.payload["ref"].get("claim")]

    claim_id = upload(dario, amount="1234.50", text="Saalmiete").json()["id"]
    (mail,) = notices()
    assert mail["to"] == "beat@example.ch" and mail["member"] == "M0002" and mail["ref"]["claim"] == claim_id
    assert claim_id in mail["subject"] and "Dario Beispiel" in mail["subject"]
    assert "1'234.50 CHF" in mail["body"] and "Saalmiete" in mail["body"]
    assert f"/finance/expenses/{claim_id}" in mail["body"]
    upload(beat)                                  # the treasurer's own claim: nobody else to tell
    assert len(notices()) == 1
    with demo.write("ohne E-Mail"):               # no treasurer with an address: the association's
        m = demo.read_data("members/M0002.yaml")
        demo.write_data("members/M0002.yaml", dict(m, email=""))
    upload(dario)
    assert notices()[-1]["to"] == "vorstand@example.ch" and notices()[-1]["member"] == ""


def test_no_mail_without_the_mail_module(client_for, demo):
    upload(client_for("dario"))
    assert not [j for j in demo.jobs.pending() if j.kind == "mail"]


def test_member_iban_in_own_data_and_meta(client_for):
    dario = client_for("dario")
    assert "iban" in [f["key"] for f in dario.get("/api/meta").json()["self_fields"]]
    r = dario.put("/api/me", {"iban": "CH12 3456"})
    assert r.status_code == 422 and "IBAN" in r.json()["message"]
    r = dario.put("/api/me", {"iban": "ch56 0483 5012 3456 7800 9"})
    assert r.status_code == 200 and r.json()["member"]["iban"] == "CH5604835012345678009"


def test_export_contains_the_claims(client_for):
    dario = client_for("dario")
    data = dario.get("/api/me/export.json").json()
    assert [c["member"] for c in data["expense_claims"]] == ["M0004"]


def test_switching_off_hides_routes_keeps_data(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    assert anna.put("/api/admin/modules", {"modules": {"expenses": False, "invoices": True}}).status_code == 200
    for url in ("/api/expenses", "/api/expenses/mine", "/api/expenses/S2026-0001"):
        assert anna.get(url).status_code == 404
    assert upload(dario).status_code == 404
    assert dario.post("/api/expenses/S2026-0001/withdraw").status_code == 404
    assert "expenses" not in client_for("beat").get("/api/dashboard").json()
    assert "iban" not in [f["key"] for f in dario.get("/api/meta").json()["self_fields"]]
    assert dario.get("/api/me/export.json").json()["expense_claims"]          # Art. 25 DSG: still exported
    assert (demo.path / "expenses").is_dir()
    assert anna.put("/api/admin/modules", {"modules": {"expenses": True, "invoices": True}}).status_code == 200
    assert len(anna.get("/api/expenses").json()["claims"]) == 2


def test_french_labels(client_for):
    data = client_for("beat").get("/api/expenses?lang=fr").json()
    assert data["statuses"]["genehmigt"] == "approuvée" and data["statuses"]["eingereicht"] == "soumise"
    mods = {m["key"]: m for m in client_for("anna").get("/api/admin/modules?lang=fr").json()["modules"]}
    assert mods["expenses"]["label"] == "Frais"


# ---------------------------------------------------------------- work bills and external people

def work(repo, member, **kw):
    args = dict(date=YESTERDAY, amount="", text="Website gepflegt", filename="", data=b"", user="dario", kind=E.WORK)
    args.update(kw)
    with repo.write("Arbeit"):
        return E.submit(repo, member, **args)


def test_work_bill_hours_times_rate_with_a_generated_report(repo, ledger, member):
    rec = work(repo, member, hours="2,5", rate="40", self_employed=False)
    assert rec["kind"] == "work" and rec["amount"] == "100.00" and rec["hours"] == "2.5" and rec["rate"] == "40.00"
    assert rec["generated"] and rec["receipt"].endswith("_arbeit.pdf")
    assert (repo.path / rec["receipt"]).read_bytes().startswith(b"%PDF")
    c = E.get(repo, ledger, rec["id"])
    assert c.work and c.amount == Decimal("100.00") and E.wage_hint(c) and "Lohn" in E.wage_hint(c)
    with repo.write("ok"):
        txn_id = E.approve(repo, ledger, c, member, account="Expenses:6500-Verwaltungsaufwand", user="beat")
    txn = ledger.txn(txn_id)
    assert txn.narration.startswith(f"Arbeit {rec['id']}") and txn.document == rec["receipt"]
    with repo.write("pay"):
        pid = E.pay(ledger, [E.get(repo, ledger, rec["id"])], date=YESTERDAY, money_account="Assets:1020-Bank", user="beat")[0]
    assert ledger.txn(pid).narration == f"Auszahlung Arbeit {rec['id']}"


def test_work_bill_with_own_bill_and_amount(repo, ledger, member):
    rec = work(repo, member, amount="350", hours="7", filename="rechnung.pdf", data=PDF, self_employed=True)
    assert rec["amount"] == "350.00" and rec["hours"] == "7" and "rate" not in rec and not rec.get("generated")
    assert (repo.path / rec["receipt"]).read_bytes() == PDF
    assert E.wage_hint(E.get(repo, ledger, rec["id"])) is None


def test_work_bill_typed_amount_wins_and_rounding(repo, member):
    assert E.work_amount("10", "50", "400")[0] == Decimal("400.00")         # an agreed lump sum
    assert E.work_amount("0.25", "10.10", "")[0] == Decimal("2.53")         # rounded like all money
    with pytest.raises(E.ClaimError, match="Betrag oder Stunden"):
        E.work_amount("3", "", "")


def test_work_total_counts_open_and_paid_work_of_the_year(repo, ledger, member):
    work(repo, member, amount="100", hours="2")
    rec = work(repo, member, amount="50")
    with repo.write("weg"):
        E.withdraw(repo, E.get(repo, ledger, rec["id"]), user="dario")
    submit(repo, member, amount="20")                                     # expenses don't count
    year = dt.date.fromisoformat(YESTERDAY).year
    assert E.work_total(E.claims(repo, ledger), member["id"], year) == Decimal("100.00")


@pytest.mark.parametrize("kw, message", [
    ({"rate": "40"}, "Stunden"),
    ({"hours": "abc", "amount": "5"}, "Ungültige Zahl"),
    ({"hours": "-1", "amount": "5"}, "Ungültige Zahl"),
    ({"amount": "0"}, "grösser als 0"),
    ({"text": "", "amount": "5"}, "welche Arbeit"),
    ({"kind": "other", "amount": "5"}, "Unbekannte Art"),
])
def test_work_bill_checks_its_input(repo, member, kw, message):
    with pytest.raises(E.ClaimError, match=message):
        work(repo, member, **kw)


def test_external_people_are_not_members(repo):
    with repo.write("Extern"):
        m = Members(repo).create({"first_name": "Xena", "last_name": "Extern", "status": "external"})
    assert m["category"] == "" and m["id"] not in {x["id"] for x in Members(repo).current()}
    with repo.write("Ende"):
        Members(repo).update(m["id"], {"left": "2001-01-31"}, board=True)
    assert m["id"] not in {x["id"] for x in Members(repo).current(dt.date(2000, 6, 1))}
    assert Members(repo).is_purgeable(Members(repo).get(m["id"]))   # retention counts from the end


def external_login(demo):
    from zaeme.core.auth import Users
    with demo.write("Externe Person"):
        m = Members(demo).create({"first_name": "Xena", "last_name": "Extern", "status": "external",
                                  "iban": "CH93 0076 2011 6238 5295 7", "street": "Weg", "house_no": "1",
                                  "postcode": "3000", "city": "Bern"})
        Users(demo).create("xena", m["id"], password="demo-passwort-1")
    return m


def test_external_person_submits_work_and_expenses(client_for, demo):
    m = external_login(demo)
    xena, beat = client_for("xena"), client_for("beat")
    assert xena.get("/api/expenses/mine").json()["member"]
    r = xena.post("/api/expenses", data={"date": YESTERDAY, "kind": "work", "hours": "3", "rate": "50",
                                         "text": "Kasse geprüft"})
    assert r.status_code == 201, r.text
    assert "Arbeit" in r.json()["message"]
    assert upload(xena, amount="12.00").status_code == 201        # expenses as well
    c = beat.get(f"/api/expenses/{r.json()['id']}").json()["claim"]
    assert c["kind"] == "work" and c["kind_label"] == "Arbeit" and c["amount"] == "150.00" and c["rate"] == "50.00"
    assert c["external"] and c["generated"] and not c["self_employed"] and "Lohn" in c["wage_hint"]
    assert xena.get(f"/api/expenses/{c['id']}").json()["claim"]["wage_hint"] is None   # only for the board
    assert xena.get(f"/api/expenses/{c['id']}/receipt").content.startswith(b"%PDF")
    assert beat.post(f"/api/expenses/{c['id']}/approve", {"account": "Expenses:4400-Material"}).status_code == 201
    root = ET.fromstring(beat.get("/api/expenses/pain001?iban=CH5209000000250012345").content)
    texts = [e.findtext("p:RmtInf/p:Ustrd", namespaces=NS) for e in root.iterfind(".//p:CdtTrfTxInf", NS)
             if e.findtext("p:PmtId/p:EndToEndId", namespaces=NS) == c["id"]]
    assert texts and texts[0].startswith(f"Arbeit {c['id']}")
    # never counted, invoiced or invited as a member
    assert m["id"] not in {x["id"] for x in beat.get("/api/members").json()["rows"]}
    assert m["id"] in {x["id"] for x in beat.get("/api/members?status=external").json()["rows"]}


def test_work_bill_api_errors(client_for):
    dario = client_for("dario")
    r = dario.post("/api/expenses", data={"date": YESTERDAY, "kind": "work", "rate": "40", "text": "x"})
    assert r.status_code == 422 and "Stunden" in r.json()["message"]
    r = dario.post("/api/expenses", data={"date": YESTERDAY, "kind": "nope", "amount": "5", "text": "x"})
    assert r.status_code == 422


def test_external_people_see_no_assemblies_or_members_documents(client_for, demo):
    external_login(demo)
    xena, erika = client_for("xena"), client_for("erika")
    assemblies = erika.get("/api/assemblies").json()["assemblies"]
    assert assemblies and xena.get("/api/assemblies").json()["assemblies"] == []
    assert xena.get(f"/api/assemblies/{assemblies[0]['id']}").status_code == 404
    docs = erika.get("/api/documents").json()
    shown = {d["id"] for d in xena.get("/api/documents").json()["rows"]}
    assert shown <= {docs["statutes"]} and xena.get("/api/documents").json()["assembly"] == []
    hidden = [d["id"] for d in docs["rows"] if d["id"] != docs["statutes"]]
    assert hidden and xena.get(f"/api/documents/{hidden[0]}/file").status_code == 404
    assert all(d["id"] == docs["statutes"] for d in xena.get("/api/me").json()["documents"])


def test_external_people_in_groups_but_not_in_all_members(demo):
    from zaeme.core.auth import Users
    from zaeme.modules.groups import core as G
    m = external_login(demo)
    with demo.write("Vorstand"):
        Users(demo).set_roles("xena", ["member", "board"])
    gs = G.Groups(demo, Members(demo), Users(demo))
    assert m["id"] in gs.member_ids(gs.get(G.AUTO_BOARD))
    assert m["id"] not in gs.member_ids(gs.get(G.AUTO_MEMBERS))
    assert gs._check_ids([m["id"]]) == [m["id"]]          # can be put into a working group
    with demo.write("Ende"):
        Members(demo).update(m["id"], {"left": "2001-01-31"}, board=True)
    gs = G.Groups(demo, Members(demo), Users(demo))
    assert m["id"] not in gs.member_ids(gs.get(G.AUTO_BOARD))
