"""Read paths do each piece of work once per request, without a cache across requests (docs/ARCHITECTURE.md).

These tests count work (ledger file checks, ledger parses, event-log parses, member files and
listings) instead of timing it, so they are stable on any machine. The second half checks that
nothing goes stale: a request sees its own writes and the rollback of a failed one, and a ledger
change from elsewhere (another thread, a hand edit, a rollback) is seen by the next request.
"""

import datetime as dt
import os
import threading

import pytest
from beancount import loader

from zaeme.core import events, ledger as ledger_mod
from zaeme.core.errors import UserError
from zaeme.core.ledger import Ledger, Posting, Txn
from zaeme.core.members import Members
from zaeme.core.repo import DataRepo, settings_scope


@pytest.fixture
def work(monkeypatch):
    """Counters for the work done; reset with ``work.clear()``."""
    n = {}

    def wrap(owner, name, key, when=None):
        original = getattr(owner, name)

        def counting(*args, **kw):
            if when is None or when(*args, **kw):
                n[key] = n.get(key, 0) + 1
            return original(*args, **kw)
        monkeypatch.setattr(owner, name, counting)
    wrap(Ledger, "_key", "checks")
    wrap(loader, "load_file", "parses")
    wrap(events, "_parse", "events")
    wrap(Members, "all", "listings")
    wrap(DataRepo, "read_data", "member files", lambda self, *parts, **kw: parts[:1] == ("members",))
    return n


def legs(L, amount="10.00"):
    return [(L.by_number(6000), amount), (L.by_number(1020), f"-{amount}")]


# ---------------------------------------------------------------- work per request

@pytest.mark.parametrize("url", ["/api/finance/journal", "/api/finance/reports", "/api/dashboard", "/api/invoices",
                                 "/api/finance", "/api/donations"])
def test_a_request_checks_the_ledger_files_once(client_for, work, url):
    c = client_for("beat")
    assert c.get(url).status_code == 200          # warm: the first request parses
    work.clear()
    assert c.get(url).status_code == 200, url
    assert work.get("checks", 0) <= 1 and work.get("parses", 0) == 0, (url, work)


def test_the_board_dashboard_lists_the_members_once(client_for, work):
    c = client_for("anna")
    work.clear()
    assert c.get("/api/dashboard").status_code == 200
    assert work.get("listings", 0) == 1, work


@pytest.mark.parametrize("url", ["/api/members/M0004", "/api/expenses/S2026-0001", "/api/me"])
def test_a_page_about_one_member_does_not_read_all_members(client_for, work, url):
    c = client_for("anna")
    work.clear()
    r = c.get(url)
    assert r.status_code in (200, 404), url
    assert work.get("listings", 0) == 0, (url, work)


@pytest.mark.parametrize("who, url", [("erika", "/api/me"), ("beat", "/api/invoices/R2026-0001"),
                                      ("beat", "/api/reminders"), ("beat", "/api/donations")])
def test_a_request_parses_the_event_log_at_most_once(client_for, work, who, url):
    c = client_for(who)
    work.clear()
    assert c.get(url).status_code == 200, url
    assert work.get("events", 0) <= 1, (url, work)


def test_the_member_page_judges_one_member_for_deletion(demo, work):
    members = Members(demo)
    expected = {m["id"] for m in members.purgeable(dt.date(2100, 1, 1))}
    work.clear()
    one = {m["id"] for m in members.all() if members.is_purgeable(m, dt.date(2100, 1, 1))}
    assert one == expected and work["listings"] == 1
    assert not members.is_purgeable(None)


def test_members_some_reads_only_the_files_asked_for(demo, work):
    members = Members(demo)
    work.clear()
    found = members.some(["M0004", "M0002", "M0004", "M9999", "", "../x", None])
    assert list(found) == ["M0004", "M0002"] and found["M0004"]["first_name"] == "Dario"
    assert work.get("listings", 0) == 0 and work["member files"] == 3   # M9999 looked for, missing


# ---------------------------------------------------------------- the ledger state of a request

