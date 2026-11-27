import datetime as dt
import json
import re
from decimal import Decimal

import pytest

from zaeme.core.auth import AuthError, Users, has_perm
from zaeme.core.ledger import Ledger, LedgerError
from zaeme.core.repo import DataRepo
from zaeme.core.members import MemberError, Members, resignation_effective
from zaeme.core.util import fiscal_year, fmt_money, scor_reference, scor_valid, to_money
from zaeme.core import qr


def pdf_pages(data: bytes) -> int:
    import re

    return len(re.findall(rb"/Type /Page[^s]", data))


# ---------------------------------------------------------------- util
def test_money():
    assert to_money("1'234.5") == Decimal("1234.50")
    assert to_money("12,30") == Decimal("12.30")
    assert to_money(0) == Decimal("0.00")
    assert fmt_money(Decimal("1234567.5")) == "1'234'567.50"
    assert fmt_money(-12) == "-12.00"
    with pytest.raises(ValueError):
        to_money("abc")


def test_scor_reference_iso11649():
    assert scor_reference("539007547034") == "RF18539007547034"  # example from ISO 11649
    assert scor_valid(scor_reference("20260001"))
    assert not scor_valid("RF00539007547034")


def test_qr_reference_mod10():
    ref = qr.qr_reference("R2026-0001")
    assert len(ref) == 27 and ref.isdigit()


def test_fiscal_year():
    assert fiscal_year(dt.date(2026, 5, 1)) == (dt.date(2026, 1, 1), dt.date(2026, 12, 31), "2026")
    assert fiscal_year(dt.date(2026, 5, 1), 7) == (dt.date(2025, 7, 1), dt.date(2026, 6, 30), "2025/26")


# ---------------------------------------------------------------- Art. 70 ZGB
@pytest.mark.parametrize("declared,months,expected", [
    (dt.date(2026, 6, 30), 6, dt.date(2026, 12, 31)),   # just in time
    (dt.date(2026, 7, 1), 6, dt.date(2027, 12, 31)),    # too late -> next year
    (dt.date(2026, 9, 30), 3, dt.date(2026, 12, 31)),
    (dt.date(2026, 10, 1), 3, dt.date(2027, 12, 31)),
    (dt.date(2026, 3, 3), 0, dt.date(2026, 3, 3)),      # statutes: any time
])
def test_resignation_effective(declared, months, expected):
    assert resignation_effective(declared, months) == expected


def test_resignation_with_fiscal_year_ending_june():
    assert resignation_effective(dt.date(2026, 12, 31), 6, 6) == dt.date(2027, 6, 30)
    assert resignation_effective(dt.date(2027, 1, 1), 6, 6) == dt.date(2028, 6, 30)


# ---------------------------------------------------------------- repo & ledger
def test_init_creates_valid_git_repo(repo, ledger):
    assert ledger.errors() == []
    assert (repo.path / ".git").exists()
    assert not repo.is_dirty()
    assert repo.history()[0]["subject"] == "Datenverzeichnis angelegt"
    assert ".zaeme/" in (repo.path / ".gitignore").read_text()
    assert ".*.picklecache" in (repo.path / ".gitignore").read_text().splitlines()


def test_ledger_writes_no_beancount_pickle_cache(repo):
    """beancount caches a slow load as a pickle by default; with the threshold at 0 every load is
    "slow". Importing ``core/ledger.py`` switches the cache off, so nothing is written or committed and
    two bookings in a new year (a new ``years/`` include) both see the ledger as it is."""
    import subprocess
    import sys

    script = """if True:
        import sys
        from beancount import loader
        loader.PICKLE_CACHE_THRESHOLD = 0
        loader.initialize(use_cache=True)   # beancount's default on import, now for every load
        from zaeme.core.ledger import Ledger
        from zaeme.core.repo import DataRepo
        repo = DataRepo(sys.argv[1])
        ledger = Ledger(repo)
        legs = lambda: [(ledger.by_number(6000), "10"), (ledger.by_number(1020), "-10")]
        ids = []
        for n in (1, 2):
            with repo.write("Buchung"):
                ids.append(ledger.book(f"{sys.argv[2]}-01-1{n}", "Miete", legs()))
        print(" ".join(ids))
    """
    year = dt.date.today().year + 1
    out = subprocess.run([sys.executable, "-c", script, str(repo.path), str(year)],
                         check=True, capture_output=True, text=True).stdout.split()
    assert out == [f"{year}-0001", f"{year}-0002"]
    assert not list(repo.path.rglob("*.picklecache"))
    assert not repo.is_dirty() and repo.history(1)[0]["subject"] == "Buchung"


