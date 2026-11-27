"""Regression tests: each test pins a bug that was fixed, grouped by topic."""

import contextlib
import datetime as dt
import json
import threading
import time
from decimal import Decimal

import pytest

from zaeme.core import chart, qr
from zaeme.modules.bank import core as bank
from zaeme.core.auth import RateLimiter, Users
from zaeme.core.ledger import Ledger, LedgerError
from zaeme.core.members import MemberError, Members
from zaeme.core.util import csv_cell, parse_date, qr_reference, scor_valid, to_money

from conftest import Client, make_app, run_reset_jobs
from test_api import _apply, _chor, _open_applications
from test_bank import _upload, camt053, entry, tx

YEAR = dt.date.today().year


# ---------------------------------------------------------------- privacy of member records

def test_member_does_not_get_the_boards_notes(client_for, demo):
    with demo.write("Notiz"):
        Members(demo).update("M0004", {"notes": "zahlt immer zu spät"}, board=True)
    dario = client_for("dario")
    for data in (dario.get("/api/me").json()["member"], dario.get("/api/dashboard").json()["me"]):
        assert "notes" not in data and data["id"] == "M0004"
    assert "notes" in client_for("anna").get("/api/members/M0004").json()["member"]
    # the formal right of access (Art. 25 DSG) still contains everything
    assert json.loads(dario.get("/api/me/export.json").content)["member"]["notes"] == "zahlt immer zu spät"


def test_auditor_sees_only_the_invoice_address(client_for, demo):
    number = next(i for i in Ledger(demo).invoices() if i.member_id != "M0003").number
    carla = client_for("carla")                        # auditor: finance.read, no members.read
    member = carla.get(f"/api/invoices/{number}").json()["member"]
    assert member["name"] and member["city"]
    assert not {"email", "phone", "birthdate", "notes"} & set(member)
    assert "email" in client_for("beat").get(f"/api/invoices/{number}").json()["member"]


# ---------------------------------------------------------------- ledger validation and readers

def test_validation_still_fails_when_a_reader_reloaded_in_between(repo, ledger):
    with pytest.raises(LedgerError), repo.write("kaputt"):
        ledger._append(ledger.dir / "years" / f"{YEAR}.beancount",
                       f"{YEAR}-01-05 * \"x\"\n  Assets:Nirgends  1.00 CHF\n  Assets:Auch-nicht  -1.00 CHF\n")
        Ledger.load(ledger)          # another request thread reloads the cache with the broken file
        ledger._validate()
    assert Ledger(repo).errors() == []


# ---------------------------------------------------------------- preconditions under the write lock

def test_concurrent_confirmations_book_a_bank_file_once(client_for, demo, app):
    c1, c2 = client_for("beat"), client_for("beat")
    xml = camt053(entry("12.50", ind="DBIT", svcr="RACE1", info="Kontoführungsgebühr"))
    token = _upload(c1, xml)
    L = Ledger(demo)
    body = {"money": L.by_number(1020), "lines": [{"index": 0, "take": True, "account": L.by_number(6900)}]}
    results = []
    with demo.locked():                 # both requests are in flight before either may write
        threads = [threading.Thread(target=lambda c=c: results.append(c.post(f"/api/bank/imports/{token}", body)))
                   for c in (c1, c2)]
        for t in threads:
            t.start()
        time.sleep(1.5)
    for t in threads:
        t.join(30)
    # the second one books nothing: 404 if the upload is already gone, else 422 (all lines duplicates)
    codes = sorted(r.status_code for r in results)
    assert codes[0] == 200 and codes[1] in (404, 422), [r.text for r in results]
    assert sum(1 for t in Ledger(demo).transactions() if t.meta.get("bank_ref") == "RACE1") == 1


def test_year_close_tags_the_closing_commit(client_for, demo):
    ledger = Ledger(demo)
    with demo.write("Buchung Vorjahr"):
        ledger.book(f"{YEAR - 1}-12-01", "Altes Jahr", [(ledger.by_number(1000), 10), (ledger.by_number(3800), -10)])
    assert client_for("beat").post("/api/finance/close", {"confirm": str(YEAR - 1)}).status_code == 200
    tagged = demo.git("rev-list", "-n1", f"abschluss-{YEAR - 1}").strip()
    assert tagged == demo.git("rev-parse", "HEAD").strip()
    assert demo.history(1)[0]["subject"] == f"Geschäftsjahr {YEAR - 1} abgeschlossen [beat]"


def test_remote_with_credentials_is_refused(client_for, demo):
    r = client_for("anna").put("/api/admin/data/remote", {"remote": "https://bob:geheim@git.example.ch/v.git"})
    assert r.status_code == 422 and not demo.settings.get("git_remote")


# ---------------------------------------------------------------- reminder fees on the invoice page

def test_invoice_base_amount_without_reminder_fees(client_for, demo):
    L = Ledger(demo)
    inv = next(i for i in L.invoices() if i.open_amount > 0)
    with demo.write("Mahngebühr"):
        L.add_charge(inv.number, dt.date.today(), "5.00", "Mahngebühr")
    data = client_for("beat").get(f"/api/invoices/{inv.number}").json()["invoice"]
    assert Decimal(data["amount"]) == inv.amount + 5
    assert Decimal(data["base_amount"]) == inv.amount


# ---------------------------------------------------------------- duplicate e-mail on acceptance

def test_applicant_sorting_first_cannot_take_an_existing_address(client_for, demo, monkeypatch):
    from zaeme.modules.applications import api as apply

    monkeypatch.setattr(apply, "MIN_SECONDS", 0)
    _open_applications(demo)
    last = max(Members(demo).all(), key=lambda m: m["last_name"].lower())   # sorts after the applicant
    anon = client_for()
    token = anon.get("/api/apply").json()["token"]
    assert _apply(anon, token, last_name="Aaberg", email=last["email"]).status_code == 201
    applicant = next(m for m in Members(demo).all() if m["last_name"] == "Aaberg")
    r = client_for("beat").post(f"/api/members/{applicant['id']}/application/accept", {"invoice": False})
    assert r.status_code == 422 and last["id"] in r.json()["message"]
    assert Members(demo).get(applicant["id"])["status"] == "applicant"


def test_application_email_is_checked_like_member_email(client_for, demo, monkeypatch):
    from zaeme.modules.applications import api as apply

    monkeypatch.setattr(apply, "MIN_SECONDS", 0)
    _open_applications(demo)
    anon = client_for()
    token = anon.get("/api/apply").json()["token"]
    for bad in ("nina @example.ch", "nina@localhost", "a@b.ch\r\nBcc: x@y.ch"):
        assert _apply(anon, token, email=bad).status_code == 422
    assert _apply(anon, token).status_code == 201     # mistakes did not use up the hourly limit


# ---------------------------------------------------------------- rate limiter

def test_rate_limiter_is_bounded():
    lim = RateLimiter(limit=2, window=60, max_keys=50)
    for i in range(500):
        lim.fail(f"user{i}")
    assert len(lim.failures) <= 50
    lim.fail("x"), lim.fail("x")
    assert lim.blocked("x") and not lim.blocked("never-seen") and "never-seen" not in lim.failures


# ---------------------------------------------------------------- beancount injection, settings

def test_account_label_cannot_inject_directives(client_for, demo):
    c = client_for("beat")
    r = c.post("/api/finance/accounts", {"root": "Expenses", "number": "6990",
                                         "label": 'Spesen"\n2000-01-01 open Assets:9999-Hack CHF\\'})
    assert r.status_code == 201, r.text
    L = Ledger(demo)
    names = {a.name for a in L.accounts(include_children=True)}
    assert L.errors() == [] and "Assets:9999-Hack" not in names and not any(a.root == "Assets" and a.number == "9999" for a in L.accounts())
    assert chart.open_directive("Assets:1", "a\nb").count("\n") == 2


def test_settings_validate_currency_urls_and_category_keys(repo):
    for bad in ({"currency": "CHF\n1"}, {"privacy_url": "javascript:alert(1)"},
                {"categories": {"../x": {"label": "X"}}}):
        cfg = repo.settings
        cfg.update(bad)
        with pytest.raises(ValueError), repo.write("x"):
            repo.save_settings(cfg)


# ---------------------------------------------------------------- accounting edge cases

def test_input_edge_cases_are_user_errors():
    for bad in ("NaN", "Infinity", "-inf", "1e999999"):
        with pytest.raises(ValueError):
            to_money(bad)
    assert scor_valid("RF12-34") is False
    assert parse_date(dt.datetime(2026, 3, 1, 12, 0)) == dt.date(2026, 3, 1)


def test_cancelling_an_invoice_cancels_its_reminder_fees(demo):
    L = Ledger(demo)
    inv = next(i for i in L.invoices() if i.open_amount > 0 and not i.payments)
    acc = L.member_account(inv.member_id, create=False)
    with demo.write("Mahngebühr"):
        L.add_charge(inv.number, dt.date.today(), "5.00", "Mahngebühr")
    with demo.write("Storno"):
        L.reverse(inv.txn_id, reason="irrtümlich")
    L = Ledger(demo)
    assert L.invoice(inv.number).cancelled and L.invoice(inv.number).charges == []
    assert sum(t.amount_on(acc) for t in L.transactions() if t.meta.get("invoice") == inv.number) == 0


def test_closed_account_stays_in_the_reports_of_its_years(repo, ledger):
    with repo.write("Konto"):
        acc = ledger.add_account("Expenses", "6777", "Altes Konto")
        ledger.book(f"{YEAR - 1}-06-01", "Ausgabe", [(acc, 30), (ledger.by_number(1000), -30)])
    (ledger.dir / "accounts.beancount").open("a").write(f"\n{YEAR}-01-01 close {acc}\n")
    with repo.write("geschlossen"):
        pass
    L = Ledger(repo)
    start, end = dt.date(YEAR - 1, 1, 1), dt.date(YEAR - 1, 12, 31)
    assert any(a.name == acc for a, __ in L.income_statement(start, end)["expenses"])
    assert L.balance_sheet(end)["balanced"]
    assert not any(a.name == acc for a, __ in L.income_statement(dt.date(YEAR, 1, 1), dt.date(YEAR, 12, 31))["expenses"])


# ---------------------------------------------------------------- country and QR bill

def test_country_must_be_a_two_letter_code(demo):
    with pytest.raises(MemberError), demo.write("x"):
        Members(demo).update("M0004", {"country": "Schweiz"})
    with demo.write("ok"):
        m, __ = Members(demo).update("M0004", {"country": "de"})
    assert m["country"] == "DE"


def test_qr_bill_survives_a_bad_debtor_address(demo):
    inv = next(i for i in Ledger(demo).invoices() if i.open_amount > 0)
    member = dict(Members(demo).get(inv.member_id), country="ÖS")
    assert qr.bill_svg(demo.settings, inv, member).startswith("<")
    assert qr.problem(dict(demo.settings, currency="USD"))


# ---------------------------------------------------------------- right of access

