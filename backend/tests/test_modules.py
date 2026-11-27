"""Optional modules: switching on and off, what disappears, what stays."""

import pytest

from conftest import Client, make_app, run_reset_jobs
from zaeme.cli import main as cli_main
from zaeme.config import Config
from zaeme.core import modules as M
from zaeme.core.repo import DataRepo
from zaeme.core.setup import create_association


def switch(client, **on):
    return client.put("/api/admin/modules", {"modules": on})


# ---------------------------------------------------------------- registry

def test_settings_from_before_modules_keep_everything_on():
    # but a new way in (API tokens, public events), payroll and TWINT wait for the board to switch them on
    assert M.enabled({}) == set(M.MODULES) - {"applications", "tokens", "events", "employment", "oidc", "twint"}
    assert "applications" in M.enabled({"applications_open": True})


def test_explicit_choice_and_requirements():
    assert M.enabled({"modules": {"invoices": True, "groups": False}}) == {"invoices"}
    # a module without what it needs is off, even if somebody edited settings.yaml by hand
    assert M.enabled({"modules": {"reminders": True}}) == set()
    assert M.enabled({"modules": {"nonsense": True, "bank": True}}) == {"bank"}


def test_mail_needs_smtp_on_the_instance(tmp_path):
    chosen = {"modules": {"mail": True}}
    assert "mail" not in M.enabled(chosen, Config(data_dir=tmp_path))
    assert "mail" in M.enabled(chosen, Config(data_dir=tmp_path, smtp={"dry_run": True}))
    (mail,) = [m for m in M.describe(chosen, Config(data_dir=tmp_path)) if m["key"] == "mail"]
    assert mail["chosen"] and not mail["enabled"] and not mail["available"] and "SMTP" in mail["unavailable_reason"]


def test_parse_cli_spec():
    assert M.parse("all") == {k: True for k in M.MODULES}
    assert M.parse("none") == {k: False for k in M.MODULES}
    assert M.parse("invoices, groups")["groups"] is True
    with pytest.raises(ValueError, match="Unbekanntes Modul"):
        M.parse("invoices,chess")
    with pytest.raises(ValueError, match="Mahnwesen braucht Mitgliederbeiträge"):
        M.parse("reminders")


def test_new_associations_start_small(tmp_path):
    repo, *__ = create_association(tmp_path / "v", name="Jassclub", first_name="A", last_name="B")
    assert M.enabled(repo.settings) == {"invoices"}
    assert cli_main(["init", str(tmp_path / "w"), "--first", "A", "--last", "B", "--email", "", "--username", "admin", "--password",
                     "ein-langes-passwort-1", "--modules", "invoices,groups"]) == 0
    assert M.enabled(DataRepo(tmp_path / "w").settings) == {"invoices", "groups"}


def test_provisioning_can_choose_modules(tmp_path):
    c = Client(make_app(tmp_path / "p", provision_token="tok"))
    body = {"name": "Chor", "first_name": "I", "last_name": "A", "modules": ["groups"]}
    r = c.c.post("/api/instance/provision", json=body, headers={"Authorization": "Bearer tok"})
    assert r.status_code == 201, r.text
    assert M.enabled(DataRepo(tmp_path / "p").settings) == {"groups"}


# ---------------------------------------------------------------- API

def test_only_admins_switch_modules_with_csrf(client_for):
    assert switch(client_for("beat"), groups=False).status_code == 403
    anna = client_for("anna")
    assert anna.c.put("/api/admin/modules", json={"modules": {"groups": False}}).status_code == 403  # no CSRF header
    mods = {m["key"]: m for m in anna.get("/api/admin/modules").json()["modules"]}
    assert mods["groups"]["enabled"] and not mods["applications"]["enabled"]
    assert mods["reminders"]["requires"][0]["key"] == "invoices"


def test_switching_off_groups_hides_everything_and_keeps_the_data(client_for, demo):
    anna = client_for("anna")
    assert anna.post("/api/groups", {"name": "Chor"}).status_code == 201
    feed_url = anna.post("/api/meetings/feed").json()["url"]
    assert client_for().get(feed_url).status_code == 200
    r = switch(anna, groups=False)            # the address books need the groups
    assert r.status_code == 422 and "Gruppen" in r.json()["message"]
    r = switch(anna, groups=False, addressbooks=False, events=False)
    assert r.status_code == 200, r.text
    assert demo.history()[0]["subject"].startswith("Module geändert: -addressbooks -events -groups")

    s = anna.get("/api/session").json()
    assert "groups" not in s["modules"] and "groups.manage" not in s["user"]["permissions"]
    assert all(p["key"] != "groups.manage" for p in anna.get("/api/meta").json()["permissions"])
    for url in ("/api/groups", "/api/groups/chor", "/api/meetings"):
        assert anna.get(url).status_code == 404, url
    assert anna.post("/api/groups", {"name": "Neu"}).status_code == 404
    assert client_for().get(feed_url).status_code == 404

    # the right of access (Art. 25 DSG) still covers the data of a switched-off module
    export = anna.get("/api/me/export.json")
    assert export.status_code == 200 and "groups" in export.json()
    assert (demo.path / "groups" / "chor").is_dir()

    assert switch(anna, groups=True).status_code == 200
    assert anna.get("/api/groups/chor").status_code == 200