def test_write_removes_a_committed_pickle_cache(repo):
    """A data directory from before the fix: the pickle is in git and .gitignore lacks the pattern."""
    gitignore = repo.path / ".gitignore"
    gitignore.write_text(".zaeme/\n*.tmp\n__pycache__/\n")
    (repo.path / "ledger" / ".main.beancount.picklecache").write_bytes(b"\x80\x04N.")
    repo.commit("Alter Stand")
    assert repo.git("ls-files", "ledger/.main.beancount.picklecache").strip()
    before = repo.git("rev-parse", "HEAD").strip()
    assert Ledger(repo).errors() == []   # a read: beancount deletes the pickle unread, nothing is committed
    assert repo.git("rev-parse", "HEAD").strip() == before
    assert not (repo.path / "ledger" / ".main.beancount.picklecache").exists()
    with repo.write("Mitglied"):
        repo.write_data("members/M9999.yaml", {"id": "M9999"})
    subjects = [h["subject"] for h in repo.history(2)]
    assert subjects == ["Mitglied", "Zwischenspeicher von beancount aus git entfernt"]
    assert not repo.git("ls-files", "--", ":(glob)**/.*.picklecache").strip()
    assert not (repo.path / "ledger" / ".main.beancount.picklecache").exists()
    assert gitignore.read_text().splitlines()[-1] == ".*.picklecache" and not repo.is_dirty()
    with repo.write("Noch ein Mitglied"):   # once done, no further commit
        repo.write_data("members/M9998.yaml", {"id": "M9998"})
    assert [h["subject"] for h in repo.history(2)] == ["Noch ein Mitglied", "Mitglied"]


def test_booking_creates_commit_with_author(repo, ledger):
    with repo.write("Testbuchung", ("Beat Kassier", "beat@example.ch")):
        tid = ledger.book("2026-03-01", "Miete", [(ledger.by_number(6000), "100"),
                                                  (ledger.by_number(1020), "-100")])
    assert tid == "2026-0001"
    h = repo.history(1)[0]
    assert h["author"] == "Beat Kassier" and h["subject"] == "Testbuchung"
    assert ledger.balances()[ledger.by_number(1020)] == Decimal("-100.00")


def test_unbalanced_or_invalid_booking_is_rolled_back(repo, ledger):
    before = repo.git("rev-parse", "HEAD")
    with pytest.raises(LedgerError):
        with repo.write("kaputt"):
            ledger.book("2026-03-01", "x", [(ledger.by_number(6000), 100), (ledger.by_number(1020), -90)])
    with pytest.raises(LedgerError):
        with repo.write("kaputt"):
            ledger.book("2026-03-01", "x", [("Assets:Gibtsnicht", 100), (ledger.by_number(1020), -100)])
    assert repo.git("rev-parse", "HEAD") == before
    assert not repo.is_dirty()


def test_partial_write_is_rolled_back(repo, ledger):
    """A failure after a successful booking inside the same write() undoes both."""
    with pytest.raises(RuntimeError):
        with repo.write("halb"):
            ledger.book("2026-03-01", "ok", [(ledger.by_number(6000), 1), (ledger.by_number(1000), -1)])
            raise RuntimeError("boom")
    assert ledger.transactions() == []
    assert not repo.is_dirty()


def test_manual_edits_are_preserved(repo, ledger):
    (repo.path / "notes.txt").write_text("von Hand")
    with pytest.raises(LedgerError):
        with repo.write("kaputt"):
            ledger.book("2026-03-01", "", [])
    assert (repo.path / "notes.txt").read_text() == "von Hand"
    assert any("Manuelle" in h["subject"] for h in repo.history())


def test_reverse_and_no_double_reverse(repo, ledger):
    with repo.write("b"):
        tid = ledger.book("2026-03-01", "Falsch", [(ledger.by_number(6000), 50), (ledger.by_number(1000), -50)])
        rid = ledger.reverse(tid, "2026-03-02", "Tippfehler")
    assert ledger.txn(tid).reversed_by == rid
    assert ledger.balances().get(ledger.by_number(1000)) == 0
    with pytest.raises(LedgerError):
        with repo.write("b2"):
            ledger.reverse(tid)


def test_closed_period_is_locked(repo, ledger):
    cfg = repo.settings
    cfg["closed_through"] = "2025-12-31"
    with repo.write("close"):
        repo.save_settings(cfg)
    with pytest.raises(LedgerError, match="abgeschlossen"):
        with repo.write("b"):
            ledger.book("2025-12-31", "zu spät", [(ledger.by_number(6000), 1), (ledger.by_number(1000), -1)])