def test_one_scope_checks_the_files_once(ledger, work):
    ledger.transactions()
    work.clear()
    with settings_scope():
        for __ in range(50):
            ledger.label(ledger.by_number(1020))
            ledger.transactions()
    assert work == {"checks": 1}
    ledger.transactions(), ledger.transactions()
    assert work == {"checks": 3}                   # outside a request (CLI, tests): every time, as before


def test_a_request_that_books_then_reads_sees_its_booking(repo, ledger):
    with settings_scope():
        before = len(ledger.transactions())
        with repo.write("Buchung"):
            txn_id = ledger.book(dt.date.today(), "Miete", legs(ledger))
            assert ledger.txn(txn_id) is not None       # inside the write
        assert ledger.txn(txn_id) is not None and len(ledger.transactions()) == before + 1
        with repo.write("Viele"):
            with ledger.batch():
                ids = [ledger.book(dt.date.today(), "Miete", legs(ledger)) for __ in range(3)]
        assert all(ledger.txn(i) for i in ids)           # the end of the batch dropped the old state


def test_a_booking_through_one_ledger_object_is_seen_by_another_in_the_same_scope(repo, ledger):
    """The pass's Ledger and a second one in the same job: an append drops the state of both."""
    other = Ledger(repo)
    with settings_scope():
        with repo.write("Buchung"):
            before = len(other.transactions())     # read inside the write, before the booking
            txn_id = ledger.book(dt.date.today(), "Miete", legs(ledger))
            assert other.txn(txn_id) is not None and len(other.transactions()) == before + 1


def test_a_request_that_caught_a_failed_write_sees_the_rolled_back_files(repo, ledger):
    with settings_scope():
        before = len(ledger.transactions())
        with pytest.raises(UserError), repo.write("kaputt"):
            txn_id = ledger.book(dt.date.today(), "Miete", legs(ledger))
            assert ledger.txn(txn_id)
            raise UserError("nein")
        assert ledger.txn(txn_id) is None and len(ledger.transactions()) == before
        with pytest.raises(UserError), repo.write("kaputt im Stapel"):
            with ledger.batch():
                ledger.book(dt.date.today(), "Miete", legs(ledger))
                raise UserError("nein")
        assert len(ledger.transactions()) == before
        with repo.write("danach"):                      # a later booking gets the same voucher again
            assert ledger.book(dt.date.today(), "Miete", legs(ledger)) == txn_id


def test_a_request_keeps_its_ledger_while_another_thread_reloads_it(repo, ledger):
    """API threads share one Ledger: a reload by another request must not swap the index under a
    request that is half done; the next request sees the new booking."""
    with settings_scope():
        state = ledger.load()
        count = len(ledger.transactions())

        def other_request():
            with settings_scope(), repo.write("anderswo"):
                ledger.book(dt.date.today(), "Miete", legs(ledger))
        t = threading.Thread(target=other_request)
        t.start()
        t.join()
        assert ledger.load() is state and len(ledger.transactions()) == count
    with settings_scope():
        assert len(ledger.transactions()) == count + 1


