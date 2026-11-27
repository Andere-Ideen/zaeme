"""Bank statement import (camt.052/053/054): parsing, matching and the API flow."""

import datetime as dt
import hashlib
from decimal import Decimal
from pathlib import Path

import pytest

from zaeme.modules.bank import core as bank
from zaeme.core.ledger import Ledger, LedgerError
from zaeme.core.members import Members
from zaeme.core.util import qr_reference

IBAN = "CH4431999123000889012"  # the demo association's QR-IBAN
NS053 = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.04"
NS054 = "urn:iso:std:iso:20022:tech:xsd:camt.054.001.08"
TODAY = dt.date.today().isoformat()


def tx(amount, ref="", ustrd="", name="", svcr="", ind="CRDT", party="Dbtr", v08=False, e2e="NOTPROVIDED", iban=""):
    rmt = ""
    if ref:
        rmt += f"<Strd><CdtrRefInf><Tp><CdOrPrtry><Prtry>QRR</Prtry></CdOrPrtry></Tp><Ref>{ref}</Ref></CdtrRefInf></Strd>"
    if ustrd:
        rmt += f"<Ustrd>{ustrd}</Ustrd>"
    nm = f"<Pty><Nm>{name}</Nm></Pty>" if v08 else f"<Nm>{name}</Nm>"
    acct = f"<{party}Acct><Id><IBAN>{iban}</IBAN></Id></{party}Acct>" if iban else ""
    return (f"<TxDtls><Refs>{f'<AcctSvcrRef>{svcr}</AcctSvcrRef>' if svcr else ''}<EndToEndId>{e2e}</EndToEndId></Refs>"
            f"<Amt Ccy=\"CHF\">{amount}</Amt><CdtDbtInd>{ind}</CdtDbtInd>"
            f"{f'<RltdPties><{party}>{nm}</{party}>{acct}</RltdPties>' if name else ''}"
            f"{f'<RmtInf>{rmt}</RmtInf>' if rmt else ''}</TxDtls>")


def debit(amount, svcr, **kw):
    """Money paid out: an entry with one transfer to a creditor."""
    return entry(amount, tx(amount, ind="DBIT", party="Cdtr", svcr=svcr, **kw), ind="DBIT")


def entry(amount, txs="", ind="CRDT", day=TODAY, svcr="", info="", status="BOOK"):
    return (f"<Ntry><Amt Ccy=\"CHF\">{amount}</Amt><CdtDbtInd>{ind}</CdtDbtInd><Sts>{status}</Sts>"
            f"<BookgDt><Dt>{day}</Dt></BookgDt><ValDt><Dt>{day}</Dt></ValDt>"
            f"{f'<AcctSvcrRef>{svcr}</AcctSvcrRef>' if svcr else ''}"
            f"{f'<NtryDtls>{txs}</NtryDtls>' if txs else ''}"
            f"{f'<AddtlNtryInf>{info}</AddtlNtryInf>' if info else ''}</Ntry>")


def camt053(*entries, iban=IBAN):
    return (f'<?xml version="1.0" encoding="UTF-8"?><Document xmlns="{NS053}"><BkToCstmrStmt>'
            f"<GrpHdr><MsgId>M1</MsgId><CreDtTm>{TODAY}T08:00:00</CreDtTm></GrpHdr>"
            f"<Stmt><Id>S1</Id><FrToDt><FrDtTm>{TODAY}T00:00:00</FrDtTm><ToDtTm>{TODAY}T23:59:59</ToDtTm></FrToDt>"
            f"<Acct><Id><IBAN>{iban}</IBAN></Id><Ccy>CHF</Ccy></Acct>{''.join(entries)}</Stmt>"
            f"</BkToCstmrStmt></Document>").encode()


def camt054(*entries, iban=IBAN):
    return (f'<?xml version="1.0" encoding="UTF-8"?><Document xmlns="{NS054}"><BkToCstmrDbtCdtNtfctn>'
            f"<GrpHdr><MsgId>N1</MsgId><CreDtTm>{TODAY}T08:00:00</CreDtTm></GrpHdr>"
            f"<Ntfctn><Id>N1</Id><Acct><Id><IBAN>{iban}</IBAN></Id></Acct>{''.join(entries)}</Ntfctn>"
            f"</BkToCstmrDbtCdtNtfctn></Document>").encode()


# ---------------------------------------------------------------- parsing