def test_invoice_lifecycle(repo, ledger):
    m = {"id": "M0001", "first_name": "Anna", "last_name": "Muster"}
    with repo.write("inv"):
        no = ledger.create_invoice(m, "50", "2026-02-01", "Beitrag 2026", "2026-03-31")
    inv = ledger.invoice(no)
    assert inv.status in ("offen", "überfällig") and inv.open_amount == Decimal("50.00")
    assert scor_valid(inv.reference)
    with repo.write("pay"):
        pid = ledger.record_payment(no, "2026-02-10", "20", ledger.by_number(1020))
    assert ledger.invoice(no).status == "teilbezahlt"
    with repo.write("pay2"):
        ledger.record_payment(no, "2026-02-11", None, ledger.by_number(1020))
    assert ledger.invoice(no).status == "bezahlt"
    with repo.write("storno payment"):
        ledger.reverse(pid)
    assert ledger.invoice(no).open_amount == Decimal("20.00")
    with repo.write("storno invoice"):
        ledger.reverse(ledger.invoice(no).txn_id)
    assert ledger.invoice(no).status == "storniert"


def test_charge_adds_to_invoice_and_can_be_reversed(repo, ledger):
    m = {"id": "M0001", "first_name": "Anna", "last_name": "Muster"}
    with repo.write("inv"):
        no = ledger.create_invoice(m, "50", "2026-02-01", "Beitrag 2026", "2026-03-31")
    with repo.write("fee"):
        cid = ledger.add_charge(no, "2026-04-15", "5", "Mahngebühr")
    inv = ledger.invoice(no)
    assert inv.amount == Decimal("55.00") and inv.open_amount == Decimal("55.00")
    assert [c.text for c in inv.charges] == ["Mahngebühr"]
    assert ledger.txn(cid).amount_on(ledger.by_number(3800)) == Decimal("-5.00")
    with repo.write("pay"):
        ledger.record_payment(no, "2026-04-20", None, ledger.by_number(1020))
    assert ledger.invoice(no).status == "bezahlt"
    with repo.write("storno fee"):
        ledger.reverse(cid)
    inv = ledger.invoice(no)
    assert inv.amount == Decimal("50.00") and inv.charges == [] and inv.open_amount == Decimal("-5.00")
    with pytest.raises(LedgerError):
        with repo.write("x"):
            ledger.add_charge(no, "2026-04-15", "0", "Null")


def test_pdf_letters(demo):
    from zaeme.core import pdf

    ledger = Ledger(demo)
    members = {m["id"]: m for m in Members(demo).all()}
    letters = pdf.invoice_letters(demo.settings, ledger.invoices(), members)
    assert [pdf.sort_key(lt) for lt in letters] == sorted(pdf.sort_key(lt) for lt in letters)
    data = pdf.render(demo.settings, letters, cover=True)
    assert data.startswith(b"%PDF") and pdf_pages(data) == len(letters) + 1
    assert pdf.render(demo.settings, []).startswith(b"%PDF")
    members["M0004"]["language"] = "fr"
    assert pdf.letter_language(demo.settings, members["M0004"]) == "fr"


def test_reminder_levels_fees_and_events(repo, ledger):
    from zaeme.core import events
    from zaeme.modules.reminders import core as reminders

    anna = {"id": "M0001", "first_name": "Anna", "last_name": "Muster"}
    bert = {"id": "M0002", "first_name": "Bert", "last_name": "Ruhig", "no_reminders": True}
    members = {"M0001": anna, "M0002": bert}
    with repo.write("inv"):
        no = ledger.create_invoice(anna, "50", "2026-02-01", "Beitrag 2026", "2026-03-31")
        ledger.create_invoice(bert, "50", "2026-02-01", "Beitrag 2026", "2026-03-31")
    assert reminders.due(repo, ledger, members, dt.date(2026, 4, 9)) == []          # grace period
    due = reminders.due(repo, ledger, members, dt.date(2026, 4, 10))
    assert [(c.invoice.number, c.level, c.fee) for c in due] == [(no, 0, Decimal("0.00"))]  # Bert skipped
    with repo.write("r1"):
        batch, sent = reminders.send(repo, ledger, members, [no], "beat", dt.date(2026, 4, 10))
    assert sent[0]["level"] == 1 and sent[0]["due"] == "2026-04-30" and "txn" not in sent[0]
    assert ledger.invoice(no).amount == Decimal("50.00")                            # level 1 is free
    assert reminders.due(repo, ledger, members, dt.date(2026, 5, 19)) == []
    with repo.write("r2"):
        __, sent2 = reminders.send(repo, ledger, members, [no], "beat", dt.date(2026, 5, 20))
    assert sent2[0]["level"] == 2 and ledger.invoice(no).open_amount == Decimal("55.00")
    assert [e["level"] for e in events.query(repo, "reminder", invoice=no)] == [1, 2]
    letters = reminders.letters(repo, ledger, members, sent2)
    assert letters[0].title == "1. Mahnung" and "2026" in letters[0].intro
    with repo.write("pay"):
        ledger.record_payment(no, "2026-05-25", None, ledger.by_number(1020))
    assert reminders.due(repo, ledger, members, dt.date(2027, 1, 1)) == []