def test_a_hand_edit_of_the_same_size_and_time_is_seen_by_the_next_request(repo, ledger):
    """Inode and ctime are in the key: a same-size edit within one timestamp tick (coarse file
    systems) is not missed."""
    with repo.write("Buchung"):
        ledger.book(dt.date.today(), "Miete", legs(ledger, "10.00"))
    path = repo.path / "ledger" / "years" / f"{dt.date.today().year}.beancount"
    with settings_scope():
        assert ledger.account_balance(ledger.by_number(6000)) == 10
    st = path.stat()
    text = path.read_text(encoding="utf-8").replace("10.00 CHF", "90.00 CHF").replace("-10.00 CHF", "-90.00 CHF")
    tmp = path.with_name("edit.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp, path)                             # same size, same mtime: only inode and ctime differ
    assert path.stat().st_size == st.st_size and path.stat().st_mtime_ns == st.st_mtime_ns
    with settings_scope():
        assert ledger.account_balance(ledger.by_number(6000)) == 90


def test_a_file_removed_while_the_key_is_taken_means_reload(ledger, monkeypatch, work):
    ledger.transactions()
    gone = ledger.dir / "years" / "1999.beancount"
    monkeypatch.setattr(Ledger, "_files", lambda self: sorted(self.dir.rglob("*.beancount")) + [gone])
    assert ledger._key() is None
    work.clear()
    ledger.transactions()
    assert work["parses"] == 1                        # never equal to a stored key


def test_the_ledger_keeps_no_beancount_entries_and_slots_its_records(ledger):
    state = ledger.load()
    assert state[0] == () and len(state) == 4
    assert hasattr(Txn, "__slots__") and hasattr(Posting, "__slots__")
    t = Txn("2026-0001", dt.date.today(), "Miete", "", [], {}, set())
    with pytest.raises(AttributeError):
        t.extra = 1                                   # no __dict__ per booking


def test_shared_ledgers_are_per_block(repo):
    assert Ledger.of(repo) is not Ledger.of(repo)
    with ledger_mod.shared():
        assert Ledger.of(repo) is Ledger.of(repo)


# ---------------------------------------------------------------- the event log of a request

def test_the_event_log_is_parsed_once_per_scope_and_dropped_by_writes(repo, work):
    with repo.write("Ereignis"):
        events.append(repo, "reminder", invoice="R1", member="M0001")
    work.clear()
    with settings_scope():
        assert len(events.query(repo, "reminder")) == 1
        assert events.query(repo, "mail") == [] and events.query(repo, member="M0001")
        assert work["events"] == 1
        with repo.write("noch eins"):
            e = events.append(repo, "reminder", invoice="R2", member="M0002")
            assert len(events.query(repo, "reminder")) == 2          # seen inside the write
        assert events.find(repo, e["id"])["invoice"] == "R2"
        with pytest.raises(UserError), repo.write("kaputt"):
            events.append(repo, "reminder", invoice="R3")
            raise UserError("nein")
        assert [x["invoice"] for x in events.query(repo, "reminder")] == ["R1", "R2"]   # rolled back
    assert events.find(repo, e["id"], "mail") is None and events.find(repo, "nope") is None


def test_events_handed_out_are_copies(repo):
    with repo.write("Ereignis"):
        events.append(repo, "reminder", invoice="R1")
    with settings_scope():
        first = events.query(repo, "reminder")[0]
        first["invoice"] = "verändert"
        assert events.query(repo, "reminder")[0]["invoice"] == "R1"
        assert events.find(repo, first["id"])["invoice"] == "R1"


def test_a_broken_or_odd_line_in_the_event_log_is_skipped(repo):
    with repo.write("Ereignis"):
        events.append(repo, "reminder", invoice="R1")
    log = next((repo.path / "log").glob("*.jsonl"))
    with log.open("a", encoding="utf-8") as fh:
        fh.write("{kaputt\n[1, 2]\n\n" + '{"kind": "reminder", "ts": 5, "invoice": "R0"}\n')
    assert [e["invoice"] for e in events.query(repo, "reminder")] == ["R1", "R0"]   # sorted as text


# ---------------------------------------------------------------- work ahead of the write lock

def test_work_ahead_is_kept_only_while_nothing_was_committed(repo):
    ahead = repo.ahead(lambda: "pdf")
    with repo.write("eigene Änderung"):
        assert ahead.result() == "pdf"
        repo.write_data("members/M0001.yaml", {"id": "M0001"})
    ahead = repo.ahead(lambda: "pdf")
    with repo.write("anderswo"):
        repo.write_data("members/M0002.yaml", {"id": "M0002"})
    with repo.write("danach"):
        assert ahead.result() is None                 # HEAD moved: do the work again under the lock
    ahead = repo.ahead(lambda: "pdf")
    (repo.path / "members" / "M0003.yaml").write_text('{"id": "M0003"}')   # a hand edit
    with repo.write("danach"):                        # committed first as "Manuelle Änderungen"
        assert ahead.result() is None