def test_parse_batch_credit_into_one_line_per_payment():
    xml = camt053(entry("70.00", tx("50.00", ref=qr_reference("R2026-0001"), name="Dario Beispiel", svcr="A1")
                        + tx("20.00", ref=qr_reference("R2026-0002"), name="Erika Muster", svcr="A2"), svcr="E1"),
                  entry("12.50", ind="DBIT", svcr="E2", info="Kontoführungsgebühr"))
    st = bank.parse(xml)
    assert st.kind == "camt.053" and st.iban == IBAN and st.period[0] == dt.date.today()
    assert [(line.amount, line.uid) for line in st.lines] == [
        (Decimal("50.00"), "A1"), (Decimal("20.00"), "A2"), (Decimal("-12.50"), "E2")]
    assert st.lines[0].reference == qr_reference("R2026-0001") and st.lines[0].counterparty == "Dario Beispiel"
    assert st.lines[2].text == "Kontoführungsgebühr"


def test_parse_camt054_v08_party_names_and_pending_entries():
    xml = camt054(entry("20.00", tx("20.00", ustrd="Beitrag R2026-0002", name="Erika Muster", v08=True)),
                  entry("99.00", tx("99.00", name="Pending"), status="PDNG"))
    st = bank.parse(xml)
    assert st.kind == "camt.054" and len(st.lines) == 1
    assert st.lines[0].counterparty == "Erika Muster" and st.lines[0].text == "Beitrag R2026-0002"
    assert st.lines[0].uid.startswith("c:")  # no bank reference in the file: content hash
    assert bank.parse(xml).lines[0].uid == st.lines[0].uid  # stable across uploads


def test_fallback_id_survives_overlapping_exports():
    """Without bank references, the id comes from the content: the same payment in a weekly and in a
    monthly export (at another position) is the same line; two equal payments on one day are not."""
    erika = tx("20.00", ustrd="Beitrag", name="Erika Muster")
    weekly = bank.parse(camt054(entry("20.00", erika)))
    monthly = bank.parse(camt054(entry("5.00", tx("5.00", name="Anna")), entry("7.00", tx("7.00", name="Beat")),
                                 entry("20.00", erika), entry("20.00", erika)))
    assert monthly.lines[2].uid == weekly.lines[0].uid
    assert monthly.lines[3].uid != monthly.lines[2].uid      # a second, equal payment
    props = bank.match(monthly, [], {weekly.lines[0].uid}, {})
    assert [p.action for p in props] == [bank.BOOKING, bank.BOOKING, bank.DUPLICATE, bank.BOOKING]


def _old_id(line, index):
    """The id lines without bank reference got until November 2026: content and position in the file."""
    raw = "|".join([line.iban, line.booked.isoformat(), str(line.amount), line.reference, line.text,
                    line.counterparty, "NOTPROVIDED", str(index)])
    return "h:" + hashlib.sha256(raw.encode()).hexdigest()[:20]


def test_lines_booked_under_the_old_position_id_stay_duplicates():
    erika = tx("20.00", ustrd="Beitrag", name="Erika Muster")
    st = bank.parse(camt054(entry("5.00", tx("5.00", name="Anna")), entry("20.00", erika), entry("20.00", erika)))
    known = {_old_id(st.lines[1], 7)}        # booked once from an older, longer file (position 7)
    props = bank.match(st, [], known, {})
    assert [p.action for p in props] == [bank.BOOKING, bank.DUPLICATE, bank.BOOKING]
    known.add(_old_id(st.lines[1], 0))       # and the second one from another file
    assert [p.action for p in bank.match(st, [], known, {})] == [bank.BOOKING, bank.DUPLICATE, bank.DUPLICATE]
    assert _old_id(st.lines[0], 0) not in {ln.uid for ln in st.lines}   # new ids have their own prefix


def test_parse_rejects_other_files_and_entities():
    with pytest.raises(bank.BankFileError):
        bank.parse(b"<html><body>no</body></html>")
    with pytest.raises(bank.BankFileError):
        bank.parse(b"not xml at all")
    evil = (b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
            b'<Document><BkToCstmrStmt><Stmt><Ntry>&x;</Ntry></Stmt></BkToCstmrStmt></Document>')
    with pytest.raises(bank.BankFileError):
        bank.parse(evil)