def test_event_log_ignores_broken_lines(repo):
    from zaeme.core import events

    with repo.write("e"):
        events.append(repo, "test", user="anna", x=1)
    path = next((repo.path / "log").glob("*.jsonl"))
    path.write_text(path.read_text() + "not json\n")
    assert [e["x"] for e in events.query(repo, "test")] == [1]
    assert events.query(repo, "other") == []


def test_reports_balance(demo):
    ledger = Ledger(demo)
    year = dt.date.today().year
    bs = ledger.balance_sheet(dt.date(year, 12, 31))
    assert bs["balanced"]
    inc = ledger.income_statement(dt.date(year, 1, 1), dt.date(year, 12, 31))
    assert inc["result"] == bs["current_result"]
    assert ledger.errors() == []


def test_beancount_file_is_human_readable(demo):
    text = (demo.path / "ledger" / "years" / f"{dt.date.today().year}.beancount").read_text()
    assert 'kind: "invoice"' in text and "CHF" in text


# ---------------------------------------------------------------- members & auth
def test_member_self_edit_cannot_touch_board_fields(repo):
    members = Members(repo)
    with repo.write("m"):
        m = members.create({"first_name": "Dario", "last_name": "B", "category": "aktiv"})
        m2, changed = members.update(m["id"], {"city": "Thun", "category": "ehren", "status": "excluded",
                                               "notes": "hack"}, board=False)
    assert changed == ["city"]
    assert m2["category"] == "aktiv" and m2["status"] == "active" and "notes" not in m2


def test_member_validation(repo):
    members = Members(repo)
    with pytest.raises(MemberError):
        members.create({"first_name": "", "last_name": "X"})
    with pytest.raises(MemberError):
        members.create({"first_name": "A", "last_name": "X", "email": "kein-email"})


def test_purge_only_after_retention(repo):
    members = Members(repo)
    with repo.write("m"):
        old = members.create({"first_name": "Alt", "last_name": "A", "status": "resigned", "left": "2015-12-31"})
        new = members.create({"first_name": "Neu", "last_name": "N", "status": "resigned", "left": "2024-12-31"})
    ids = {m["id"] for m in members.purgeable(dt.date(2026, 11, 1))}
    assert old["id"] in ids and new["id"] not in ids


def test_users_and_invites(repo):
    users = Users(repo)
    with repo.write("u"):
        token = users.create("dario", "M0001")
    assert users.get("dario")["roles"] == ["member"]
    assert not users.verify("dario", "")
    assert users.find_invite(token) == "dario"
    with pytest.raises(AuthError):
        users.redeem_invite(token, "kurz")
    users.redeem_invite(token, "ein-gutes-passwort-9")
    assert users.verify("dario", "ein-gutes-passwort-9")
    assert users.find_invite(token) is None  # single use
    stored = repo.read_data("access/users.yaml")
    assert "ein-gutes" not in json.dumps(stored) and stored["dario"]["password_hash"].startswith("scrypt")


def test_last_admin_cannot_be_removed(repo):
    users = Users(repo)
    users.create("anna", "M0001", ["admin"], password="ein-gutes-passwort-9")
    with pytest.raises(AuthError):
        users.set_roles("anna", ["board"])


def test_permission_matrix():
    assert not has_perm(["member"], "members.read")
    assert not has_perm(["member"], "finance.read")
    assert has_perm(["member", "auditor"], "finance.read")
    assert not has_perm(["member", "auditor"], "finance.write")
    assert has_perm(["member", "treasurer"], "finance.write")
    assert not has_perm(["member", "treasurer"], "users.manage")


def test_example_data_dir_gets_its_own_repository(tmp_path):
    """examples/data_dir ships without .git; opening a copy must never commit into a surrounding repo."""
    import shutil
    import subprocess
    from pathlib import Path

    src = Path(__file__).resolve().parents[2] / "examples" / "data_dir"
    outer = tmp_path / "outer"
    outer.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=outer, check=True)
    path = outer / "verein"
    shutil.copytree(src, path)
    repo = DataRepo(path)
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=path, capture_output=True,
                         text=True, check=True).stdout.strip()
    assert Path(top) == path.resolve()
    assert repo.history()[0]["subject"] == "Datenverzeichnis übernommen"
    assert not repo.is_dirty()
    assert Ledger(repo).errors() == []
    assert Users(repo).verify("anna", "demo-passwort-1")