def test_dependencies_are_checked_not_cascaded(client_for):
    anna = client_for("anna")
    r = switch(anna, invoices=False)
    assert r.status_code == 422 and "Haushalte" in r.json()["message"]
    r = switch(anna, invoices=False, households=False)
    assert r.status_code == 422 and "Mahnwesen" in r.json()["message"]
    assert switch(anna, reminders=False, invoices=False, households=False).status_code == 200
    r = switch(anna, reminders=True)
    assert r.status_code == 422 and "Mitgliederbeiträge" in r.json()["message"]
    assert switch(anna, chess=True).status_code == 422


def test_invoices_off_hides_invoices_but_bookings_stay(client_for):
    anna, beat, dario = client_for("anna"), client_for("beat"), client_for("dario")
    journal_before = beat.get("/api/finance/journal").json()
    assert dario.get("/api/dashboard").json()["my_invoices"]
    assert switch(anna, reminders=False, invoices=False, households=False, bank=False).status_code == 200
    for url in ("/api/invoices", "/api/reminders", "/api/bank/imports"):
        assert beat.get(url).status_code == 404, url
    assert beat.post("/api/members/M0004/invoices", {"amount": "10.00"}).status_code == 404
    assert dario.get("/api/dashboard").json()["my_invoices"] == []
    # bookings made by the module are ledger entries: they stay in the books (Art. 957a OR)
    assert beat.get("/api/finance/journal").json() == journal_before
    assert beat.get("/api/finance/reports").status_code == 200


def test_switching_twice_is_one_commit(client_for, demo):
    anna = client_for("anna")
    switch(anna, bank=False)
    count = demo.git("rev-list", "--count", "HEAD")
    assert switch(anna, bank=False).json()["message"] == "Keine Änderung."
    assert demo.git("rev-list", "--count", "HEAD") == count


def test_mail_module_off_means_no_mail_even_with_smtp(demo):
    anna = Client(make_app(demo.path, smtp={"dry_run": True}))
    anna.login("anna")
    assert anna.get("/api/meta").json()["mail"] is True
    assert switch(anna, mail=False).status_code == 200
    assert anna.get("/api/meta").json()["mail"] is False
    r = anna.post("/api/admin/mail/test", {"to": "x@example.ch"})
    assert r.status_code == 422 and "ausgeschaltet" in r.json()["message"]
    assert not [j for j in demo.jobs.pending() if j.kind == "mail"]


# ---------------------------------------------------------------- forgot password (needs the mail module)

def test_forgot_password_mails_a_short_link_and_reveals_nothing(demo):
    import datetime as dt

    from zaeme.core.auth import Users

    c = Client(make_app(demo.path, smtp={"dry_run": True}))
    before = demo.git("rev-list", "--count", "HEAD")
    known = c.post("/api/auth/forgot", {"login": "dario@example.ch"})
    unknown = c.post("/api/auth/forgot", {"login": "niemand@example.ch"})
    assert known.status_code == unknown.status_code == 200 and known.json() == unknown.json()
    assert demo.git("rev-list", "--count", "HEAD") == before                 # the request itself commits nothing: the worker makes the link
    assert run_reset_jobs(demo) == ["Rücksetzlink für dario", "nothing to do"]
    assert int(demo.git("rev-list", "--count", "HEAD")) == int(before) + 1   # only the real one
    (job,) = [j for j in demo.jobs.pending() if j.payload.get("ref", {}).get("password_reset")]
    link = next(w for w in job.payload["body"].split() if "/invite/" in w)
    token = link.rsplit("/", 1)[-1]
    assert c.get(f"/api/auth/invite/{token}").json() == {"username": "dario"}
    expires = dt.datetime.fromisoformat(Users(demo).get("dario")["reset"]["expires"])
    assert expires - dt.datetime.now() <= dt.timedelta(hours=2, minutes=1)
    # the old password still works until the new one is set
    assert Client(make_app(demo.path)).login("dario").status_code == 200
    r = c.post(f"/api/auth/invite/{token}", {"password": "ein-neues-passwort-9", "password2": "ein-neues-passwort-9"})
    assert r.status_code == 200
    assert Client(make_app(demo.path)).login("dario", "ein-neues-passwort-9").status_code == 200


def test_forgot_password_is_rate_limited_and_needs_mail(demo, client_for):
    assert client_for().post("/api/auth/forgot", {"login": "dario"}).status_code == 404   # no SMTP here
    c = Client(make_app(demo.path, smtp={"dry_run": True}))
    codes = [c.post("/api/auth/forgot", {"login": "dario"}).status_code for __ in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429