def test_parse_rejects_several_accounts():
    one = camt053(entry("1.00", svcr="X"))
    two = one.replace(b"</Stmt></BkToCstmrStmt>",
                      b"</Stmt><Stmt><Id>S2</Id><Acct><Id><IBAN>CH9300762011623852957</IBAN></Id></Acct></Stmt></BkToCstmrStmt>")
    with pytest.raises(bank.BankFileError, match="mehrere Konten"):
        bank.parse(two)


# ---------------------------------------------------------------- matching

def _match(demo, xml):
    L = Ledger(demo)
    members = {m["id"]: m for m in Members(demo).all()}
    return bank.match(bank.parse(xml), L.invoices(), L.bank_refs(), members, "CHF", L.check_open_period)


def test_match_by_reference_number_and_name(demo):
    erika = Members(demo).get("M0005")
    xml = camt053(
        entry("50.00", tx("50.00", ref=qr_reference("R2026-0001"), svcr="R1")),        # QR reference
        entry("10.00", tx("10.00", ustrd="Mitgliederbeitrag R2026-0002", svcr="R2")),   # number in text
        entry("10.00", tx("10.00", name=f"{erika['last_name']} {erika['first_name']}", svcr="R3")),  # rest, by name
        entry("15.00", tx("15.00", name="Unbekannt AG", svcr="R4")),                    # no match
    )
    p = _match(demo, xml)
    assert [x.action for x in p] == [bank.PAYMENT, bank.PAYMENT, bank.PAYMENT, bank.BOOKING]
    assert [x.invoice.number for x in p[:3]] == ["R2026-0001", "R2026-0002", "R2026-0002"]
    assert [x.how for x in p[:3]] == [bank.BY_REFERENCE, bank.BY_NUMBER, bank.BY_AMOUNT]
    assert p[0].checked and not p[0].needs_review and p[1].needs_review
    assert "Teilzahlung" in p[1].notes[0]
    assert not p[3].checked


def test_match_scor_reference_overpayment_and_paid_invoice(demo):
    L = Ledger(demo)
    paid = next(i for i in L.invoices() if i.status == "bezahlt")
    xml = camt053(entry("60.00", tx("60.00", ref="RF31 2026 0001", svcr="S1")),
                  entry("30.00", tx("30.00", ref=paid.reference, svcr="S2")))
    p = _match(demo, xml)
    assert p[0].invoice.number == "R2026-0001" and "Überzahlung" in p[0].notes[0] and p[0].checked
    assert p[1].action == bank.PAYMENT and not p[1].checked and "bereits bezahlt" in p[1].notes[0]


def test_match_duplicates_closed_period_and_currency(demo):
    cfg = demo.settings
    cfg["closed_through"] = "2020-12-31"
    with demo.write("close"):
        demo.save_settings(cfg)
    xml = camt053(entry("5.00", tx("5.00", svcr="D1")), entry("5.00", tx("5.00", svcr="D1")),
                  entry("7.00", tx("7.00", svcr="D2"), day="2020-06-30"),
                  entry("9.00", tx("9.00", svcr="D3").replace('Ccy="CHF"', 'Ccy="EUR"')))
    p = _match(demo, xml)
    assert [x.action for x in p] == [bank.BOOKING, bank.DUPLICATE, bank.BLOCKED, bank.BLOCKED]


# ---------------------------------------------------------------- ledger batch

def test_batch_books_many_entries_and_validates_once(repo, ledger):
    bank_acc, fees = ledger.by_number(1020), ledger.by_number(3000)
    with repo.write("batch"), ledger.batch():
        ids = [ledger.book("2026-03-01", f"Spende {n}", [(bank_acc, 10), (fees, -10)]) for n in range(5)]
        m = {"id": "M0042", "first_name": "Neu", "last_name": "Mitglied"}
        numbers = [ledger.create_invoice(m, 20, "2026-03-02", "Beitrag") for __ in range(2)]
    assert ids == [f"2026-{n:04d}" for n in range(1, 6)]
    assert numbers == ["R2026-0001", "R2026-0002"]
    assert ledger.errors() == [] and len(ledger.invoices()) == 2


def test_batch_rolls_back_everything_on_error(repo, ledger):
    bank_acc, fees = ledger.by_number(1020), ledger.by_number(3000)
    before = ledger.next_id(2026)
    with pytest.raises(LedgerError):
        with repo.write("batch"), ledger.batch():
            ledger.book("2026-03-01", "ok", [(bank_acc, 10), (fees, -10)])
            ledger.book("2026-03-01", "bad", [(bank_acc, 10), ("Assets:9999-Nope", -10)])
    assert ledger.next_id(2026) == before and not repo.is_dirty()