def test_invoices_are_cached_until_the_ledger_changes(demo):
    L = Ledger(demo)
    first = L.invoices()
    assert L.invoices()[0] is first[0] and L.invoice(first[0].number) is first[0]
    m = Members(demo).get("M0004")
    with demo.write("Rechnung"):
        number = L.create_invoice(m, 10, dt.date.today(), "Extra")
    assert L.invoice(number) is not None and len(L.invoices()) == len(first) + 1


# ---------------------------------------------------------------- archived invoice PDFs
def test_archive_keeps_the_invoice_as_issued(demo):
    from zaeme.modules.invoices import archive

    L = Ledger(demo)
    inv = next(i for i in L.invoices() if i.open_amount > 0)
    original = inv.amount
    assert archive.path(inv.number) == f"documents/{inv.number[1:5]}/invoices/{inv.number}.pdf"
    with demo.write("Gebühr und Teilzahlung"):
        L.add_charge(inv.number, dt.date.today(), "5.00", "Mahngebühr")
        L.record_payment(inv.number, dt.date.today(), "10.00", L.by_number(1020))
    inv = L.invoice(inv.number)
    assert inv.amount == original + 5 and inv.paid == 10
    issued = archive.as_issued(inv)
    assert issued.amount == original and issued.open_amount == original and not issued.charges
    assert {i.number for i in archive.missing(demo, L)} == {i.number for i in L.invoices()}
    assert archive.original(demo, inv.number) is None
    with demo.write("archiviert"):
        assert archive.archive(demo, L, [inv]) == [inv.number]
    stored = archive.original(demo, inv.number)
    data = stored.read_bytes()
    assert data.startswith(b"%PDF") and pdf_pages(data) == 1
    assert inv.number not in {i.number for i in archive.missing(demo, L)}
    assert archive.missing(demo, L, []) == [] and len(archive.missing(demo, L, [inv.number])) == 0
    with demo.write("nochmals"):
        assert archive.archive(demo, L, [inv]) == []      # a voucher is never replaced
    assert stored.read_bytes() == data
    assert archive.path(inv.number) in demo.git("ls-files", "documents")
    assert archive.later_note(demo, dt.date(2026, 5, 1)).startswith("Nachträglich archiviert am 01.05.2026")


def test_reminder_letter_as_of_its_date(demo):
    from zaeme.modules.invoices import archive
    from zaeme.modules.reminders import core as reminders

    L = Ledger(demo)
    members = {m["id"]: m for m in Members(demo).all()}
    inv = next(i for i in L.invoices() if i.open_amount > 0)
    day = dt.date.today()
    with demo.write("Gebühr"):
        L.add_charge(inv.number, day, "5.00", "Mahngebühr")
    with demo.write("spätere Gebühr und Zahlung"):
        L.add_charge(inv.number, day + dt.timedelta(days=30), "10.00", "Mahngebühr 2")
        L.record_payment(inv.number, day + dt.timedelta(days=31), "7.00", L.by_number(1020))
    then = reminders.as_of(L, L.invoice(inv.number), day)
    assert then.amount == inv.amount + 5 and then.paid == 0 and len(then.charges) == 1
    assert then.open_amount == inv.amount + 5
    later = reminders.as_of(L, L.invoice(inv.number), day + dt.timedelta(days=40))
    assert later.paid == Decimal("7.00") and later.amount == inv.amount + 15
    event = {"id": "x1", "invoice": inv.number, "member": inv.member_id, "level": 1, "date": day.isoformat(),
             "due": (day + dt.timedelta(days=20)).isoformat()}
    assert archive.reminder_path(inv.number, 1, day.isoformat()) == \
        f"documents/{day.year}/reminders/{inv.number}-1.pdf"
    with demo.write("archiviert"):
        assert archive.archive_reminders(demo, L, [event]) == [f"{inv.number}-1"]
        assert archive.archive_reminders(demo, L, [event]) == []
    data = archive.reminder_original(demo, event).read_bytes()
    assert data.startswith(b"%PDF") and pdf_pages(data) == 1
    letter = reminders.letters(demo, L, members, [event], as_sent=True)[0]
    assert letter.invoice.open_amount == inv.amount + 5          # not the later fee or payment


