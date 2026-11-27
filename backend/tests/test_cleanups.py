"""Small backend clean-ups: settings read once per request, ``UserError`` as the only 422."""

import pytest
import yaml
from fastapi.testclient import TestClient

from zaeme.core import auth, ledger, members
from zaeme.modules.bank import core as bank
from zaeme.modules.groups import core as groups
from zaeme.core.errors import UserError
from zaeme.core.repo import DataRepo, RepoError, settings_scope
from zaeme.core.util import fiscal_year_by_label, parse_date, to_money

from conftest import Client, make_app


@pytest.fixture
def reads(monkeypatch):
    """Counts how often settings.yaml is parsed."""
    count = {"n": 0}
    original = DataRepo._read_settings

    def counting(self):
        count["n"] += 1
        return original(self)
    monkeypatch.setattr(DataRepo, "_read_settings", counting)
    return count


# ---------------------------------------------------------------- settings once per request

def test_settings_scope_reads_the_file_once_and_hands_out_copies(repo, reads):
    with settings_scope():
        first = repo.settings
        first["name"] = "verändert"
        first["categories"]["aktiv"]["fee"] = "999.00"
        again = repo.settings
    assert reads["n"] == 1
    assert again["name"] == "Testverein" and again["categories"]["aktiv"]["fee"] == "50.00"
    repo.settings, repo.settings
    assert reads["n"] == 3  # outside a request (CLI, worker) every read goes to the file


def test_settings_scope_sees_saves_and_rollbacks(repo):
    with settings_scope():
        assert repo.settings["name"] == "Testverein"
        with repo.write("Name"):
            cfg = repo.settings
            cfg["name"] = "Neu"
            repo.save_settings(cfg)
            assert repo.settings["name"] == "Neu"   # seen inside the write
        assert repo.settings["name"] == "Neu"       # and after it
        with pytest.raises(UserError), repo.write("kaputt"):
            cfg = repo.settings
            cfg["name"] = "Verworfen"
            repo.save_settings(cfg)
            raise UserError("nein")
        assert repo.settings["name"] == "Neu"       # rolled back, not the cached "Verworfen"


def test_a_write_starts_from_the_file_not_from_the_cache(repo):
    """Read-modify-write under the lock: a change by another process must not be lost."""
    with settings_scope():
        assert repo.settings["email"] == ""
        path = repo.path / "settings.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        path.write_text(yaml.safe_dump({**data, "email": "vorstand@example.ch"}), encoding="utf-8")  # the worker
        repo.commit("anderer Prozess")
        with repo.write("Name"):
            cfg = repo.settings
            cfg["name"] = "Neu"
            repo.save_settings(cfg)
        assert repo.settings["email"] == "vorstand@example.ch" and repo.settings["name"] == "Neu"


def test_one_request_parses_settings_once(client_for, reads):
    c = client_for("beat")
    for url in ("/api/finance", "/api/invoices", "/api/meta", "/api/bank/imports"):
        reads["n"] = 0
        assert c.get(url).status_code == 200, url
        assert reads["n"] == 1, (url, reads["n"])


def test_a_settings_change_is_seen_later_in_the_same_request(client_for, reads):
    c = client_for("anna")
    reads["n"] = 0
    r = c.put("/api/admin/modules", {"modules": {"bank": False}})
    assert r.status_code == 200, r.text
    assert {m["key"]: m["enabled"] for m in r.json()["modules"]}["bank"] is False
    # at the start (permissions), fresh under the lock (another process may have saved), the commit after the save, after the write
    assert reads["n"] <= 4
    assert c.get("/api/bank/imports").status_code == 404
    assert c.put("/api/admin/modules", {"modules": {"bank": True}}).status_code == 200
    assert c.get("/api/bank/imports").status_code == 200


# ---------------------------------------------------------------- UserError

def test_domain_errors_are_user_errors():
    for cls in (ledger.LedgerError, members.MemberError, auth.AuthError, bank.BankFileError, groups.GroupError):
        assert issubclass(cls, UserError)
    assert issubclass(UserError, ValueError)   # code catching ValueError keeps working
    assert not issubclass(RepoError, UserError)
    for call in (lambda: to_money("zwölf"), lambda: parse_date("31.2.x"), lambda: fiscal_year_by_label("abc"),
                 lambda: fiscal_year_by_label("0")):
        with pytest.raises(UserError):
            call()


def _app_with_test_routes(demo):
    app = make_app(demo.path)

    def user_error():
        raise UserError("Bitte das Datum prüfen.")

    def bug():
        raise ValueError("invalid literal for int() with base 10: 'x'")

    for path, handler in (("/api/test/user-error", user_error), ("/api/test/bug", bug)):
        app.add_api_route(path, handler)
        app.router.routes.insert(0, app.router.routes.pop())  # before the /api/{path} catch-all
    return app


def test_only_user_errors_become_422(demo):
    c = TestClient(_app_with_test_routes(demo), raise_server_exceptions=False)
    r = c.get("/api/test/user-error")
    assert r.status_code == 422 and r.json() == {"message": "Bitte das Datum prüfen."}
    r = c.get("/api/test/bug")
    assert r.status_code == 500 and "invalid literal" not in r.text   # a bug: logged, not shown


def test_git_failing_on_an_ordinary_write_is_a_500(demo, monkeypatch):
    app = make_app(demo.path)
    c = Client(app)
    c.c = TestClient(app, raise_server_exceptions=False)
    assert c.login("dario").status_code == 200

    def broken(self, *a, **kw):
        raise RepoError("fatal: unable to write new index file")
    monkeypatch.setattr(DataRepo, "commit", broken)
    r = c.put("/api/me", {"first_name": "Dario", "last_name": "Beispiel", "city": "Thun"})
    assert r.status_code == 500 and "index file" not in r.text


def test_git_routes_show_git_errors_to_the_admin(client_for, tmp_path):
    anna = client_for("anna")
    r = anna.post("/api/admin/data/push")
    assert r.status_code == 422 and "Remote" in r.json()["message"]       # UserError from the repo
    missing = tmp_path / "gibt-es-nicht.git"
    assert anna.put("/api/admin/data/remote", {"remote": str(missing), "auto_push": False}).status_code == 200
    r = anna.post("/api/admin/data/push")
    assert r.status_code == 422 and r.json()["message"]                     # git's own message
    assert anna.post("/api/admin/data/pull").status_code == 422
    assert client_for("dario").post("/api/admin/data/push").status_code == 403
    assert client_for("beat").post("/api/admin/data/push", csrf=False).status_code == 403