def test_parse_keeps_end_to_end_reference_and_creditor_iban():
    st = bank.parse(camt053(debit("32.40", "P1", name="Erika Jung", e2e="S2026-0001", iban="CH56 0483 5012 3456 7800 9"),
                            entry("5.00", tx("5.00", name="Anna", svcr="P2"))))
    assert st.lines[0].end_to_end == "S2026-0001" and st.lines[0].counter_iban == "CH5604835012345678009"
    assert st.lines[0].amount == Decimal("-32.40") and st.lines[0].counterparty == "Erika Jung"
    assert st.lines[1].end_to_end == "" and st.lines[1].counter_iban == ""     # NOTPROVIDED


CLAIMS = [bank.DueClaim("S2026-0001", Decimal("32.40"), "CH5604835012345678009", "Erika Jung"),
          bank.DueClaim("S2026-0002", Decimal("48.00"), "CH9300762011623852957", "Dario Beispiel"),
          bank.DueClaim("S2026-0003", Decimal("48.00"), "CH9300762011623852957", "Dario Beispiel"),
          bank.DueClaim("S2026-0004", Decimal("12.00"), "CH9300762011623852957", "Dario Beispiel", paid="2026-0042")]


def test_match_payments_of_expense_claims():
    st = bank.parse(camt053(
        debit("32.40", "C1", name="Erika Jung", e2e="S2026-0001", iban="CH5604835012345678009"),   # pain.001 reference
        debit("48.00", "C2", name="D. Beispiel", iban="CH9300762011623852957"),                     # amount + IBAN
        debit("48.00", "C3", name="D. Beispiel", ustrd="Spesen S2026-0003: Noten"),                 # number in the text
        debit("12.00", "C4", name="Dario", e2e="S2026-0004"),            # paid by hand already
        debit("32.40", "C5", name="Erika", e2e="S2026-0001"),            # recognised twice
        debit("40.00", "C6", name="Dario", e2e="S2026-0003"),            # does not fit the amount
        debit("48.00", "C7", name="Dario", iban="CH9300762011623852957"),  # no third claim left
        debit("9.90", "C8", name="Lieferant", iban="CH9300762011623852957")))
    props = bank.match(st, [], set(), {}, claims=CLAIMS)
    assert [p.action for p in props] == [bank.CLAIM, bank.CLAIM, bank.CLAIM] + [bank.BOOKING] * 5
    assert [p.claim.id for p in props[:3]] == ["S2026-0001", "S2026-0002", "S2026-0003"]
    assert [p.how for p in props[:3]] == [bank.BY_CLAIM, bank.BY_IBAN, bank.BY_CLAIM]
    assert all(p.checked for p in props[:3]) and [p.needs_review for p in props[:3]] == [False, True, False]
    assert "bereits als ausbezahlt" in props[3].notes[0] and not props[3].checked
    assert "mehrmals" in props[4].notes[0]
    assert "weicht ab" in props[5].notes[0] and "48.00" in props[5].notes[0]
    assert props[6].notes == [] and props[7].notes == [] and props[7].claim is None
    # a claim named on a later line is left to it: amount + IBAN takes the next one
    st = bank.parse(camt053(debit("48.00", "D1", name="Dario", iban="CH9300762011623852957"),
                            debit("48.00", "D2", name="Dario", e2e="S2026-0002")))
    assert [(p.claim.id, p.how) for p in bank.match(st, [], set(), {}, claims=CLAIMS)] == [
        ("S2026-0003", bank.BY_IBAN), ("S2026-0002", bank.BY_CLAIM)]
    # without the module (no claims): every line paid out is an ordinary booking
    assert {p.action for p in bank.match(st, [], set(), {})} == {bank.BOOKING}


# ---------------------------------------------------------------- API flow

def _upload(c, xml, name="auszug.xml"):
    r = c.post("/api/bank/imports", files={"file": (name, xml, "application/xml")})
    assert r.status_code == 201, r.text
    return r.json()["token"]