# ---------------------------------------------------------------- groups, meetings, iCalendar
def _groups(demo):
    from zaeme.modules.groups.core import Groups

    return Groups(demo)


def test_automatic_groups_follow_members_and_logins(demo):
    from zaeme.core import i18n

    gs = _groups(demo)
    keys = [g.key for g in gs.auto_groups()]
    assert keys[:2] == ["auto-members", "auto-board"] and "auto-cat-jugend" in keys
    assert set(gs.member_ids(gs.get("auto-board"))) == {"M0001", "M0002"}
    assert gs.member_ids(gs.get("auto-cat-jugend")) == ["M0005"]
    assert len(gs.member_ids(gs.get("auto-members"))) == len(Members(demo).current())
    with i18n.using("fr"):
        assert gs.get("auto-members").label == "Tous les membres"
    assert gs.get("auto-nope") is None and gs.leader_ids(gs.get("auto-board")) == []
    view, lead = gs.access(gs.get("auto-board"), "M0004", can_manage=False)
    assert not view and not lead
    assert gs.access(gs.get("auto-board"), "M0004", can_manage=True) == (True, True)


def test_group_create_keys_members_and_former_members(demo):
    from zaeme.modules.groups.core import GroupError

    gs = _groups(demo)
    with demo.write("Gruppe"):
        g = gs.create("Sommerfest OK", description="Planung")
        g2 = gs.create("Sommerfest OK")
        g3 = gs.create("Automaten")
    assert (g.key, g2.key, g3.key) == ("sommerfest-ok", "sommerfest-ok-2", "g-automaten")
    for bad in ("auto-x", "A", "x", "-x"):
        with pytest.raises(GroupError):
            gs.create("X", key=bad)
    with pytest.raises(GroupError):
        gs.create("X", key="sommerfest-ok")
    with pytest.raises(GroupError):
        gs.create("  ")
    with demo.write("Mitglieder"):
        g = gs.update(g, members=["M0004"], leaders=["M0002"])
    assert g.members == ["M0004", "M0002"]                      # leaders are always members
    with pytest.raises(GroupError):
        gs.update(g, members=["M0099"])
    # a former member stays in the file but is no longer shown
    m = Members(demo).get("M0004")
    m.update(status="resigned", left="2000-01-01")
    with demo.write("Austritt"):
        demo.write_data("members/M0004.yaml", m)
    gs = _groups(demo)
    g = gs.get("sommerfest-ok")
    assert "M0004" in g.members and gs.member_ids(g) == ["M0002"]
    with pytest.raises(GroupError):
        gs.update(gs.get("auto-members"), name="X")
    with demo.write("weg"):
        gs.delete(g)
    assert gs.get("sommerfest-ok") is None and not (demo.path / "groups" / "sommerfest-ok").exists()


def test_messages_and_recipients(demo):
    gs = _groups(demo)
    with demo.write("Gruppe"):
        g = gs.update(gs.create("Chor"), members=["M0004", "M0005", "M0006"], leaders=["M0002"])
        msg = gs.add_message(g, "M0002", "Beat Kassier", " Probe ", "Bitte Noten mitbringen.", 2)
    assert re.fullmatch(r"\d{8}-[0-9a-f]{6}", msg["id"]) and msg["subject"] == "Probe"
    assert gs.messages(g)[0]["id"] == msg["id"]
    # Fritz (M0006) has no address, the author gets nothing
    assert [m["id"] for m in gs.mail_recipients(g, exclude="M0002")] == ["M0004", "M0005"]
    erika = Members(demo).get("M0005")
    erika["no_group_mail"] = True
    with demo.write("Flag"):
        demo.write_data("members/M0005.yaml", erika)
    gs = _groups(demo)
    assert {m["id"] for m in gs.mail_recipients(g)} == {"M0002", "M0004", "M0005"}   # hand-made: always
    assert "M0005" not in {m["id"] for m in gs.mail_recipients(gs.get("auto-members"))}
    with demo.write("weg"):
        gs.delete_message(g, msg["id"])
    assert gs.messages(g) == []