def test_export_contains_groups_replies_and_events(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    key = _chor(anna)
    meeting = anna.post(f"/api/groups/{key}/meetings", {"title": "Probe", "start": "2030-12-03T19:30"}).json()["meeting"]
    dario.post(f"/api/groups/{key}/meetings/{meeting['id']}/reply", {"answer": "yes", "note": "komme später"})
    data = json.loads(dario.get("/api/me/export.json").content)
    assert {"key": key, "name": "Chor", "leader": False} in data["groups"]
    assert data["replies"][0]["note"] == "komme später" and data["replies"][0]["group"] == key
    assert "events" in data and "messages" in data and "votes" in data


# ---------------------------------------------------------------- calendar feed ends with the login

def test_calendar_feed_ends_when_the_login_is_deactivated(client_for, app):
    url = client_for("dario").post("/api/meetings/feed").json()["url"]
    assert Client(app).get(url).status_code == 200
    r = client_for("anna").put("/api/admin/users/dario", {"roles": ["member"], "active": False})
    assert r.status_code == 200, r.text
    assert Client(app).get(url).status_code == 404


# ---------------------------------------------------------------- exports and uploads

def test_csv_cells_are_not_formulas():
    assert csv_cell("=HYPERLINK(\"x\")") == "'=HYPERLINK(\"x\")"
    assert csv_cell("+41 79 000 00 00") == "'+41 79 000 00 00"
    assert csv_cell("-12.50") == "-12.50" and csv_cell("Anna") == "Anna" and csv_cell(None) == ""


def test_member_csv_neutralises_formulas(client_for, demo):
    with demo.write("Formel"):
        Members(demo).update("M0004", {"city": "=cmd|' /C calc'!A0"})
    text = client_for("anna").get("/api/members/export.csv").content.decode("utf-8-sig")
    assert ";'=cmd" in text


def test_bad_content_length_and_no_api_docs(client_for, demo):
    c = client_for("beat")
    r = c.c.post("/api/finance/bookings", content=b"x", headers={"content-length": "abc", "X-CSRF-Token": c.csrf})
    assert r.status_code == 400
    assert c.get("/api/openapi.json").status_code == 404 and c.get("/api/docs").status_code == 404
    assert make_app(demo.path, api_docs=True) and Client(make_app(demo.path, api_docs=True)).get("/api/openapi.json").status_code == 200


# ---------------------------------------------------------------- expired session

def test_write_after_session_expiry_is_401_not_403(client_for):
    c = client_for("dario")
    c.c.cookies.clear()                       # the browser dropped the expired session cookie
    r = c.put("/api/me", {"city": "Zug"})
    assert r.status_code == 401
    assert client_for().post("/api/auth/login", {"username": "dario", "password": "x"}, csrf=False).status_code == 403


# ---------------------------------------------------------------- applicants and passwords

def test_applicant_cannot_declare_resignation(demo):
    with demo.write("Antrag"):
        m = Members(demo).create({"first_name": "Ali", "last_name": "Antrag", "status": "applicant"})
    with pytest.raises(MemberError), demo.write("x"):
        Members(demo).declare_resignation(m["id"])


def test_overlong_password_is_refused(repo):
    from zaeme.core.auth import AuthError, check_password_policy

    with pytest.raises(AuthError):
        check_password_policy("Aa1" + "x" * 2000)
    assert Users(repo).verify("nobody", "x" * 5000) is False


# ---------------------------------------------------------------- file names, git remote, exports, uploads and the ledger

def test_batch_pdf_name_without_period_has_the_date(client_for):
    c = client_for("beat")
    r = c.get("/api/invoices/print.pdf")
    assert f'filename="rechnungen-{dt.date.today().isoformat()}.pdf"' in r.headers["content-disposition"]
    r = c.get("/api/invoices/print.pdf", params={"period": '2026"; filename*=evil'})
    assert '"; filename*' not in r.headers["content-disposition"]


@pytest.mark.parametrize("url", ["https://ghp_token123@github.com/verein/daten.git",
                                 "https://user:pw@git.example.ch/v.git", "ssh://git:pw@host/v.git"])
def test_any_https_user_info_is_refused(client_for, demo, url):
    assert client_for("anna").put("/api/admin/data/remote", {"remote": url}).status_code == 422
    assert not demo.settings.get("git_remote")


def test_export_covers_category_groups_with_any_key(client_for, demo):
    cfg = demo.settings
    cfg["categories"]["gönner"] = {"label": "Gönner", "fee": "0"}
    with demo.write("Kategorie"):
        demo.save_settings(cfg)
        Members(demo).update("M0004", {"category": "gönner"}, board=True)
    anna, dario = client_for("anna"), client_for("dario")
    key = "auto-cat-gönner"
    r = anna.post(f"/api/groups/{key}/meetings", {"title": "Treffen", "start": "2030-12-03T19:30"})
    assert r.status_code == 201, r.text
    dario.post(f"/api/groups/{key}/meetings/{r.json()['meeting']['id']}/reply", {"answer": "yes"})
    data = json.loads(dario.get("/api/me/export.json").content)
    assert [x["group"] for x in data["replies"]] == [key]


def test_chunked_bodies_are_capped_not_refused(client_for, demo, app):
    from zaeme.api.routes.finance import MAX_UPLOAD

    c = client_for("dario")
    small = (part for part in [b'{"city": ', b'"Zug"}'])
    r = c.c.put("/api/me", content=small, headers={"X-CSRF-Token": c.csrf, "content-type": "application/json"})
    assert r.status_code == 200, r.text
    big = (b"x" * 1024 * 1024 for __ in range(MAX_UPLOAD // (1024 * 1024) + 2))
    r = c.c.put("/api/me", content=big, headers={"X-CSRF-Token": c.csrf, "content-type": "application/json"})
    assert r.status_code == 413
    r = c.c.put("/api/me", content=b"{}", headers={"X-CSRF-Token": c.csrf, "content-length": str(MAX_UPLOAD * 2),
                                                   "content-type": "application/json"})
    assert r.status_code == 413


def test_existing_tag_rolls_back_the_year_close(client_for, demo):
    ledger = Ledger(demo)
    with demo.write("Buchung Vorjahr"):
        ledger.book(f"{YEAR - 1}-12-01", "Altes Jahr", [(ledger.by_number(1000), 10), (ledger.by_number(3800), -10)])
    demo.tag(f"abschluss-{YEAR - 1}", "alt", ("Test", "t@example.ch"))
    head = demo.git("rev-parse", "HEAD")
    r = client_for("beat").post("/api/finance/close", {"confirm": str(YEAR - 1)})
    assert r.status_code == 422 and "existiert bereits" in r.json()["message"]
    assert demo.git("rev-parse", "HEAD") == head and not demo.settings.get("closed_through")


def test_readers_keep_the_committed_state_while_another_thread_writes(demo):
    reader = Ledger(demo)
    before = len(reader.transactions())
    writing, done = threading.Event(), threading.Event()

    def writer():
        L = Ledger(demo)
        try:
            with demo.write("wird zurückgerollt"):
                L.book(dt.date.today(), "Gleich weg", [(L.by_number(1000), 1), (L.by_number(3800), -1)])
                writing.set()
                done.wait(10)
                raise RuntimeError("abbrechen")
        except RuntimeError:
            pass

    t = threading.Thread(target=writer)
    t.start()
    assert writing.wait(10)
    assert len(reader.transactions()) == before          # the uncommitted booking is not served
    done.set()
    t.join(10)
    assert len(reader.transactions()) == before and reader.errors() == []


def test_cancelling_an_invoice_with_fees_validates_once(demo, monkeypatch):
    L = Ledger(demo)
    inv = next(i for i in L.invoices() if i.open_amount > 0 and not i.payments)
    with demo.write("Mahngebühren"):
        L.add_charge(inv.number, dt.date.today(), "5.00", "Mahngebühr 1")
        L.add_charge(inv.number, dt.date.today(), "5.00", "Mahngebühr 2")
    calls = []
    real = Ledger._validate
    monkeypatch.setattr(Ledger, "_validate", lambda self: calls.append(1) or real(self))
    with demo.write("Storno"):
        L.reverse(inv.txn_id)
    assert len(calls) == 1 and Ledger(demo).invoice(inv.number).cancelled


# ---------------------------------------------------------------- login and two-factor

def _totp_on(demo, username):
    from zaeme.core import totp as T
    from zaeme.core.totp import Totp

    secret = Totp(demo).start(username)
    assert Totp(demo).confirm(username, T.code_at(secret, int(time.time() // T.PERIOD)))
    return secret


def test_totp_file_is_never_readable_by_others(demo, monkeypatch):
    import os
    import stat

    from zaeme.core.totp import Totp

    seen = []
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda src, dst: (seen.append(stat.S_IMODE(os.stat(src).st_mode)),
                                                         real(src, dst))[1])
    old = os.umask(0o022)
    try:
        Totp(demo).start("anna")
        Totp(demo).start("beat")
    finally:
        os.umask(old)
    assert seen == [0o600, 0o600]                       # already 0600 before it takes the place
    assert stat.S_IMODE((demo.local / "totp.json").stat().st_mode) == 0o600
    assert stat.S_IMODE(demo.local.stat().st_mode) == 0o700


def test_purging_a_member_removes_the_second_factor(client_for, demo):
    from zaeme.core.totp import Totp

    _totp_on(demo, "erika")
    with demo.write("Erika ausgetreten, Frist abgelaufen"):
        Members(demo).update("M0005", {"status": "resigned", "left": "2000-12-31"}, board=True)
    anna = client_for("anna")
    assert anna.post("/api/inventory/I0002/return", {}).status_code == 200   # her uniform first: a lent item blocks purging
    assert anna.delete("/api/members/M0005").status_code == 200
    assert "erika" not in Totp(demo)._load()
    # the name can be given out again, without the old person's second factor
    assert anna.post("/api/members/M0006/login", {"username": "erika", "send_mail": False}).status_code == 200
    row = next(u for u in anna.get("/api/admin/users").json()["users"] if u["username"] == "erika")
    assert row["member_id"] == "M0006" and row["totp"] is False


def test_a_new_login_drops_a_left_over_second_factor(client_for, demo):   # left over on older instances
    from zaeme.core.totp import Totp

    anna = client_for("anna")
    _totp_on(demo, "dario")
    # a name already taken is refused, and its owner keeps the second factor
    assert anna.post("/api/members/M0006/login", {"username": "dario", "send_mail": False}).status_code == 422
    assert Totp(demo).enabled("dario")
    _totp_on(demo, "fritz")                              # orphaned: no login of that name
    assert anna.post("/api/members/M0006/login", {"username": "fritz", "send_mail": False}).status_code == 200
    assert not Totp(demo).enabled("fritz")


def test_own_password_checks_are_rate_limited(client_for):
    carla = client_for("carla")
    wrong = {"old": "falsch-falsch-1", "new": "neu-neu-neu-9", "new2": "neu-neu-neu-9"}
    assert [carla.post("/api/me/password", wrong).status_code for __ in range(9)] == [422] * 8 + [429]
    # the same budget for switching off 2FA, even with the right password until the window is over
    assert carla.post("/api/me/totp/disable", {"password": "demo-passwort-1"}).status_code == 429
    dario = client_for("dario")
    codes = [dario.post("/api/me/totp/disable", {"password": "falsch-falsch-1"}).status_code for __ in range(9)]
    assert codes == [422] * 8 + [429]


def test_password_change_ends_a_half_finished_2fa_login(demo):
    from zaeme.core import totp as T

    secret = _totp_on(demo, "carla")
    c = Client(make_app(demo.path))
    assert c.login("carla").json()["totp_required"]
    with demo.write("Passwort geändert"):
        Users(demo).set_password("carla", None, "ein-anderes-passwort-7")
    code = T.code_at(secret, int(time.time() // T.PERIOD) + 1)
    assert c.post("/api/auth/totp", {"code": code}).status_code == 401
    assert c.get("/api/me").status_code == 401


@pytest.mark.parametrize("route", ["confirm", "disable", "reset"])
def test_failed_commit_leaves_the_2fa_state_unchanged(client_for, demo, monkeypatch, route):
    from zaeme.core import events, totp as T
    from zaeme.core.totp import Totp

    beat, anna = client_for("beat"), client_for("anna")
    if route == "confirm":
        secret = beat.post("/api/me/totp/start").json()["secret"].replace(" ", "")
    else:
        secret = _totp_on(demo, "beat")
    before = Totp(demo).enabled("beat")

    def boom(*a, **kw):
        raise OSError("Datenträger voll")
    monkeypatch.setattr(events, "append", boom)
    try:
        if route == "confirm":
            r = beat.post("/api/me/totp/confirm", {"code": T.code_at(secret, int(time.time() // T.PERIOD))})
        elif route == "disable":
            r = beat.post("/api/me/totp/disable", {"password": "demo-passwort-1",
                                                   "code": T.code_at(secret, int(time.time() // T.PERIOD) + 1)})
        else:
            r = anna.post("/api/admin/users/beat/totp/reset")
        assert r.status_code >= 500
    except OSError:
        pass
    assert Totp(demo).enabled("beat") is before


def test_forgot_password_keeps_the_boards_link_and_limits_the_account(client_for, demo):
    anna = client_for("anna")
    board = anna.post("/api/members/M0004/login", {"username": "dario", "send_mail": False}).json()["invite_link"]
    token = board.rsplit("/", 1)[-1]
    app = make_app(demo.path, smtp={"dry_run": True})
    c = Client(app)
    for login in ["dario"] * 5 + ["dario@example.ch"] * 5:
        app.state.reset_limiter.reset("testclient")      # as if from another address each time
        assert c.post("/api/auth/forgot", {"login": login}).status_code == 200
    run_reset_jobs(demo)
    resets = [j for j in demo.jobs.pending() if j.payload.get("ref", {}).get("password_reset")]
    assert len(resets) == 5                              # one account, one budget
    assert c.get(f"/api/auth/invite/{token}").json() == {"username": "dario"}   # the board's link still works
    login = json.loads(client_for("dario").get("/api/me/export.json").content)["login"]
    assert "reset" not in login and "invite" not in login
    # the mailed link works too, and setting the password ends both
    mailed = next(w for w in resets[-1].payload["body"].split() if "/invite/" in w).rsplit("/", 1)[-1]
    r = c.post(f"/api/auth/invite/{mailed}", {"password": "ein-neues-passwort-9", "password2": "ein-neues-passwort-9"})
    assert r.status_code == 200
    assert c.get(f"/api/auth/invite/{token}").status_code == 404


def test_export_of_a_login_without_member_record_has_no_bookings(client_for, demo):
    with demo.write("Login ohne Mitglied"):
        Users(demo).create("root", "", ["admin"], password="demo-passwort-1")
    # also when the entry says null (an older or hand-edited access/users.yaml)
    users = demo.read_data("access/users.yaml")
    users["root"]["member_id"] = None
    with demo.write("Login ohne Mitglied (null)"):
        demo.write_data("access/users.yaml", users)
    assert any(not t.meta.get("member") for t in Ledger(demo).transactions())   # general bookings exist
    r = client_for("root").get("/api/me/export.json")
    assert r.status_code == 200 and "meine-daten-root.json" in r.headers["content-disposition"]
    data = json.loads(r.content)
    assert data["member"] is None and data["login"]["username"] == "root"
    for key in ("bookings", "events", "circulars", "expense_claims", "donations"):
        assert data[key] == [], key
    # a member's own export still has their bookings
    assert json.loads(client_for("dario").get("/api/me/export.json").content)["bookings"]


@pytest.mark.parametrize("households", [True, False])
def test_member_page_lists_invoices_newest_first(client_for, demo, households):
    led, member = Ledger(demo), Members(demo).get("M0001")
    with demo.write("Rechnungen"):
        for day in ("03-01", "04-01"):
            led.create_invoice(member, "10", f"{YEAR}-{day}", f"Beitrag {day}")
    if not households:
        with demo.write("Haushalte aus"):
            cfg = demo.settings
            cfg.setdefault("modules", {})["households"] = False
            demo.save_settings(cfg)
    invoices = client_for("anna").get("/api/members/M0001").json()["invoices"]
    assert len(invoices) >= 3
    keys = [(i["date"], i["number"]) for i in invoices]
    assert keys == sorted(keys, reverse=True)


# ---------------------------------------------------------------- households and assembly

@pytest.mark.parametrize("change", ["link", "unlink", "update"])
def test_household_change_keeps_a_concurrent_link(client_for, demo, monkeypatch, change):
    from zaeme.modules.households import api as households_api, core as H

    real, calls = households_api.household_or_404, []

    def stale_read(ctx, household_id):
        h = real(ctx, household_id)
        if not calls:                    # another board member links Anna between this read and the lock
            with demo.write("parallel"):
                H.link(demo, Members(demo), H.get(demo, household_id), "M0001")
        calls.append(household_id)
        return h

    monkeypatch.setattr(households_api, "household_or_404", stale_read)
    anna = client_for("anna")
    r = {"link": lambda: anna.post("/api/households/H0001/members", {"member": "M0002"}),
         "unlink": lambda: anna.post("/api/households/H0001/members/M0005/unlink"),
         "update": lambda: anna.put("/api/households/H0001", {"name": "Familie Neu"})}[change]()
    assert r.status_code == 200, r.text
    assert "M0001" in H.current(H.get(demo, "H0001"))
    assert H.of_member(demo, "M0001")["id"] == "H0001"


def test_invitation_text_and_announced_items_come_from_the_same_agenda(client_for, demo, monkeypatch):
    from zaeme.modules.assembly import api as assembly_api, core as A

    anna = client_for("anna")
    a = anna.post("/api/assemblies", {"title": "GV", "start": f"{YEAR + 1}-06-20T19:30"}).json()["assembly"]
    real, item = assembly_api._managed, a["agenda"][-1]["id"]

    def stale_read(ctx, assembly_id):
        rec = real(ctx, assembly_id)     # another board member renames an item before the lock
        with demo.write("parallel"):
            fresh = A.get(demo, assembly_id)
            A.set_agenda(demo, fresh, [{**i, "title": "Neues Traktandum"} if i["id"] == item else i
                                       for i in fresh["agenda"]])
        return rec

    monkeypatch.setattr(assembly_api, "_managed", stale_read)
    assert anna.post(f"/api/assemblies/{a['id']}/invite", {"email": False}).status_code == 200
    sent = A.get(demo, a["id"])["invitations"][-1]
    assert sent["titles"][item] == "Neues Traktandum"
    assert "Neues Traktandum" in (demo.path / sent["document"]).read_text()


def test_each_invitation_keeps_its_own_text(client_for, demo):   # re-invitation in the same year
    from zaeme.modules.assembly import core as A

    anna = client_for("anna")
    a = anna.post("/api/assemblies", {"title": "GV", "start": f"{YEAR + 1}-06-20T19:30"}).json()["assembly"]
    base = f"/api/assemblies/{a['id']}"
    assert anna.post(f"{base}/invite", {"email": False}).status_code == 200
    assert anna.put(base, {"start": f"{YEAR + 1}-06-27T19:30"}).status_code == 200
    assert anna.post(f"{base}/invite", {"email": False}).status_code == 200
    first, second = (demo.path / i["document"] for i in A.get(demo, a["id"])["invitations"])
    assert first != second and first.name == f"{a['id']}-einladung.md" and second.name == f"{a['id']}-einladung-2.md"
    assert "20.06." in first.read_text() and "27.06." in second.read_text()


# ---------------------------------------------------------------- expense claims and payment files

def _pain_party(**kw):
    from zaeme.core import pain001
    return pain001.Party(**{"name": "Erika Jung", "iban": "CH5604835012345678009", "street": "Bahnhofstrasse",
                            "house_no": "14", "postcode": "3000", "city": "Bern", **kw})


def test_pain001_leaves_out_blank_address_fields_and_never_cuts_the_country():
    import xml.etree.ElementTree as ET

    from zaeme.core import pain001

    def address(**kw):
        pf = pain001.PaymentFile(_pain_party(name="Verein"), dt.date(2026, 11, 30), "CHF",
                                 [pain001.Transfer("S2026-0001", Decimal("1.00"), _pain_party(**kw))], msg_id="M")
        adr = ET.fromstring(pain001.build(pf)).find(f".//{{{pain001.NS}}}Cdtr/{{{pain001.NS}}}PstlAdr")
        return None if adr is None else {e.tag.split("}")[1]: e.text for e in adr}

    assert address(street="  ", house_no="3", postcode=" ") == {"TwnNm": "Bern", "Ctry": "CH"}
    assert address(city="  ") is None                  # a blank town: no address at all
    assert address(country=" de ")["Ctry"] == "DE" and address(country="")["Ctry"] == "CH"
    for bad in ("Schweiz", "Ö", "1A"):
        with pytest.raises(ValueError):
            address(country=bad)


def test_association_country_is_checked_for_the_payment_file(client_for, demo):
    anna, beat = client_for("anna"), client_for("beat")
    settings = anna.get("/api/admin/settings").json()
    for bad in ("Schweiz", "1A"):
        r = anna.put("/api/admin/settings", dict(settings, country=bad))
        assert r.status_code == 422 and "zweistelligen Code" in r.json()["message"]
    assert anna.put("/api/admin/settings", dict(settings, country=" de ")).status_code == 200
    assert demo.settings["country"] == "DE"
    # an older or hand-edited settings.yaml: the treasurer sees why, instead of a file the bank rejects
    with demo.write("Land von Hand"):
        demo.save_settings(dict(demo.settings, country="Schweiz"))
    assert "zweistelligen Code" in beat.get("/api/expenses").json()["pain001_problem"]
    r = beat.get("/api/expenses/pain001?iban=CH5209000000250012345")
    assert r.status_code == 422 and "zweistelligen Code" in r.json()["message"]


def test_a_paid_claim_keeps_its_approval_until_the_payout_is_reversed(client_for, demo):
    from zaeme.modules.expenses import core as E

    beat = client_for("beat")
    claim = next(c for c in E.claims(demo, Ledger(demo)) if c.payable)
    assert beat.post("/api/expenses/pay", {"ids": [claim.id], "money": "Assets:1020-Bank"}).status_code == 200
    paid = E.get(demo, Ledger(demo), claim.id)
    payable = Ledger(demo).payable_account(paid.member_id, create=False)
    with pytest.raises(LedgerError, match="Auszahlung"), demo.write("x"):
        Ledger(demo).reverse(paid.txn_id, user="beat")
    r = beat.post(f"/api/finance/transactions/{paid.txn_id}/reverse", {"reason": "Irrtum"})
    assert r.status_code == 422 and claim.id in r.json()["message"]
    ledger = Ledger(demo)
    assert E.get(demo, ledger, claim.id).status == E.PAID and ledger.account_balance(payable) == 0
    # payout first, then the approval: allowed, and the reversal stays linked to the claim
    assert beat.post(f"/api/finance/transactions/{paid.payment_id}/reverse", {"reason": "Irrtum"}).status_code == 201
    assert beat.post(f"/api/finance/transactions/{paid.txn_id}/reverse", {"reason": "Irrtum"}).status_code == 201
    ledger = Ledger(demo)
    assert E.get(demo, ledger, claim.id).status == E.CANCELLED and ledger.account_balance(payable) == 0
    storno = ledger.txn(ledger.txn(paid.txn_id).reversed_by)
    assert storno.meta["claim"] == claim.id


def test_own_claims_are_flagged_when_approved_and_paid(client_for, demo):
    beat, dario = client_for("beat"), client_for("dario")
    files = {"receipt": ("q.pdf", b"%PDF-1.4\n", "application/pdf")}
    day = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    own = beat.post("/api/expenses", data={"date": day, "amount": "12.00", "text": "Porto"}, files=files).json()["id"]
    other = dario.post("/api/expenses", data={"date": day, "amount": "8.00", "text": "Kopien"}, files=files).json()["id"]
    txns = {}
    for claim_id in (own, other):
        r = beat.post(f"/api/expenses/{claim_id}/approve", {"account": "Expenses:4400-Material"})
        assert r.status_code == 201, r.text
        txns[claim_id] = r.json()["id"]
    claims = {c["id"]: c for c in beat.get("/api/expenses").json()["claims"]}
    assert claims[own]["self_approved"] is True and claims[other]["self_approved"] is False
    assert beat.get(f"/api/expenses/{own}").json()["claim"]["self_approved"] is True
    ledger = Ledger(demo)
    assert ledger.txn(txns[own]).meta.get("self_approved") == "true"
    assert "self_approved" not in ledger.txn(txns[other]).meta
    pay = beat.post("/api/expenses/pay", {"ids": [own, other], "money": "Assets:1020-Bank"}).json()["ids"]
    ledger = Ledger(demo)
    assert [ledger.txn(t).meta.get("self_paid") for t in pay] == ["true", None]


# ---------------------------------------------------------------- images and PDF text

def _png_header(width: int, height: int) -> bytes:
    """Only the header of a PNG: Pillow knows its size without decoding a pixel."""
    import struct
    import zlib

    ihdr = b"IHDR" + struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + ihdr + struct.pack(">I", zlib.crc32(ihdr))
            + b"\0\0\0\0IEND\xaeB`\x82")


def test_receipt_photos_never_keep_their_metadata():
    import io

    from PIL import Image, PngImagePlugin

    from zaeme.core import images

    # a small photo already compressed hard: the re-encoded one is not smaller, GPS must go anyway
    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"
    exif.get_ifd(0x8825).update({1: "N", 2: (47.0, 22.0, 0.0), 3: "E", 4: (8.0, 32.0, 0.0)})
    raw = io.BytesIO()
    Image.merge("RGB", [Image.effect_noise((800, 600), 60)] * 3).save(raw, "JPEG", quality=40, exif=exif)
    data, ext = images.shrink(raw.getvalue(), "jpg")
    assert ext == "jpg" and data != raw.getvalue()
    with Image.open(io.BytesIO(data)) as out:
        assert not out.getexif() and "exif" not in out.info and out.size == (800, 600)
    assert b"SecretCamera" not in data

    # a tiny PNG with a text chunk and EXIF
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", "GPS 47.37 8.54")
    png = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(png, "PNG", pnginfo=info, exif=exif)
    data, ext = images.shrink(png.getvalue(), "png")
    assert ext == "jpg" and b"GPS 47.37" not in data and b"SecretCamera" not in data

    # without metadata, a small file is still kept as it is
    plain = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(plain, "PNG")
    assert images.shrink(plain.getvalue(), "png") == (plain.getvalue(), "png")


def test_receipt_photos_with_too_many_pixels_are_refused(client_for, demo):
    import io

    from PIL import Image

    from zaeme.core import images

    dario = client_for("dario")
    day = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    before = sorted(demo.path.rglob("*.yaml"))
    # 7000 × 7000 (49 MP, under Pillow's own warning), and 20 000 × 20 000 (Pillow refuses to open it)
    for size in (7000, 20_000):
        r = dario.post("/api/expenses", data={"date": day, "amount": "9.00", "text": "Bild"},
                       files={"receipt": ("bombe.png", _png_header(size, size), "image/png")})
        assert r.status_code == 422 and "Megapixel" in r.json()["message"]
    assert not list((demo.path / "documents").rglob("*bombe*")) and sorted(demo.path.rglob("*.yaml")) == before
    # a large phone photo (54 MP) is decoded at a reduced size and still accepted
    big = io.BytesIO()
    Image.new("L", (9000, 6000), 128).save(big, "JPEG", quality=90)
    data, ext = images.shrink(big.getvalue(), "jpg")
    with Image.open(io.BytesIO(data)) as out:
        assert ext == "jpg" and max(out.size) <= images.MAX_SIDE


def test_long_words_are_broken_at_the_margin():
    from zaeme.core import pdf

    pdf._fonts()
    width = pdf.RIGHT - pdf.LEFT
    url = "https://example.ch/" + "a" * 200
    for text in ("x" * 300, "=" * 120, f"Siehe {url} danach", "kurz und gut"):
        lines = pdf._wrap(text, width)
        assert all(pdf._width(line, pdf.FONT, 10) <= width for line in lines)
        assert "".join(lines).replace(" ", "") == text.replace(" ", "")   # nothing lost
    assert pdf._wrap("kurz und gut\n\nzweiter Absatz", width) == ["kurz und gut", "", "zweiter Absatz"]


# ---------------------------------------------------------------- forgot password, payment files, rollback and receipt photos

def test_forgot_password_takes_the_same_steps_for_a_known_and_an_unknown_login(demo, monkeypatch):
    """No stopwatch: the request for a known login and the one for an unknown login make the same
    calls, in the same order (limiter, one read of the logins, one job); the commit with the new
    link and the mail happen in the worker, which does nothing for the unknown one."""
    from zaeme.core import auth, jobs, repo as R
    from zaeme.modules.mail import core as mail_core
    calls: list[str] = []

    def spy(cls, name):
        orig = getattr(cls, name)

        def wrapper(*a, **kw):
            calls.append(f"{cls.__name__}.{name}")
            return orig(*a, **kw)
        monkeypatch.setattr(cls, name, wrapper)
    for cls, name in [(R.DataRepo, "write"), (jobs.JobQueue, "enqueue"), (auth.Users, "_load"), (auth.Users, "_save"),
                      (auth.Users, "new_reset"), (Members, "by_email"), (RateLimiter, "blocked"), (RateLimiter, "fail")]:
        spy(cls, name)
    monkeypatch.setattr(mail_core, "queue_password_reset", lambda *a, **kw: calls.append("queue_password_reset"))
    app = make_app(demo.path, smtp={"dry_run": True})
    c = Client(app)
    before = demo.git("rev-list", "--count", "HEAD")
    traces = {}
    for login in ["dario", "niemand", "dario@example.ch", "niemand@example.ch"]:
        app.state.reset_limiter.reset("testclient")
        calls.clear()
        r = c.post("/api/auth/forgot", {"login": login})
        assert r.status_code == 200, r.text
        traces[login] = list(calls)
    assert traces["dario"] == traces["niemand"]
    assert traces["dario@example.ch"] == traces["niemand@example.ch"]
    for trace in traces.values():
        assert trace.count("JobQueue.enqueue") == 1
        assert not {"DataRepo.write", "Users._save", "Users.new_reset", "queue_password_reset"} & set(trace)
    assert demo.git("rev-list", "--count", "HEAD") == before
    resets = sorted((j for j in demo.jobs.pending() if j.kind == "password-reset"), key=lambda j: j.id)
    assert [sorted(j.payload) for j in resets] == [["link", "username"]] * 4
    assert [j.payload["username"] for j in resets] == ["dario", "", "dario", ""]
    # the worker makes the link for the known login only
    calls.clear()
    assert run_reset_jobs(demo) == ["Rücksetzlink für dario", "nothing to do"] * 2
    assert calls.count("queue_password_reset") == 2 and calls.count("Users.new_reset") == 2


def test_forgot_password_job_checks_the_login_again(demo):
    from zaeme.modules.mail import tasks
    link = "https://verein.example/invite/"
    assert tasks.password_reset(demo, {"username": "", "link": link}) == "nothing to do"
    assert tasks.password_reset(demo, {"username": "gibtsnicht", "link": link}) == "nothing to do"
    with demo.write("Login aus"):
        Users(demo).set_roles("dario", ["member"], active=False)
    assert tasks.password_reset(demo, {"username": "dario", "link": link}) == "nothing to do"
    with demo.write("Ohne E-Mail"):
        m = Members(demo).get("M0005")
        m["email"] = ""
        demo.write_data("members/M0005.yaml", m)
    assert tasks.password_reset(demo, {"username": "erika", "link": link}) == "erika: keine E-Mail-Adresse"
    assert not Users(demo).get("erika").get("reset")
    assert not [j for j in demo.jobs.pending() if j.payload.get("ref", {}).get("password_reset")]


def test_self_paid_is_shown_in_the_claim_view(client_for, demo):
    beat, dario = client_for("beat"), client_for("dario")
    files = {"receipt": ("q.pdf", b"%PDF-1.4\n", "application/pdf")}
    day = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    own = beat.post("/api/expenses", data={"date": day, "amount": "12.00", "text": "Porto"}, files=files).json()["id"]
    other = dario.post("/api/expenses", data={"date": day, "amount": "8.00", "text": "Kopien"}, files=files).json()["id"]
    for claim_id in (own, other):
        assert beat.post(f"/api/expenses/{claim_id}/approve", {"account": "Expenses:4400-Material"}).status_code == 201
    claims = {c["id"]: c for c in beat.get("/api/expenses").json()["claims"]}
    assert claims[own]["self_paid"] is False                # approved, not paid yet
    pay = beat.post("/api/expenses/pay", {"ids": [own, other], "money": "Assets:1020-Bank"}).json()["ids"]
    claims = {c["id"]: c for c in beat.get("/api/expenses").json()["claims"]}
    assert claims[own]["self_paid"] is True and claims[other]["self_paid"] is False
    assert beat.get(f"/api/expenses/{own}").json()["claim"]["self_paid"] is True
    assert client_for("carla").get(f"/api/expenses/{own}").json()["claim"]["self_paid"] is True   # the auditor
    # the flag belongs to the payout: reversed, the claim is unpaid and no longer flagged
    assert beat.post(f"/api/finance/transactions/{pay[0]}/reverse", {"reason": "Irrtum"}).status_code == 201
    claim = beat.get(f"/api/expenses/{own}").json()["claim"]
    assert claim["status"] == "genehmigt" and claim["self_paid"] is False


def test_hand_edited_member_country_gives_a_clear_422_payment_file(client_for, demo):
    from zaeme.modules.expenses import core as E

    beat = client_for("beat")
    claim = next(c for c in E.claims(demo, Ledger(demo)) if c.payable)
    path = demo.path / "members" / f"{claim.member_id}.yaml"
    member = demo.read_data("members", path.name)
    assert member.get("iban")
    url = "/api/expenses/pain001?iban=CH5209000000250012345"
    for bad in ("Schweiz", 41):
        with demo.write("Land von Hand"):
            path.write_text(json.dumps(dict(member, country=bad)), encoding="utf-8")
        r = beat.get(url)
        assert r.status_code == 422, r.text
        assert claim.id in r.json()["message"] and claim.member_id in r.json()["message"]
    with demo.write("Land korrigiert"):
        path.write_text(json.dumps(dict(member, country=" ch ")), encoding="utf-8")
    r = beat.get(url)
    assert r.status_code == 200 and b"<Ctry>CH</Ctry>" in r.content


def test_password_change_ends_outstanding_links(client_for, demo):
    users = Users(demo)
    with demo.write("Links"):
        invite = users.new_invite("carla")
        reset = users.new_reset("carla", dt.timedelta(hours=2))
    c = Client(make_app(demo.path))
    assert all(c.get(f"/api/auth/invite/{t}").status_code == 200 for t in (invite, reset))
    carla = client_for("carla")
    r = carla.post("/api/me/password", {"old": "demo-passwort-1", "new": "ein-neues-passwort-9", "new2": "ein-neues-passwort-9"})
    assert r.status_code == 200
    for token in (invite, reset):
        assert c.get(f"/api/auth/invite/{token}").status_code == 404
        r = c.post(f"/api/auth/invite/{token}", {"password": "noch-ein-passwort-3", "password2": "noch-ein-passwort-3"})
        assert r.status_code == 404
    assert "invite" not in Users(demo).get("carla") and "reset" not in Users(demo).get("carla")
    assert Users(demo).verify("carla", "ein-neues-passwort-9")


def test_failed_commit_rolls_the_files_back(demo, tmp_path):
    from zaeme.core.repo import RepoError

    hooks = tmp_path / "hooks"
    hooks.mkdir()
    (hooks / "pre-commit").write_text("#!/bin/sh\necho 'kein Platz' >&2\nexit 1\n")
    (hooks / "pre-commit").chmod(0o755)
    demo.git("config", "core.hooksPath", str(hooks))       # git commit fails after git add -A
    head = demo.git("rev-parse", "HEAD")
    member = demo.path / "members" / "M0001.yaml"
    before = member.read_bytes()
    ledger_files = {p: p.read_bytes() for p in (demo.path / "ledger").rglob("*.beancount")}
    count = len(Ledger(demo).transactions())
    with pytest.raises(RepoError, match="kein Platz"), demo.write("Änderung"):
        member.write_text("{}")
        (demo.path / "documents" / "neu.txt").write_text("x")
        Ledger(demo).book(dt.date.today(), "Spende", [("Assets:1000-Kasse", Decimal("5")), ("Income:3200-Sponsoring", Decimal("-5"))])
    assert member.read_bytes() == before and not (demo.path / "documents" / "neu.txt").exists()
    assert {p: p.read_bytes() for p in ledger_files} == ledger_files and len(Ledger(demo).transactions()) == count
    assert not demo.is_dirty() and demo.git("rev-parse", "HEAD") == head
    # the next write commits only its own change, nothing of the failed one
    demo.git("config", "--unset", "core.hooksPath")
    with demo.write("Nächste Änderung"):
        (demo.path / "documents" / "b.txt").write_text("y")
    assert [h["subject"] for h in demo.history(2)][0] == "Nächste Änderung"
    assert demo.git("show", "--name-only", "--format=", "HEAD").split() == ["documents/b.txt"]
    assert "Manuelle Änderungen übernommen" not in [h["subject"] for h in demo.history(5)]


def test_receipts_are_shrunk_before_the_write_lock(client_for, demo, monkeypatch):
    import io

    from PIL import Image

    from zaeme.core import images

    seen = []
    shrink = images.shrink

    def spy(data, ext):
        seen.append(demo.busy())                            # another DataRepo (the API's) holds the lock?
        return shrink(data, ext)
    monkeypatch.setattr(images, "shrink", spy)
    photo = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(photo, "PNG")
    day = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    r = client_for("dario").post("/api/expenses", data={"date": day, "amount": "9.00", "text": "Kopien"},
                                 files={"receipt": ("q.png", photo.getvalue(), "image/png")})
    assert r.status_code == 201, r.text
    r = client_for("beat").post("/api/finance/bookings", data={"kind": "expense", "date": day, "amount": "9.00",
                                "text": "Kopien", "money": "Assets:1000-Kasse", "category": "Expenses:4400-Material"},
                                files={"document": ("q.png", photo.getvalue(), "image/png")})
    assert r.status_code == 201, r.text
    assert seen == [False, False]
    # the check itself works: busy while another DataRepo of the same directory writes
    from zaeme.core.repo import DataRepo
    with DataRepo(demo.path).write("x"):
        assert demo.busy()


def test_heic_receipts_are_refused_with_a_clear_message(client_for, demo):
    from zaeme.core import images

    with pytest.raises(images.HeicNotSupported, match="HEIC"):
        images.shrink(b"\0\0\0\x18ftypheic", "HEIC")
    before = sorted(p for p in demo.path.rglob("*") if ".git" not in p.parts and ".zaeme" not in p.parts)
    day = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    heic = ("IMG_0001.HEIC", b"\0\0\0\x18ftypheic\0\0\0\0", "image/heic")
    r = client_for("dario").post("/api/expenses", data={"date": day, "amount": "9.00", "text": "Kopien"},
                                 files={"receipt": heic})
    assert r.status_code == 422 and "HEIC" in r.json()["message"] and "JPG" in r.json()["message"]
    r = client_for("beat").post("/api/finance/bookings", data={"kind": "expense", "date": day, "amount": "9.00",
                                "text": "Kopien", "money": "Assets:1000-Kasse", "category": "Expenses:4400-Material"},
                                files={"document": ("bild.heif", heic[1], "image/heif")})
    assert r.status_code == 422 and "HEIC" in r.json()["message"]
    after = sorted(p for p in demo.path.rglob("*") if ".git" not in p.parts and ".zaeme" not in p.parts)
    assert after == before


# ---------------------------------------------------------------- donations, project sheets and bank uploads

def test_receipt_of_reversed_donations_is_withdrawn_not_printed(client_for, demo):
    from test_core import pdf_pages
    from zaeme.core import events
    from zaeme.modules.donations import archive as A, tasks as donation_tasks

    beat, carla, anna = client_for("beat"), client_for("carla"), client_for("anna")
    assert beat.post("/api/donations/receipts", {"year": YEAR}).json()["issued"] == [
        f"{YEAR}-M0001", f"{YEAR}-D0002", f"{YEAR}-D0001"]
    donation_tasks.archive_receipts(demo, {})
    stored = A.original(demo, f"{YEAR}-D0001").read_bytes()
    data = beat.get("/api/donations").json()
    for donor in ("D0001", "M0001"):      # each one's only donation of the year is reversed
        txn = next(x["id"] for x in data["donations"] if x["donor"] == donor)
        assert beat.post(f"/api/finance/transactions/{txn}/reverse", {"reason": "falsch"}).status_code == 201
    # outdated and standing: never printed with the others (cover + D0002 only)
    assert pdf_pages(carla.get(f"/api/donations/receipts.pdf?year={YEAR}").content) == 2
    out = beat.post("/api/donations/receipts", {"year": YEAR}).json()
    assert out["issued"] == [] and sorted(out["voided"]) == [f"{YEAR}-D0001", f"{YEAR}-M0001"]
    assert "Widerrufen" in out["message"] and "stimmen" not in out["message"]
    voids = events.query(demo, A.VOID)
    assert [(e["number"], e.get("member")) for e in voids] == [(f"{YEAR}-M0001", "M0001"), (f"{YEAR}-D0001", None)]
    assert A.original(demo, f"{YEAR}-D0001").read_bytes() == stored          # the voucher stays as it went out
    rows = {r["number"]: r for r in beat.get("/api/donations").json()["receipts"]}
    assert rows[f"{YEAR}-D0001"]["voided"] and not rows[f"{YEAR}-D0001"]["outdated"]
    assert not rows[f"{YEAR}-D0002"]["voided"]
    # no standing receipt any more: the default link has nothing to print, the number gives the original
    assert beat.get(f"/api/donations/receipt.pdf?donor=D0001&year={YEAR}").status_code == 404
    assert carla.get(f"/api/donations/receipt.pdf?donor=D0001&number={YEAR}-D0001").content == stored
    assert anna.get(f"/api/donations/receipt.pdf?donor=M0001&year={YEAR}").status_code == 404
    assert anna.get("/api/me").json()["donations"] == []
    export = anna.get("/api/me/export.json").json()
    assert [e["number"] for e in export["events"] if e["kind"] == A.VOID] == [f"{YEAR}-M0001"]
    assert pdf_pages(carla.get(f"/api/donations/receipts.pdf?year={YEAR}").content) == 2
    again = beat.post("/api/donations/receipts", {"year": YEAR}).json()
    assert again["voided"] == [] and "stimmen" in again["message"] and len(events.query(demo, A.VOID)) == 2
    # a donation after the withdrawal gets a new number, not the withdrawn one
    assert beat.post("/api/donations", {"donor": "D0001", "amount": "80", "money": "Assets:1020-Bank"}).status_code == 201
    assert beat.post("/api/donations/receipts", {"year": YEAR, "donors": ["D0001"]}).json()["issued"] == [f"{YEAR}-D0001-2"]


def test_outdated_receipt_below_the_minimum_is_reported_not_withdrawn(client_for, demo):
    from zaeme.core import events
    from zaeme.modules.donations import archive as A

    beat = client_for("beat")
    beat.post("/api/donations/receipts", {"year": YEAR})
    assert beat.post("/api/donations", {"donor": "D0002", "amount": "10", "money": "Assets:1020-Bank"}).status_code == 201
    out = beat.post("/api/donations/receipts", {"year": YEAR, "minimum": "1000"}).json()
    assert out["issued"] == [] and out["voided"] == [] and events.query(demo, A.VOID) == []
    assert "Mindestbetrag" in out["message"] and "stimmen" not in out["message"]
    fr = beat.post("/api/donations/receipts?lang=fr", {"year": YEAR, "minimum": "1000"}).json()["message"]
    assert "montant minimal" in fr


@pytest.mark.parametrize("second", ["delete", "put"])
def test_donor_change_after_a_concurrent_delete_is_a_404(client_for, demo, monkeypatch, second):
    from zaeme.modules.donations import api as donations_api, core as D

    beat = client_for("beat")
    assert beat.post("/api/donations/donors", {"first_name": "Lea", "last_name": "Neu"}).json()["donor"]["id"] == "D0003"
    real, calls = donations_api.external_or_404, []

    def stale_read(ctx, donor_id):
        d = real(ctx, donor_id)
        if not calls:                    # another treasurer deletes the donor between this read and the lock
            with demo.write("parallel"):
                D.delete(demo, Ledger(demo), demo.settings, D.get(demo, donor_id))
        calls.append(donor_id)
        return d

    monkeypatch.setattr(donations_api, "external_or_404", stale_read)
    r = (beat.delete("/api/donations/donors/D0003") if second == "delete"
         else beat.put("/api/donations/donors/D0003", {"first_name": "Lea", "last_name": "Neu", "city": "Thun"}))
    assert r.status_code == 404, r.text
    assert not (demo.path / "donors" / "D0003.yaml").exists()   # not brought back by the stale save


def test_account_sheet_of_one_project_shows_no_balance(client_for, demo):
    beat, L = client_for("beat"), Ledger(demo)
    bank_acc, income = L.by_number(1020), L.by_number(3800)
    with demo.write("Vorjahr"):
        L.book(f"{YEAR - 1}-06-01", "Vorjahr", [(bank_acc, Decimal("10000")), (income, Decimal("-10000"))])
    form = {"kind": "income", "date": f"{YEAR}-06-01", "amount": "200", "text": "Fest", "money": bank_acc,
            "category": income, "project": "konzert"}
    assert beat.post("/api/finance/bookings", data=form).status_code == 201

    full = beat.get("/api/finance/journal", params={"account": bank_acc, "fy": str(YEAR)}).json()
    opening = Decimal(full["opening"])
    assert opening == Ledger(demo).account_balance(bank_acc, end=dt.date(YEAR - 1, 12, 31))
    running = opening
    for row in full["rows"]:                       # the whole account keeps its running balance
        running += Decimal(row["amount"])
        assert Decimal(row["balance"]) == running

    part = beat.get("/api/finance/journal", params={"account": bank_acc, "project": "konzert", "fy": str(YEAR)}).json()
    assert part["opening"] is None and part["rows"] and all(row["balance"] is None for row in part["rows"])
    expected = [t.amount_on(bank_acc) for t in Ledger(demo).transactions(dt.date(YEAR, 1, 1), dt.date(YEAR, 12, 31),
                                                                          account=bank_acc, project="konzert")]
    assert [Decimal(row["amount"]) for row in part["rows"]] == expected and Decimal("200") in expected


def test_failed_commit_keeps_the_bank_upload_for_another_try(client_for, demo, monkeypatch):
    from zaeme.core.repo import DataRepo

    beat, L = client_for("beat"), Ledger(demo)
    token = _upload(beat, camt053(entry("12.50", ind="DBIT", svcr="KEEP1", info="Kontoführungsgebühr")))
    body = {"money": L.by_number(1020), "lines": [{"index": 0, "take": True, "account": L.by_number(6900)}]}
    real = DataRepo.commit

    def boom(self, message, *a, **kw):
        if message.startswith("Bankimport"):
            raise OSError("Datenträger voll")
        return real(self, message, *a, **kw)
    monkeypatch.setattr(DataRepo, "commit", boom)
    try:
        assert beat.post(f"/api/bank/imports/{token}", body).status_code >= 500
    except OSError:
        pass
    assert "KEEP1" not in Ledger(demo).bank_refs() and not demo.is_dirty()
    assert beat.get(f"/api/bank/imports/{token}").status_code == 200      # the upload is still there

    monkeypatch.setattr(DataRepo, "commit", real)
    r = beat.post(f"/api/bank/imports/{token}", body)
    assert r.status_code == 200 and r.json()["booked"] == 1, r.text
    assert "KEEP1" in Ledger(demo).bank_refs() and beat.get(f"/api/bank/imports/{token}").status_code == 404


# ---------------------------------------------------------------- links from the Host header

EVIL = {"Host": "evil.example"}


def test_forgot_password_never_takes_the_link_from_the_host_header(demo):
    c = Client(make_app(demo.path, smtp={"dry_run": True}))                 # no ZAEME_BASE_URL
    c.session()
    r = c.post("/api/auth/forgot", {"login": "dario"}, headers=EVIL)
    assert r.status_code == 404 and "Vorstand" in r.json()["message"]
    assert not [j for j in demo.jobs.pending() if j.kind == "password-reset"] and run_reset_jobs(demo) == []
    # on this computer (zaeme serve, the dev server) the request's own address is fine
    assert c.post("/api/auth/forgot", {"login": "dario"}).status_code == 200
    (job,) = [j for j in demo.jobs.pending() if j.kind == "password-reset"]
    assert job.payload["link"] == "http://localhost/invite/"
    (demo.jobs.queue / f"{job.id}.json").unlink()
    # with ZAEME_BASE_URL the link is always the configured address, whatever the Host says
    c = Client(make_app(demo.path, smtp={"dry_run": True}, base_url="http://verein.example.ch/"))
    c.session()
    assert c.post("/api/auth/forgot", {"login": "dario"}, headers=EVIL).status_code == 200
    assert run_reset_jobs(demo) == ["Rücksetzlink für dario"]
    (mail_job,) = [j for j in demo.jobs.pending() if j.payload.get("ref", {}).get("password_reset")]
    assert "http://verein.example.ch/invite/" in mail_job.payload["body"] and "evil" not in mail_job.payload["body"]


def test_session_says_whether_forgot_password_works(demo):
    """The SPA offers "forgot password" only where the link can be mailed: e-mail on and a
    public address (ZAEME_BASE_URL, or the request comes from this computer)."""
    assert Client(make_app(demo.path)).session().json()["password_reset"] is False            # no e-mail
    mail = Client(make_app(demo.path, smtp={"dry_run": True}))
    assert mail.session().json()["password_reset"] is True                                    # localhost
    assert mail.session(headers=EVIL).json()["password_reset"] is False                       # public, no base URL
    assert mail.post("/api/auth/forgot", {"login": "dario"}, headers=EVIL).status_code == 404
    based = Client(make_app(demo.path, smtp={"dry_run": True}, base_url="https://verein.example.ch"))
    assert based.session(headers=EVIL).json()["password_reset"] is True
    anna = Client(make_app(demo.path, smtp={"dry_run": True}))
    assert anna.login("anna").status_code == 200
    assert anna.put("/api/admin/modules", {"modules": {"mail": False}}).status_code == 200    # the board's switch
    assert anna.session().json()["password_reset"] is False


def test_local_host_check():
    from zaeme.api.deps import is_local_host
    assert all(is_local_host(h) for h in ["localhost", "LOCALHOST", "app.localhost", "127.0.0.1", "127.0.1.1", "::1", "[::1]"])
    assert not any(is_local_host(h) for h in [None, "", "evil.example", "localhost.evil.example", "10.0.0.1", "0.0.0.0"])


def test_mailed_links_need_the_public_address_and_are_checked_before_the_write(demo):
    """A logged-in member can send any Host with curl: links e-mailed to other people (circulars,
    invitations, a claim to the treasurers, group messages, meetings, assembly invitations) need ZAEME_BASE_URL too, and the request is
    refused before anything is saved; a link shown only to the person asking still works."""
    app = make_app(demo.path, smtp={"dry_run": True})
    anna, dario = Client(app), Client(app)
    assert anna.login("anna").status_code == 200 and dario.login("dario").status_code == 200
    before = demo.git("rev-list", "--count", "HEAD")
    pending = len(demo.jobs.pending())
    circular = {"subject": "GV", "body": "Am 3. März.", "statuses": ["active"], "categories": [], "group": ""}
    r = anna.post("/api/mail/circulars", circular, headers=EVIL)
    assert r.status_code == 422 and "ZAEME_BASE_URL" in r.json()["message"]
    r = anna.post("/api/members/M0004/login", {"send_mail": True}, headers=EVIL)
    assert r.status_code == 422 and "ZAEME_BASE_URL" in r.json()["message"]
    assert demo.git("rev-list", "--count", "HEAD") == before and len(demo.jobs.pending()) == pending
    key = _chor(anna)
    start = (dt.date.today() + dt.timedelta(days=40)).isoformat()
    assembly = anna.post("/api/assemblies", {"title": "GV", "start": f"{start}T19:00"}).json()["assembly"]
    before = demo.git("rev-list", "--count", "HEAD")
    claims = sorted((demo.path / "expenses").glob("*.yaml"))
    r = anna.post(f"/api/groups/{key}/messages", {"subject": "Hallo", "body": "Treffen", "email": True},
                  headers=EVIL)
    assert r.status_code == 422 and "ZAEME_BASE_URL" in r.json()["message"], r.text
    r = anna.post(f"/api/groups/{key}/meetings", {"title": "Probe", "start": "2030-12-03T19:30", "email": True},
                  headers=EVIL)
    assert r.status_code == 422 and "ZAEME_BASE_URL" in r.json()["message"], r.text
    r = anna.post(f"/api/assemblies/{assembly['id']}/invite", {"email": True}, headers=EVIL)
    assert r.status_code == 422 and "ZAEME_BASE_URL" in r.json()["message"], r.text
    r = dario.post("/api/expenses", data={"date": f"{YEAR}-03-01", "amount": "12.50", "text": "Kaffee"},
                   files={"receipt": ("q.pdf", b"%PDF-1.4 quittung", "application/pdf")}, headers=EVIL)
    assert r.status_code == 422 and "ZAEME_BASE_URL" in r.json()["message"], r.text
    assert demo.git("rev-list", "--count", "HEAD") == before and len(demo.jobs.pending()) == pending
    assert sorted((demo.path / "expenses").glob("*.yaml")) == claims
    # a link the board only sees itself keeps the request's address
    r = anna.post("/api/members/M0004/login", {"send_mail": False}, headers=EVIL)
    assert r.status_code == 200 and r.json()["invite_link"].startswith("http://evil.example/invite/")
    # with ZAEME_BASE_URL every mailed link is the configured address
    anna = Client(make_app(demo.path, smtp={"dry_run": True}, base_url="http://verein.example.ch"))
    assert anna.login("anna").status_code == 200
    assert anna.post("/api/mail/circulars", circular, headers=EVIL).status_code == 202
    bodies = [j.payload["body"] for j in demo.jobs.pending() if j.payload.get("ref", {}).get("circular")]
    assert bodies and all("http://verein.example.ch/me" in b and "evil" not in b for b in bodies)


# ---------------------------------------------------------------- an item still lent out

def test_purging_a_member_is_refused_while_they_have_an_item(client_for, demo):
    """The current loan is the only record of who holds the association's property: a former member
    past the retention period keeps their data until the item is back (module on or off)."""
    from zaeme.modules.inventory import core as I

    anna = client_for("anna")
    assert anna.post("/api/inventory/I0003/lend", {"member": "M0006"}).status_code == 200
    with demo.write("ausgetreten, Frist abgelaufen"):
        Members(demo).update("M0006", {"status": "resigned", "left": "2001-12-31"}, board=True)
    assert "M0006" in {m["id"] for m in Members(demo).purgeable()}
    name = I.get(demo, "I0003")["name"]
    for modules in ({"inventory": True}, {"inventory": False}):
        assert anna.put("/api/admin/modules", {"modules": {**modules, "invoices": True}}).status_code == 200
        assert anna.get("/api/members/M0006").json()["purgeable"] is False
        before = demo.git("rev-list", "--count", "HEAD")   # the module switch itself is a commit
        r = anna.delete("/api/members/M0006?lang=de")
        assert r.status_code == 422 and r.json()["message"] == (
            f"Fritz Ehrenmann hat noch Gegenstände des Vereins: {name} (I0003). Bitte zuerst die Rückgabe erfassen."), r.text
        assert anna.delete("/api/members/M0006?lang=fr").json()["message"].endswith("Veuillez d'abord enregistrer le retour.")
        assert Members(demo).get("M0006") and I.current_loan(I.get(demo, "I0003"))["member"] == "M0006"
        assert demo.git("rev-list", "--count", "HEAD") == before
    assert anna.put("/api/admin/modules?lang=de", {"modules": {"inventory": True, "invoices": True}}).status_code == 200
    assert anna.post("/api/inventory/I0003/return", {}).status_code == 200
    assert anna.get("/api/members/M0006").json()["purgeable"] is True
    assert anna.delete("/api/members/M0006").status_code == 200
    assert Members(demo).get("M0006") is None and I.get(demo, "I0003")["loans"] == []


# ---------------------------------------------------------------- download name from the title

def test_download_name_falls_back_to_a_cleaned_title(client_for, demo):
    """An upload named ``.pdf`` has no usable stem: the title stands in, cleaned like the uploaded name."""
    from zaeme.modules.documents import core as D

    assert D.download_name({"id": "DOK0001", "title": "Statuten / 2026"}, {"file": "v1.pdf", "name": ".pdf"}) \
        == "Statuten _ 2026.pdf"
    assert D.download_name({"id": "DOK0001", "title": 'a:b*c?"<x>|'}, {"file": "v1.pdf", "name": "....pdf"}) == "a_b_c_x.pdf"
    assert D.download_name({"id": "DOK0001", "title": "///"}, {"file": "v1.pdf", "name": ".pdf"}) == "DOK0001.pdf"
    assert D.download_name({"id": "DOK0001", "title": "X"}, {"file": "v1.pdf", "name": "Bericht: März.pdf"}) \
        == "Bericht_ März.pdf"
    anna = client_for("anna")
    r = anna.post("/api/documents", data={"title": "Statuten / 2026", "kind": "statutes"},
                  files={"file": (".pdf", b"%PDF-1.4\n% test\n", "application/pdf")})
    assert r.status_code == 201, r.text
    disposition = anna.get(f"/api/documents/{r.json()['document']['id']}/file").headers["content-disposition"]
    assert "Statuten%20_%202026.pdf" in disposition and "/" not in disposition, disposition


# ---------------------------------------------------------------- API tokens

def test_a_new_login_drops_api_tokens_left_over_under_the_same_name(client_for, demo):
    """Tokens of a login removed out of band (a crash after the commit, an edit through git) never show
    up as the next holder's own, neither in the token list nor in the personal data export."""
    from zaeme.modules.tokens import core as T

    beat, anna = client_for("beat"), client_for("anna")
    later = (dt.date.today() + dt.timedelta(days=30)).isoformat()
    r = beat.post("/api/tokens", {"name": "Alte Tabelle", "scope": ["finance.read"], "expires": later})
    assert r.status_code == 201, r.text
    secret = r.json()["secret"]
    with demo.write("Login beat entfernt"):
        Users(demo).delete("beat")                       # only the login file: the local token store keeps the entry
    assert T.Tokens(demo).of("beat")
    r = anna.post("/api/members/M0006/login", {"username": "beat", "roles": ["treasurer"], "send_mail": False})
    assert r.status_code == 200, r.text
    assert T.Tokens(demo).of("beat") == []
    invite = r.json()["invite_link"].rsplit("/", 1)[1]
    new = client_for()
    pw = "demo-passwort-1"                               # even the old holder's password brings nothing back
    assert new.post(f"/api/auth/invite/{invite}", {"password": pw, "password2": pw}).status_code == 200
    assert new.login("beat", pw).status_code == 200
    assert new.get("/api/tokens").json()["rows"] == []
    assert json.loads(new.get("/api/me/export.json").content)["api_tokens"] == []
    assert client_for().get("/api/finance/journal", headers={"Authorization": f"Bearer {secret}"}).status_code == 401


def test_a_token_is_revoked_once_even_by_two_requests_at_a_time(client_for, demo, monkeypatch):
    """The check before the write lock may see a token another request revokes meanwhile: the second
    request checks again under the lock and gives a 404, without a second event in the log."""
    from zaeme.core import events
    from zaeme.modules.tokens import core as T

    beat = client_for("beat")
    later = (dt.date.today() + dt.timedelta(days=30)).isoformat()
    r = beat.post("/api/tokens", {"name": "Tabelle", "scope": ["finance.read"], "expires": later})
    tid = r.json()["token"]["id"]
    stale = T.Tokens(demo).get(tid)
    assert beat.delete(f"/api/tokens/{tid}").status_code == 200
    head = demo.git("rev-parse", "HEAD")
    real, calls = T.Tokens.get, []

    def get(self, token_id):                             # the first read sees the token the other request just removed
        calls.append(token_id)
        return stale if len(calls) == 1 else real(self, token_id)

    monkeypatch.setattr(T.Tokens, "get", get)
    assert beat.delete(f"/api/tokens/{tid}").status_code == 404
    assert len(calls) == 2
    assert len(events.query(demo, T.EVENT_REVOKED, token=tid)) == 1
    assert demo.git("rev-parse", "HEAD") == head         # no second commit


# ---------------------------------------------------------------- groups and list addresses

@pytest.mark.parametrize("parallel", ["rename", "unlead", "delete"])
def test_group_save_reads_the_group_under_the_write_lock(client_for, demo, monkeypatch, parallel):
    """Another save lands between the request's start and its write lock: the members' save sees it
    (no lost rename), a leader removed meanwhile gets a 403, a group deleted meanwhile a 404."""
    from zaeme.api import deps
    from zaeme.modules.groups import core as G

    assert _chor(client_for("anna")) == "chor"          # members M0004, M0005, leader carla (M0003)
    real, calls = deps.Ctx.write, []

    @contextlib.contextmanager
    def write(self, message):
        if not calls:                                  # the other request commits first
            calls.append(message)
            with demo.write("parallel"):
                gs = G.Groups(demo)
                group = gs.get("chor")
                if parallel == "rename":
                    gs.update(group, name="Sommerfest", description="Neu")
                elif parallel == "unlead":
                    gs.update(group, leaders=[])
                else:
                    gs.delete(group)
        with real(self, message) as repo:
            yield repo

    monkeypatch.setattr(deps.Ctx, "write", write)
    carla = client_for("carla")                         # leads "chor": may change its members
    r = carla.put("/api/groups/chor", {"members": ["M0002", "M0003"]})
    assert calls
    saved = demo.path / "groups/chor/group.yaml"
    if parallel == "rename":
        assert r.status_code == 200, r.text
        data = demo.read_data("groups/chor/group.yaml")
        assert (data["name"], data["description"], data["members"]) == ("Sommerfest", "Neu", ["M0002", "M0003"])
    elif parallel == "unlead":
        assert r.status_code == 403
        assert "M0004" in demo.read_data("groups/chor/group.yaml")["members"]
    else:
        assert r.status_code == 404
        assert not saved.exists()                       # not brought back by the save


def test_group_update_never_brings_back_a_deleted_group(demo):   # the core function
    from zaeme.modules.groups import core as G

    gs = G.Groups(demo)
    with demo.write("Gruppe angelegt"):
        gs.create("Chor")
    stale = gs.get("chor")
    with demo.write("Gruppe gelöscht"):
        gs.delete(gs.get("chor"))
    with pytest.raises(G.GroupError, match="nicht mehr"), demo.write("Gruppe geändert"):
        gs.update(stale, members=["M0002"])
    assert not (demo.path / "groups/chor").exists() and gs.get("chor") is None


def test_list_address_with_two_dots_in_a_row_is_refused(demo):
    from zaeme.modules.groups import core as G

    gs = G.Groups(demo)
    with demo.write("Gruppe angelegt"):
        gs.create("Chor")
    for bad in ("a..b", "chor..bern"):
        with pytest.raises(G.GroupError, match="Verteileradresse"), demo.write("x"):
            gs.update(gs.get("chor"), list_address=bad)
    with demo.write("Verteiler"):
        assert gs.update(gs.get("chor"), list_address="chor.bern-2_x").list_address == "chor.bern-2_x"


# ---------------------------------------------------------------- provider files

def test_provider_files_are_for_the_workers_user_only(tmp_path):
    import os
    import stat
    from zaeme.core import provider as P

    old = os.umask(0o002)                       # a lax umask must not leak contact data
    try:
        out = tmp_path / "out"
        state = {"groups": [], "accounts": [],
                 "address_books": [{"key": "alle", "name": "Alle", "vcf": "BEGIN:VCARD\r\nEND:VCARD\r\n"}],
                 "calendars": [{"key": "chor", "name": "Chor", "ics": "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n"}]}
        P.FilesProvider(out).sync(state)
        P.FilesProvider(out).sync(state)        # again over the existing files
    finally:
        os.umask(old)
    mode = lambda p: stat.S_IMODE(p.stat().st_mode)
    for folder in (out, out / "address-books", out / "calendars"):
        assert mode(folder) == 0o700, folder
    files = [out / "state.json", out / "address-books" / "alle.vcf", out / "calendars" / "chor.ics"]
    for f in files:
        assert mode(f) == 0o600, f
    assert (out / "address-books" / "alle.vcf").read_bytes() == b"BEGIN:VCARD\r\nEND:VCARD\r\n"   # CRLF kept
    assert not [p for p in out.rglob("*") if p.name.endswith(".tmp")]


def test_two_provider_writes_of_one_file_at_a_time_do_not_collide(tmp_path):
    from zaeme.core import provider as P

    target, errors = tmp_path / "state.json", []

    def write(n):
        try:
            for i in range(100):
                P._atomic(target, f"{n}-{i}\n")
        except Exception as exc:                # before: FileNotFoundError / SameFileError
            errors.append(exc)

    threads = [threading.Thread(target=write, args=(n,)) for n in range(4)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert not errors
    assert target.read_text().endswith("-99\n")
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]


# ---------------------------------------------------------------- DAV connection and sync

def test_the_dav_pages_second_factor_is_throttled_even_with_the_right_password(demo):
    from fakedav import FakeDav
    from test_dav import KEY, body
    from zaeme.core.totp import Totp, code_at

    app = make_app(demo.path, secret_key=KEY, dav={"allow_private": True})
    anna = Client(app)
    assert anna.login("anna").status_code == 200
    t = Totp(demo)
    secret = t.start("anna")
    t.enable("anna", secret, 0)
    now = lambda: code_at(secret, int(time.time() // 30))
    with FakeDav() as srv:
        assert anna.put("/api/address-books/server", body(srv, code=now())).status_code == 200
        wrong = lambda: "000000" if now() != "000000" else "111111"
        for __ in range(8):                      # the right password each time: it used to reset the counter
            r = anna.put("/api/address-books/server", body(srv, code=wrong()))
            assert r.status_code == 422 and "Code" in r.json()["message"]
        assert anna.put("/api/address-books/server", body(srv, code=wrong())).status_code == 429
        assert anna.put("/api/address-books/server", body(srv, code=now())).status_code == 429   # blocked for a while
        r = anna.post("/api/address-books/server/remove", {"current_password": "demo-passwort-1", "code": now()})
        assert r.status_code == 429 and (demo.local / "dav.json").exists()
    # the password itself is not blocked by the wrong codes (its own counter)
    assert anna.post("/api/me/password", {"old": "demo-passwort-1", "new": "x", "new2": "y"}).status_code == 422


def test_the_dav_remove_route_counts_wrong_codes_too(demo):
    from fakedav import FakeDav
    from test_dav import KEY, body
    from zaeme.core.totp import Totp, code_at

    app = make_app(demo.path, secret_key=KEY, dav={"allow_private": True})
    anna = Client(app)
    assert anna.login("anna").status_code == 200
    with FakeDav() as srv:
        assert anna.put("/api/address-books/server", body(srv)).status_code == 200
    t = Totp(demo)
    secret = t.start("anna")
    t.enable("anna", secret, 0)
    valid = code_at(secret, int(time.time() // 30))
    bad = {"current_password": "demo-passwort-1", "code": "000000" if valid != "000000" else "111111"}
    assert [anna.post("/api/address-books/server/remove", bad).status_code for __ in range(9)] == [422] * 8 + [429]
    assert (demo.local / "dav.json").exists()


def test_two_groups_can_not_share_one_collection(demo):
    from fakedav import BOOK_HOME, FakeDav
    from test_dav import chor, cfg, connect, sync
    from zaeme.core import dav, provider
    from zaeme.modules.addressbooks import core as A

    key = chor(demo)
    config = cfg(demo)
    with FakeDav() as srv:
        shared = srv.add_collection(BOOK_HOME + "shared/", "addressbook", "Alle")
        connect(demo, config, srv, auto_create=False)
        dav.run_check(demo, config)
        with pytest.raises(dav.DavSettingsError, match="dieselbe Sammlung"):
            dav.set_mapping(demo, config, {"addressbook": {A.DIRECTORY: shared, key: shared}})
        dav.set_mapping(demo, config, {"addressbook": {A.DIRECTORY: shared, key: ""}})   # one of them is fine
        dav.set_mapping(demo, config, {"addressbook": {A.DIRECTORY: dav.NEW, key: dav.NEW}})   # own new ones too
        # a mapping saved before the check: the first group keeps the collection, the second is an error
        dav._remember(demo, "addressbook", A.DIRECTORY, shared)
        dav._remember(demo, "addressbook", key, shared)
        with pytest.raises(provider.ProviderError, match="schon einer anderen Gruppe"):
            sync(demo, config)
        first, puts = srv.items(BOOK_HOME + "shared/"), len(srv.requests("PUT"))
        assert first
        for __ in range(2):
            provider.forget(demo)
            with pytest.raises(provider.ProviderError, match="schon einer anderen Gruppe"):
                sync(demo, config)
        assert not srv.requests("DELETE")                 # before: 4 cards deleted and made again on every pass
        assert srv.items(BOOK_HOME + "shared/") == first and len(srv.requests("PUT")) == puts


@pytest.mark.parametrize("server, chosen", [("https://dav.example.ch:443/dav/", "https://dav.example.ch/dav/cal/g/"),
                                            ("https://dav.example.ch/dav/", "https://dav.example.ch:443/dav/cal/g/")])
def test_the_default_port_written_out_or_not_is_the_same_server(demo, server, chosen):
    from test_dav import KEY
    from zaeme.config import Config
    from zaeme.core import dav

    config = Config(data_dir=demo.path, secret_key=KEY)
    for auto_create in (False, True):
        dav.save(demo, config, server, "", "verein", "geheim", auto_create=auto_create)
        dav._remember(demo, "calendar", "chor", chosen)
        assert dav.target(demo, dav.load(demo, config), "calendar", "chor") == chosen   # before: "" or a new one
    dav._remember(demo, "calendar", "chor", "https://dav.example.ch:8443/dav/cal/g/")   # another port is another server
    assert dav.target(demo, dav.load(demo, config), "calendar", "chor") == dav.NEW


# ---------------------------------------------------------------- events

@pytest.mark.parametrize("case", ["guest", "member"])
def test_fewer_people_mail_the_sign_ups_that_move_up(demo, monkeypatch, case):
    """A member lowers the people of their own sign-up: whoever moves up from the waiting list gets
    the "promoted" mail, a guest (case A) or the member themselves (case B)."""
    from test_events import _event, _public
    from zaeme.modules.events import api as events_api
    from zaeme.modules.events import core as E

    monkeypatch.setattr(events_api, "MIN_SECONDS", 0)
    app = make_app(demo.path, smtp={"dry_run": True})
    anna, anon = Client(app), Client(app)
    anna.login("anna")
    ev = _event(anna, places=5)
    url = f"/api/events/{ev['id']}/signup"
    if case == "guest":
        assert anna.post(url, {"people": 4}).json()["event"]["my_signup"]["status"] == "confirmed"
        assert _public(anon, ev["id"], people=2).json()["status"] == "waiting"
    else:
        assert _public(anon, ev["id"], people=4).json()["status"] == "confirmed"
        assert anna.post(url, {"people": 3}).json()["event"]["my_signup"]["status"] == "waiting"
    before = {j.id for j in demo.jobs.pending()}
    r = anna.post(url, {"people": 2 if case == "guest" else 1})
    assert r.status_code == 200, r.text
    mails = [j.payload for j in demo.jobs.pending() if j.kind == "mail" and j.id not in before]
    assert [m["ref"]["mail"] for m in mails] == ["event-promoted"]          # before: none
    assert "einen Platz" in mails[0]["subject"] and mails[0]["attach"]["type"] == "event-ics"
    if case == "guest":
        assert mails[0]["to"] == "hans@example.org" and r.json()["message"] == "Gespeichert."
        assert [s["status"] for s in E.signups(demo, ev["id"])] == ["confirmed", "confirmed"]
    else:
        assert mails[0]["to"] == "anna@example.ch" and mails[0]["member"] == "M0001"
        assert r.json()["event"]["my_signup"]["status"] == "confirmed" and "bestätigt" in r.json()["message"]
    before = {j.id for j in demo.jobs.pending()}
    assert anna.post(url, {"people": 1, "note": "allein"}).json()["message"] == "Gespeichert."
    assert not [j for j in demo.jobs.pending() if j.id not in before]       # nobody moved: no mail


@pytest.mark.parametrize("route", ["delete", "update", "cancel", "remove"])
@pytest.mark.parametrize("parallel", ["delete", "unlead"])
def test_event_changes_check_the_event_under_the_write_lock(client_for, demo, monkeypatch, parallel, route):
    """Another request lands between the request's checks and its write lock: an event deleted
    meanwhile is a 404 (before: a 500 from the second delete), a leader removed meanwhile gets a 403."""
    from test_events import _event
    from zaeme.api import deps
    from zaeme.modules.events import core as E
    from zaeme.modules.groups import core as G

    anna = client_for("anna")
    assert _chor(anna) == "chor"                        # leader carla (M0003)
    ev = _event(anna, group="chor")
    signup = anna.post(f"/api/events/{ev['id']}/signup", {"people": 1}).json()["event"]["my_signup"]["id"]
    real, calls = deps.Ctx.write, []

    @contextlib.contextmanager
    def write(self, message):
        if not calls:                                  # the other request commits first
            calls.append(message)
            with demo.write("parallel"):
                if parallel == "delete":
                    E.delete(demo, E.get(demo, ev["id"]))
                else:
                    gs = G.Groups(demo)
                    gs.update(gs.get("chor"), leaders=[])
        with real(self, message) as repo:
            yield repo

    monkeypatch.setattr(deps.Ctx, "write", write)
    carla, url = client_for("carla"), f"/api/events/{ev['id']}"
    head = demo.git("rev-parse", "HEAD")
    r = {"delete": lambda: carla.delete(url), "update": lambda: carla.put(url, {"title": "Neu"}),
         "cancel": lambda: carla.post(f"{url}/cancel", {"email": False}),
         "remove": lambda: carla.delete(f"{url}/signups/{signup}")}[route]()
    assert calls
    assert r.status_code == (404 if parallel == "delete" else 403), r.text
    assert demo.history(1)[0]["subject"].startswith("parallel")           # nothing committed after it
    assert demo.git("rev-parse", "HEAD^") == head
    if parallel == "unlead":                                               # the event is as it was
        saved = E.get(demo, ev["id"])
        assert (saved["title"], saved["status"]) == ("Sommerfest", "planned")
        assert [s["id"] for s in E.signups(demo, ev["id"])] == [signup]


# ---------------------------------------------------------------- switching off two-factor

def test_switching_off_two_factor_needs_a_code_not_only_the_password(client_for, demo):
    """A stolen session plus the password must not switch the second factor off (and with it the
    code check of the DAV and OIDC pages and of the login)."""
    from zaeme.core import totp as T
    from zaeme.core.totp import Totp

    beat, anna = client_for("beat"), client_for("anna")
    secret = Totp(demo).start("beat")
    codes = Totp(demo).enable("beat", secret, int(time.time() // T.PERIOD))
    now = lambda: T.code_at(secret, int(time.time() // T.PERIOD))
    wrong = lambda: "000000" if now() != "000000" else "111111"
    pw = "demo-passwort-1"
    r = beat.post("/api/me/totp/disable", {"password": pw})
    assert r.status_code == 422 and "Code" in r.json()["message"] and Totp(demo).enabled("beat")
    for __ in range(7):                                          # 8 wrong codes in all, the right password each time
        assert beat.post("/api/me/totp/disable", {"password": pw, "code": wrong()}).status_code == 422
    assert beat.post("/api/me/totp/disable", {"password": pw, "code": codes[0]}).status_code == 429
    assert Totp(demo).enabled("beat") and Totp(demo).recovery_left("beat") == 8   # nothing used while blocked
    assert not any("totp-disabled" in f.read_text() for f in (demo.path / "log").glob("*.jsonl"))

    # an administrator can't get around it with the reset meant for others
    _totp_on(demo, "anna")
    r = anna.post("/api/admin/users/anna/totp/reset")
    assert r.status_code == 422 and "Passwort ändern" in r.json()["message"] and Totp(demo).enabled("anna")
    assert anna.post("/api/admin/users/beat/totp/reset").status_code == 200   # someone else's: lost phone
    assert not Totp(demo).enabled("beat")


def test_switching_off_two_factor_with_a_recovery_code(client_for, demo):
    from zaeme.core import totp as T
    from zaeme.core.totp import Totp

    dario = client_for("dario")
    secret = Totp(demo).start("dario")
    codes = Totp(demo).enable("dario", secret, int(time.time() // T.PERIOD))
    r = dario.post("/api/me/totp/disable", {"password": "falsch-falsch-1", "code": codes[0]})
    assert r.status_code == 422 and Totp(demo).enabled("dario")
    assert Totp(demo).recovery_left("dario") == 8                # the password first: no code spent on a wrong one
    r = dario.post("/api/me/totp/disable", {"password": "demo-passwort-1", "code": codes[0]})
    assert r.status_code == 200, r.text
    assert not Totp(demo).enabled("dario")
    assert "totp_required" not in Client(make_app(demo.path)).login("dario").json()


# ---------------------------------------------------------------- settings writes under the lock

def _form(c):
    """The settings page's form as the SPA sends it back."""
    return {k: v for k, v in c.get("/api/admin/settings").json().items() if k not in ("languages", "qr_problem", "majorities")}


def _meanwhile(repo):
    """What other writers save in settings.yaml while the board has the form open: the year-end close,
    a bank account remembered by an import, a module switched on in another tab."""
    with repo.write("parallel"):
        cfg = repo.settings
        cfg["closed_through"] = f"{YEAR - 1}-12-31"
        cfg["bank_accounts"] = {**(cfg.get("bank_accounts") or {}), "CH4431999123000889012": "Assets:1020-Bank"}
        cfg["modules"] = {**cfg["modules"], "applications": True}
        repo.save_settings(cfg)


def _kept(demo):
    cfg = demo.settings
    assert cfg["closed_through"] == f"{YEAR - 1}-12-31"
    assert cfg["bank_accounts"]["CH4431999123000889012"] == "Assets:1020-Bank"
    assert cfg["modules"]["applications"] is True


@pytest.mark.parametrize("route", ["settings", "modules"])
def test_settings_pages_keep_what_another_writer_saved_meanwhile(client_for, demo, monkeypatch, route):
    """Another commit lands between the request's start and its write lock: the save reads the file
    under the lock, so the closed fiscal year, the bank account and the module stay."""
    from zaeme.api import deps

    anna = client_for("anna")
    form = _form(anna)
    assert demo.settings.get("closed_through") is None and demo.settings["modules"]["applications"] is False
    real, calls = deps.Ctx.write, []

    @contextlib.contextmanager
    def write(self, message):
        if not calls:                                  # the other request commits first
            calls.append(message)
            _meanwhile(demo)
        with real(self, message) as repo:
            yield repo

    monkeypatch.setattr(deps.Ctx, "write", write)
    if route == "settings":
        r = anna.put("/api/admin/settings", {**form, "city": "Olten"})
    else:
        r = anna.put("/api/admin/modules", {"modules": {"inventory": False}})
    assert calls and r.status_code == 200, r.text
    _kept(demo)
    if route == "settings":
        assert demo.settings["city"] == "Olten"
    else:
        assert demo.settings["modules"]["inventory"] is False
        assert r.json()["modules"] and demo.history(1)[0]["subject"] == "Module geändert: -inventory [anna]"


@pytest.mark.parametrize("route", ["settings", "modules"])
def test_settings_save_waits_for_a_write_in_progress_and_reads_after_it(client_for, demo, monkeypatch, route):
    """The verifier's reproduction with real threads: the year-end close holds the write lock while the
    board saves the settings; the save waits for it and then keeps closed_through."""
    from zaeme.core import repo as repo_mod

    anna = client_for("anna")
    form = _form(anna)
    real, waiting, result = repo_mod.DataRepo.write, threading.Event(), {}

    @contextlib.contextmanager
    def write(self, *args, **kwargs):
        if threading.current_thread() is not threading.main_thread():
            waiting.set()                              # the request is about to wait for the lock
        with real(self, *args, **kwargs) as repo:
            yield repo

    monkeypatch.setattr(repo_mod.DataRepo, "write", write)

    def save():
        if route == "settings":
            result["r"] = anna.put("/api/admin/settings", {**form, "city": "Olten"})
        else:
            result["r"] = anna.put("/api/admin/modules", {"modules": {"inventory": False}})

    with demo.write("Geschäftsjahresabschluss (simuliert)"):
        t = threading.Thread(target=save)
        t.start()
        assert waiting.wait(10)
        cfg = demo.settings
        cfg["closed_through"] = f"{YEAR - 1}-12-31"
        demo.save_settings(cfg)
    t.join(30)
    assert not t.is_alive() and result["r"].status_code == 200, result["r"].text
    assert demo.settings["closed_through"] == f"{YEAR - 1}-12-31"
    assert demo.settings["city" if route == "settings" else "modules"] == (
        "Olten" if route == "settings" else {**demo.settings["modules"], "inventory": False})
    diff = demo.git("show", "-U0", "--format=", "HEAD", "--", "settings.yaml").splitlines()
    assert not [ln for ln in diff if ln[:1] in "+-" and "closed_through" in ln]   # the save did not touch it


def test_modules_page_keeps_the_sign_in_the_hosting_service_set_up_meanwhile(demo, monkeypatch):
    """``PUT /api/instance/oidc`` switches the module on while the board's request runs: the board's
    save neither switches it off again from its stale copy, nor gets around the managed check."""
    from fakeoidc import CLIENT_ID, ISSUER, SECRET, Provider
    from zaeme.api import deps
    from zaeme.api.routes import instance
    from zaeme.modules.oidc import core as O
    from zaeme.testing import make_app as testing_app

    Provider().install(monkeypatch)
    with demo.write("Modul aus: oidc"):
        demo.save_settings({**demo.settings, "modules": {**demo.settings["modules"], "oidc": False}})
    app = testing_app(demo.path, secret_key="instance-key-for-tests", provision_token="tok")
    anna = Client(app)
    anna.login("anna")
    real, calls = deps.Ctx.write, []

    @contextlib.contextmanager
    def write(self, message):
        if not calls:
            calls.append(message)
            instance._set_oidc(demo, app.state.config, instance.OidcClientIn(
                issuer=ISSUER, client_id=CLIENT_ID, client_secret=SECRET))
        with real(self, message) as repo:
            yield repo

    monkeypatch.setattr(deps.Ctx, "write", write)
    r = anna.put("/api/admin/modules", {"modules": {"inventory": False}})
    assert calls and r.status_code == 200, r.text
    assert demo.settings["modules"]["oidc"] is True and demo.settings["modules"]["inventory"] is False
    assert O.managed(demo, app.state.config) == "hosting"

    calls.clear()
    with demo.write("Modul aus: oidc"):                 # once more, now asking to switch it off
        O.remove(demo)
        demo.save_settings({**demo.settings, "modules": {**demo.settings["modules"], "oidc": False}})
    head = demo.head()
    r = anna.put("/api/admin/modules", {"modules": {"oidc": False, "inventory": True}})
    assert calls and r.status_code == 422 and "nicht ausschalten" in r.json()["message"]
    assert demo.settings["modules"]["oidc"] is True and demo.settings["modules"]["inventory"] is False
    assert demo.git("rev-parse", "HEAD^").strip() == head   # only the hosting service's commit


@pytest.mark.parametrize("page", ["oidc", "dav"])
def test_board_sign_in_and_server_pages_check_managed_under_the_lock(demo, monkeypatch, page):
    """The hosting service sets the client or the server up between the board's check and its
    write: the board's save is refused instead of overwriting the managed one."""
    from fakedav import PASSWORD, USER, FakeDav
    from fakeoidc import CLIENT_ID, ISSUER, SECRET, Provider
    from zaeme.api import deps
    from zaeme.api.routes import instance
    from zaeme.core import dav
    from zaeme.modules.oidc import core as O
    from zaeme.testing import make_app as testing_app

    Provider().install(monkeypatch)
    srv = FakeDav().__enter__()
    try:
        app = testing_app(demo.path, secret_key="instance-key-for-tests", provision_token="tok",
                          dav={"allow_private": True})
        anna = Client(app)
        anna.login("anna")
        real, calls = deps.Ctx.write, []

        @contextlib.contextmanager
        def write(self, message):
            if not calls:
                calls.append(message)
                if page == "oidc":
                    instance._set_oidc(demo, app.state.config, instance.OidcClientIn(
                        issuer=ISSUER, client_id=CLIENT_ID, client_secret=SECRET))
                else:
                    instance._set_dav(demo, app.state.config, instance.DavAccount(
                        url=srv.url, username=USER, password=PASSWORD))
            with real(self, message) as repo:
                yield repo

        monkeypatch.setattr(deps.Ctx, "write", write)
        head = demo.head()
        if page == "oidc":
            r = anna.put("/api/oidc/settings", {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": "other",
                                                "current_password": "demo-passwort-1"})
        else:
            r = anna.put("/api/address-books/server", {"url": srv.url, "username": USER, "password": "other",
                                                       "current_password": "demo-passwort-1"})
        assert calls and r.status_code == 422 and "Hosting-Dienst" in r.json()["message"], r.text
        assert demo.git("rev-parse", "HEAD^").strip() == head   # only the hosting service's commit
        if page == "oidc":
            c = O.load(demo, app.state.config)
            assert (c.managed, c.client_secret) == ("hosting", SECRET)
        else:
            c = dav.load(demo, app.state.config)
            assert (c.managed, c.password) == ("hosting", PASSWORD)
    finally:
        srv.__exit__(None, None, None)


# ---------------------------------------------------------------- damaged files and the CLI

def test_a_damaged_failed_job_file_does_not_break_the_admin_pages(client_for, demo):
    from zaeme.core.jobs import MAX_ATTEMPTS

    demo.jobs.enqueue("mail", {"to": "a@example.ch"})
    job = demo.jobs.claim()
    for __ in range(MAX_ATTEMPTS):
        demo.jobs.fail(job, "kaputt")
        job = demo.jobs.claim(now=time.time() + 100_000) or job
    failed = demo.jobs.failed_dir
    (failed / "9999999999999-mail-deadbeef.json").write_text("{trunc", encoding="utf-8")
    (failed / "9999999999998-mail-cafebabe.json").write_text('{"payload": {}}', encoding="utf-8")   # no id, kind
    (failed / "9999999999997-mail-0badf00d.json").write_text("[1, 2]", encoding="utf-8")
    assert [j.id for j in demo.jobs.failed()] == [job.id]
    assert len(demo.jobs.failed(limit=1)) == 1         # the damaged ones don't use up the limit
    anna = client_for("anna")
    for path in ("/api/admin/data", "/api/admin/mail"):
        r = anna.get(path)
        assert r.status_code == 200, (path, r.text)
    # the queue skips such files too (valid JSON of another shape was a KeyError before)
    for p in demo.jobs.queue.iterdir():
        p.unlink()
    (demo.jobs.queue / "0000000000001-mail-0badf00d.json").write_text('{"payload": {}}', encoding="utf-8")
    assert demo.jobs.claim(now=time.time() + 100_000) is None and demo.jobs.pending() == []


def test_a_damaged_push_status_counts_as_a_failed_push(client_for, demo):
    (demo.local / "push.json").write_text('{"at": "2026', encoding="utf-8")
    assert "push.json" in demo.last_push_error
    r = client_for("anna").get("/api/admin/data")
    assert r.status_code == 200 and "push.json" in r.json()["push_error"]
    (demo.local / "push.json").write_text('{"at": "2026-11-26T10:00:00", "error": null}', encoding="utf-8")
    assert demo.last_push_error is None


def test_mail_delivery_notes_cut_short_do_not_hold_back_the_others(demo):
    from email.message import EmailMessage

    from zaeme.core import events
    from zaeme.modules.mail import core as mail

    def note(subject):
        msg = EmailMessage()
        msg["Message-ID"] = f"<{subject}@example.ch>"
        mail.note_sent(demo, {"member": "M0004", "subject": subject}, msg)

    note("Eins")
    sent = demo.local / mail.SENT_FILE
    with sent.open("a", encoding="utf-8") as f:
        f.write('{"ts": "2026-11-26T10:00:00+01:00", "member": "M00')     # a kill while writing
    note("Zwei")                                                           # on a line of its own
    assert mail.commit_sent(demo) == 2
    subjects = [e["subject"] for e in events.query(demo, "mail")]
    assert "Eins" in subjects and "Zwei" in subjects
    kept = (demo.local / mail.UNREADABLE_FILE).read_text(encoding="utf-8")
    assert kept.count("\n") == 1 and '"member": "M00' in kept
    assert not sent.exists() and not sent.with_suffix(".committing").exists()
    assert mail.commit_sent(demo) == 0


def _allow_fixture_module(monkeypatch):
    from test_external_modules import FIXTURE
    from zaeme.core import modules as M

    monkeypatch.setenv("ZAEME_MODULES__EXTERNAL", "fixture")
    monkeypatch.setattr(M, "installed", lambda: [FIXTURE])


def test_cli_migrate_converts_the_records_of_allowed_external_modules(demo, monkeypatch, capsys):
    from zaeme.cli import main as cli_main
    from zaeme.core import modules as M

    _allow_fixture_module(monkeypatch)
    (demo.path / "fixture").mkdir()
    (demo.path / "fixture" / "A001.json").write_text('{"name": "Alt"}', encoding="utf-8")
    demo.git("add", "fixture")
    demo.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-q", "-m", "Alte Datei")
    M.activate(None, entry_points=())                  # the CLI starts with the built-ins only
    assert cli_main(["migrate", str(demo.path), "--dry-run"]) == 0
    assert "fixture/A001.json" in capsys.readouterr().out
    assert cli_main(["migrate", str(demo.path)]) == 0
    assert "1 JSON-Dateien in YAML umgewandelt" in capsys.readouterr().out
    assert not (demo.path / "fixture" / "A001.json").exists()
    assert demo.read_data("fixture", "A001.yaml") == {"name": "Alt"}
    assert not demo.git("status", "--porcelain")


def test_cli_init_accepts_an_allowed_external_module(tmp_path, monkeypatch, capsys):
    from zaeme.cli import main as cli_main
    from zaeme.core import modules as M
    from zaeme.core.repo import DataRepo

    M.activate(None, entry_points=())
    assert cli_main(["init", str(tmp_path / "nein"), "--name", "V", "--first", "A", "--last", "B", "--email", "",
                     "--username", "admin", "--password", "ein-langes-passwort", "--modules", "invoices,fixture"]) == 1
    _allow_fixture_module(monkeypatch)
    assert cli_main(["init", str(tmp_path / "ja"), "--name", "V", "--first", "A", "--last", "B", "--email", "",
                     "--username", "admin", "--password", "ein-langes-passwort", "--modules", "invoices,fixture"]) == 0
    assert M.enabled(DataRepo(tmp_path / "ja").settings) >= {"invoices", "fixture"}