def test_bank_import_api_flow(client_for, demo):
    c = client_for("beat")
    xml = camt053(entry("70.00", tx("50.00", ref=qr_reference("R2026-0001"), name="Dario", svcr="W1")
                        + tx("20.00", ref=qr_reference("R2026-0002"), name="Erika", svcr="W2"), svcr="E1"),
                  entry("12.50", ind="DBIT", svcr="W3", info="Kontoführungsgebühr"))
    token = _upload(c, xml)
    prev = c.get(f"/api/bank/imports/{token}").json()
    lines = prev["lines"]
    assert [ln["invoice"]["number"] for ln in lines[:2]] == ["R2026-0001", "R2026-0002"]
    assert lines[0]["checked"] and lines[0]["by_reference"] and lines[2]["action"] == "booking"
    assert lines[2]["text"] == "Kontoführungsgebühr" and lines[2]["amount"] == "-12.50"
    assert prev["iban"] == IBAN and prev["counts"]["payment"] == 2

    L = Ledger(demo)
    expense = L.by_number(6900)
    r = c.post(f"/api/bank/imports/{token}", {"money": L.by_number(1020), "remember": True, "lines": [
        {"index": 0, "take": True}, {"index": 1, "take": True},
        {"index": 2, "take": True, "account": expense, "text": "Bankspesen"}]})
    assert r.status_code == 200, r.text
    assert r.json()["booked"] == 3 and r.json()["payments"] == 2

    L = Ledger(demo)
    assert L.invoice("R2026-0001").status == "bezahlt" and L.invoice("R2026-0002").status == "bezahlt"
    assert {"W1", "W2", "W3"} <= L.bank_refs() and L.errors() == []
    fee = next(t for t in L.transactions() if t.meta.get("bank_ref") == "W3")
    assert fee.narration == "Bankspesen" and fee.amount_on(L.by_number(1020)) == Decimal("-12.50")
    assert (demo.path / fee.document).exists() and fee.document.startswith("documents/")
    assert demo.settings["bank_accounts"][IBAN] == L.by_number(1020)
    assert "bankimport auszug.xml (3 buchungen)" in demo.history(1)[0]["subject"].lower()
    assert not list((demo.local / "imports").iterdir())  # temporary upload removed
    assert c.get(f"/api/bank/imports/{token}").status_code == 404

    # the same file again: everything is recognised as already imported
    again = c.get(f"/api/bank/imports/{_upload(c, xml)}").json()
    assert [ln["action"] for ln in again["lines"]] == ["duplicate"] * 3 and again["remembered"]


def test_bank_import_requires_counter_account_and_treasurer(client_for, demo):
    xml = camt053(entry("15.00", tx("15.00", name="Unbekannt", svcr="Z1")))
    assert client_for("carla").post("/api/bank/imports", files={"file": ("a.xml", xml, "text/xml")}).status_code == 403
    c = client_for("beat")
    token = _upload(c, xml)
    r = c.post(f"/api/bank/imports/{token}", {"money": Ledger(demo).by_number(1020), "lines": [{"index": 0, "take": True}]})
    assert r.status_code == 422 and "Gegenkonto" in r.json()["message"]
    assert Ledger(demo).bank_refs() == set() and not demo.is_dirty()
    assert c.delete(f"/api/bank/imports/{token}").status_code == 200
    assert c.get(f"/api/bank/imports/{token}").status_code == 404


def test_bank_import_rejects_bad_files_and_tokens(client_for):
    c = client_for("beat")
    r = c.post("/api/bank/imports", files={"file": ("x.xml", b"<a/>", "text/xml")})
    assert r.status_code == 422 and "camt" in r.json()["message"]
    r = c.post("/api/bank/imports", files={"file": ("x.pdf", b"%PDF", "application/pdf")})
    assert r.status_code == 422
    assert c.get("/api/bank/imports/..%2F..%2Fsecret_key").status_code == 404
    assert c.get("/api/bank/imports/" + "a" * 32).status_code == 404


def _approved_claim(demo):
    from zaeme.modules.expenses import core as E

    (claim,) = [c for c in E.claims(demo, Ledger(demo)) if c.status == E.APPROVED]   # the demo: Erika's 32.40
    return claim