def test_meetings_replies_polls_and_decide(demo):
    from zaeme.modules.groups.core import GroupError

    gs = _groups(demo)
    with demo.write("Gruppe"):
        g = gs.update(gs.create("Chor"), members=["M0004", "M0005"], leaders=["M0002"])
        m = gs.create_meeting(g, {"title": "Probe", "location": "Saal", "agenda": "Lieder",
                                  "start": "2030-12-03T19:30", "end": "21:30"}, "M0002")
    assert m["status"] == "planned" and m["end"] == "2030-12-03T21:30" and m["sequence"] == 0
    with pytest.raises(GroupError):
        gs.create_meeting(g, {"title": "X", "start": "2030-12-03T19:30", "end": "2030-12-03T18:00"}, "M0002")
    with pytest.raises(GroupError):
        gs.create_meeting(g, {"title": "X", "start": "3.12.2030"}, "M0002")
    with pytest.raises(GroupError):
        gs.create_meeting(g, {"title": "", "start": "2030-12-03T19:30"}, "M0002")
    with demo.write("Antwort"):
        gs.reply(g, m["id"], "M0004", "yes", "komme später")
        gs.reply(g, m["id"], "M0005", "maybe")
    with pytest.raises(GroupError):
        gs.reply(g, m["id"], "M0004", "vielleicht")
    with pytest.raises(GroupError):
        gs.reply(g, m["id"], "M0003", "yes")          # not in the group
    with pytest.raises(GroupError):
        gs.vote(g, m["id"], "M0004", ["o1"])          # not a poll
    m = gs.meeting(g, m["id"])
    assert gs.counts(g, m) == {"yes": 1, "no": 0, "maybe": 1, "open": 1}   # the leader has not answered
    with demo.write("Absage"):
        m = gs.cancel_meeting(g, m["id"])
    assert m["status"] == "cancelled" and m["sequence"] == 1
    with pytest.raises(GroupError):
        gs.reply(g, m["id"], "M0004", "no")
    with pytest.raises(GroupError):
        gs.update_meeting(g, m["id"], {"title": "Neu"})

    with demo.write("Umfrage"):
        p = gs.create_meeting(g, {"title": "GV", "options": [
            {"start": "2030-03-01T19:00", "end": None}, {"start": "2030-03-08T19:00", "end": "2030-03-08T21:00"}]},
            "M0002")
        gs.vote(g, p["id"], "M0004", ["o2", "o1", "o2"])
        gs.vote(g, p["id"], "M0005", [])
    p = gs.meeting(g, p["id"])
    assert p["status"] == "poll" and p["start"] is None and p["votes"] == {"M0004": ["o1", "o2"], "M0005": []}
    with pytest.raises(GroupError):
        gs.reply(g, p["id"], "M0004", "yes")
    with pytest.raises(GroupError):
        gs.vote(g, p["id"], "M0004", ["o9"])
    with demo.write("Umfrage ändern"):
        p = gs.update_meeting(g, p["id"], {"options": [{"id": "o2", "start": "2030-03-08T19:00"},
                                                       {"start": "2030-03-15T19:00"}]})
    assert [o["id"] for o in p["options"]] == ["o2", "o3"] and p["votes"]["M0004"] == ["o2"]
    with pytest.raises(GroupError):
        gs.decide(g, p["id"], "o1")
    with demo.write("Festlegen"):
        p = gs.decide(g, p["id"], "o3")
    assert p["status"] == "planned" and p["start"] == "2030-03-15T19:00" and "options" not in p
    assert p["sequence"] == 2
    upcoming, past = gs.split(gs.meetings(g))
    assert [x["id"] for x in upcoming] == [p["id"], m["id"]] and past == []
    assert gs.next_meeting(g)["id"] == p["id"]        # the cancelled one does not count


def test_calendar_tokens_are_hashed_and_local(demo):
    from zaeme.modules.groups import core as groups

    token = groups.create_token(demo, "M0004")
    assert groups.member_for_token(demo, token) == "M0004" and groups.has_token(demo, "M0004")
    stored = (demo.local / groups.TOKENS_FILE).read_text()
    assert token not in stored
    token2 = groups.create_token(demo, "M0004")
    assert groups.member_for_token(demo, token) is None and groups.member_for_token(demo, token2) == "M0004"
    assert groups.remove_token(demo, "M0004") and groups.member_for_token(demo, token2) is None
    assert not demo.is_dirty()                         # never committed