def test_bank_import_books_the_payment_of_an_expense_claim(client_for, demo):
    from zaeme.modules.expenses import core as E

    claim = _approved_claim(demo)
    c = client_for("beat")
    xml = camt053(debit(f"{claim.amount:.2f}", "K1", name="Erika Jung", e2e=claim.id, iban="CH5604835012345678009",
                        ustrd=f"Spesen {claim.id}: Zugbillett"),
                  debit("12.00", "K2", name="Druckerei"))
    token = _upload(c, xml)
    prev = c.get(f"/api/bank/imports/{token}").json()
    first = prev["lines"][0]
    assert first["action"] == "claim" and first["checked"] and not first["needs_review"]
    assert first["claim"] == {"id": claim.id, "member_name": "Erika Jung", "amount": f"{claim.amount:.2f}",
                              "module": "expenses"}
    assert prev["lines"][1]["action"] == "booking" and prev["lines"][1]["claim"] is None
    assert prev["counts"]["claim"] == 1

    L = Ledger(demo)
    bank_account = L.by_number(1020)
    r = c.post(f"/api/bank/imports/{token}", {"money": bank_account, "lines": [{"index": 0, "take": True}]})
    assert r.status_code == 200, r.text
    assert r.json()["claims"] == 1 and r.json()["payments"] == 0 and "Spesenauszahlungen" in r.json()["message"]
    paid = E.get(demo, Ledger(demo), claim.id)
    assert paid.status == E.PAID
    t = Ledger(demo).txn(paid.payment_id)
    assert t.kind == "claim-payment" and t.meta["bank_ref"] == "K1" and t.document.startswith("documents/")
    assert t.date == dt.date.today() and t.amount_on(bank_account) == -claim.amount
    assert Ledger(demo).account_balance(Ledger(demo).payable_account(claim.member_id, create=False)) == 0
    assert Ledger(demo).errors() == []

    # the same file again: the line is a duplicate; another statement with it says it is paid already
    again = c.get(f"/api/bank/imports/{_upload(c, xml)}").json()
    assert again["lines"][0]["action"] == "duplicate"
    other = c.get(f"/api/bank/imports/{_upload(c, camt053(debit('32.40', 'K9', name='Erika', e2e=claim.id)))}").json()
    assert other["lines"][0]["action"] == "booking" and "bereits als ausbezahlt" in other["lines"][0]["notes"][0]
    fr = c.get(f"/api/bank/imports/{_upload(c, xml.replace(b'K1', b'K7'))}?lang=fr").json()["lines"][0]
    assert "déjà comptabilisé" in fr["notes"][0]


def test_bank_import_matches_claims_only_while_expenses_is_on(client_for, demo):
    claim = _approved_claim(demo)
    anna, beat = client_for("anna"), client_for("beat")
    assert anna.put("/api/admin/modules", {"modules": {"expenses": False}}).status_code == 200
    xml = camt053(debit(f"{claim.amount:.2f}", "K1", name="Erika Jung", e2e=claim.id))
    assert beat.get(f"/api/bank/imports/{_upload(beat, xml)}").json()["lines"][0]["action"] == "booking"
    assert anna.put("/api/admin/modules", {"modules": {"expenses": True}}).status_code == 200
    assert beat.get(f"/api/bank/imports/{_upload(beat, xml)}").json()["lines"][0]["action"] == "claim"


def test_bank_import_puts_other_bookings_on_a_project(client_for, demo):
    c = client_for("beat")
    token = _upload(c, camt053(debit("80.00", "J1", name="Musikhaus", ustrd="Noten Konzert"),
                               debit("12.00", "J2", name="Bank")))
    prev = c.get(f"/api/bank/imports/{token}").json()
    assert [p["key"] for p in prev["projects"]] == ["konzert", "sommerfest"]
    L = Ledger(demo)
    lines = [{"index": 0, "take": True, "account": L.by_number(4400), "project": "konzert"},
             {"index": 1, "take": True, "account": L.by_number(6900)}]
    r = c.post(f"/api/bank/imports/{token}", {"money": L.by_number(1020), "lines": [
        {**lines[0], "project": "erfunden"}, lines[1]]})
    assert r.status_code == 422 and "Projekt" in r.json()["message"]
    assert not {"J1", "J2"} & Ledger(demo).bank_refs() and not demo.is_dirty()
    assert c.post(f"/api/bank/imports/{token}", {"money": L.by_number(1020), "lines": lines}, csrf=False).status_code == 403
    assert client_for("carla").post(f"/api/bank/imports/{token}", {"money": L.by_number(1020), "lines": lines}).status_code == 403
    r = c.post(f"/api/bank/imports/{token}", {"money": L.by_number(1020), "lines": lines})
    assert r.status_code == 200, r.text
    by_ref = {t.meta.get("bank_ref"): t for t in Ledger(demo).transactions()}
    assert by_ref["J1"].project == "konzert" and by_ref["J2"].project is None