def test_ical_escaping_folding_and_timezone():
    from zaeme.modules.groups import ical

    assert ical.escape("a\\b;c,d\ne\r\nf") == "a\\\\b\\;c\\,d\\ne\\nf"
    long = "DESCRIPTION:" + "ä" * 80
    folded = ical.fold(long)
    assert all(len(part.encode()) <= 75 for part in folded.split("\r\n"))
    assert folded.replace("\r\n ", "") == long
    meeting = {"id": "20261124-abcdef", "title": "Probe, neu; bitte", "location": "Saal 1", "agenda": "Lieder\nNoten",
               "start": "2026-12-03T19:30", "end": None, "status": "planned", "sequence": 2}
    stamp = dt.datetime(2026, 11, 24, 18, 0, tzinfo=dt.timezone.utc)
    text = ical.calendar([ical.event(meeting, "chor", "Chor", "https://verein.example.ch",
                                     "https://verein.example.ch/groups/chor/meetings/20261124-abcdef", stamp)], "Verein")
    assert text.endswith("\r\n") and "\n" not in text.replace("\r\n", "")
    unfolded = text.replace("\r\n ", "")
    for line in ("BEGIN:VCALENDAR", "VERSION:2.0", "METHOD:PUBLISH", "BEGIN:VTIMEZONE", "TZID:Europe/Zurich",
                 "TZNAME:CEST", "TZNAME:CET", "UID:zaeme-chor-20261124-abcdef@verein.example.ch",
                 "DTSTAMP:20261124T180000Z", "DTSTART;TZID=Europe/Zurich:20261203T193000",
                 "DTEND;TZID=Europe/Zurich:20261203T203000", "SEQUENCE:2",
                 "SUMMARY:Chor: Probe\\, neu\\; bitte", "LOCATION:Saal 1",
                 "DESCRIPTION:Lieder\\nNoten\\n\\nhttps://verein.example.ch/groups/chor/meetings/20261124-abcdef",
                 "URL:https://verein.example.ch/groups/chor/meetings/20261124-abcdef", "STATUS:CONFIRMED"):
        assert line + "\r\n" in unfolded, line
    cancelled = ical.calendar([ical.event(dict(meeting, status="cancelled"), "chor", "Chor")])
    assert "STATUS:CANCELLED" in cancelled and "UID:zaeme-chor-20261124-abcdef@zaeme" in cancelled
    assert "URL:" not in cancelled


def test_swiss_local_time_without_tz_database():
    from zaeme.modules.groups import ical

    assert ical.zurich_offset(dt.datetime(2026, 1, 15, 12)) == dt.timedelta(hours=1)
    assert ical.zurich_offset(dt.datetime(2026, 7, 1, 12)) == dt.timedelta(hours=2)
    assert ical.zurich_offset(dt.datetime(2026, 3, 29, 0, 59)) == dt.timedelta(hours=1)   # switch 01:00 UTC
    assert ical.zurich_offset(dt.datetime(2026, 3, 29, 1, 0)) == dt.timedelta(hours=2)
    assert ical.zurich_offset(dt.datetime(2026, 10, 25, 1, 0)) == dt.timedelta(hours=1)
    assert ical.now_iso()[-6:] in ("+01:00", "+02:00")


def test_pdf_letters_print_every_name_and_keep_long_addresses_in_the_window(demo, tmp_path):
    import shutil
    import subprocess

    from zaeme.core import pdf

    ledger = Ledger(demo)
    inv = [i for i in ledger.invoices() if i.open_amount > 0][0]
    member = dict(Members(demo).get(inv.member_id), first_name="Łukasz Šimon", last_name="Čapek-Øvergaard Şahin",
                  street="Chemin des Très-Longues-Promenades-de-la-Haute-Vallée-de-Joux", house_no="123b")
    data = pdf.render(demo.settings, [pdf.Letter(invoice=inv, member=member)])
    fonts = {a or b for a, b in re.findall(rb"/BaseFont\s*/(?:[A-Z]{6}\+)?([A-Za-z-]+)|(x)^", data)}
    # embedded fonts for all text; ReportLab's drawing renderer also declares Helvetica, unused
    assert {b"DejaVuSans", b"DejaVuSans-Bold", b"LiberationSans", b"LiberationSans-Bold"} <= fonts
    # shortening: never wider than asked, the ellipsis shows something was cut
    pdf._fonts()
    long = pdf._fit(member["street"], 40 * pdf.mm)
    assert long.endswith("…") and pdf._width(long, pdf.FONT, 10) <= 40 * pdf.mm
    assert pdf._fit("Kurz", 40 * pdf.mm) == "Kurz"
    assert pdf._fit_size(["x" * 200], pdf.WINDOW_W, 11, 8) == 8
    if shutil.which("pdftotext"):
        (tmp_path / "l.pdf").write_bytes(data)
        text = subprocess.run(["pdftotext", str(tmp_path / "l.pdf"), "-"], capture_output=True, text=True).stdout
        assert "Łukasz Šimon Čapek-Øvergaard Şahin" in text


def test_local_lock_inside_a_write_does_not_wait_for_itself(repo):
    # e.g. deleting a member removes their calendar token (``.zaeme/``) inside the commit's write
    with repo.write("lokal und versioniert"):
        with repo.locked():
            (repo.local / "probe").write_text("x")
    assert (repo.local / "probe").exists()
