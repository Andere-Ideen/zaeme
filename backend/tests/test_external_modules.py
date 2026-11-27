"""Modules developed outside Zäme (docs/MODULES-AUTHORS.md): loading through entry points,
the operator's allowlist, failure isolation, the board's switch, uninstalling, the core hooks,
translations and types. The fixture package lives in tests/fixtures/ and is loaded through injected
entry points, the same code path as an installed package."""

import ast
import datetime as dt
import json
import re
import sys
from pathlib import Path

import pytest

from conftest import Client, make_app
from zaeme.config import Config
from zaeme.core import auth, i18n
from zaeme.core import modules as M
from zaeme.core.ledger import Ledger
from zaeme.core.members import Members
from zaeme.testing import entry_point, switch_on

FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(FIXTURES))

from zaeme_module_fixture import hooks as fixture_hooks  # noqa: E402

FIXTURE = entry_point("fixture", "zaeme_module_fixture:MODULE")
ROOT = Path(__file__).parents[2]


@pytest.fixture(autouse=True)
def fresh_state():
    fixture_hooks.STATE.update(export_fails=False, blocker="", keep_until=None, forget_fails=False, guard="",
                               forgotten=[], written=0, housekeeping=0)
    yield


@pytest.fixture
def external_modules():
    return [FIXTURE]


def describe(client) -> dict:
    return {m["key"]: m for m in client.get("/api/admin/modules").json()["modules"]}


# ---------------------------------------------------------------- loading and the switches

def test_an_allowed_module_loads_and_is_off_until_the_board_switches_it_on(client_for, demo):
    anna = client_for("anna")
    mods = describe(anna)
    fx = mods["fixture"]
    assert fx["external"] and not fx["broken"] and not fx["chosen"] and not fx["enabled"]
    assert fx["source_url"] == "https://example.org/zaeme-module-fixture"
    assert fx["permissions"] == ["Testmodul verwalten"] and fx["requires"][0]["key"] == "invoices"
    assert not mods["invoices"]["external"]
    assert anna.get("/api/fixture").status_code == 404            # off: its routes don't exist
    assert "fixture.manage" not in anna.get("/api/session").json()["user"]["permissions"]
    on = {m: True for m, x in mods.items() if x["chosen"]}
    r = anna.put("/api/admin/modules", {"modules": {**on, "fixture": True}})
    assert r.status_code == 200, r.text
    assert demo.settings["modules"]["fixture"] is True
    assert anna.get("/api/fixture").json()["greeting"] == "Hallo"
    assert "fixture.manage" in anna.get("/api/session").json()["user"]["permissions"]
    perms = {p["key"]: p for p in anna.get("/api/meta").json()["permissions"]}
    assert perms["fixture.manage"]["roles"] == ["admin", "board"]


def test_external_modules_stay_off_in_settings_from_before_modules():
    M.activate(Config(modules={"external": ["fixture"]}), entry_points=[FIXTURE])
    assert "fixture" in M.MODULES and "fixture" not in M.enabled({})
    assert M.MODULES["fixture"].default_new is False


def test_an_installed_module_the_operator_does_not_allow_is_inert(demo):
    app = make_app(demo.path, entry_points=[FIXTURE], modules={"external": []})
    assert "fixture" not in M.MODULES and "fixture.manage" not in auth.PERMISSIONS
    anna = Client(app)
    anna.login("anna")
    assert anna.get("/api/fixture").status_code == 404
    assert "fixture" not in describe(anna)


def test_requires_are_checked_against_the_built_ins(client_for, demo):
    anna = client_for("anna")
    r = anna.put("/api/admin/modules", {"modules": {"invoices": False, "fixture": True}})
    assert r.status_code == 422 and "Mitgliederbeiträge" in r.json()["message"]


def test_writes_need_the_permission_and_the_csrf_token(client_for, demo):
    switch_on(demo, "fixture")
    anna, dario = client_for("anna"), client_for("dario")
    assert dario.get("/api/fixture").status_code == 200                       # login is enough to read
    assert dario.post("/api/fixture/M0004", {"text": "x"}).status_code == 403  # fixture.manage: board, admin
    assert anna.post("/api/fixture/M0004", {"text": "x"}, csrf=False).status_code == 403
    assert anna.post("/api/fixture/M0004", {"text": "Notiz"}).status_code == 200
    assert demo.read_data("fixture/M0004.yaml") == {"member": "M0004", "text": "Notiz"}
    assert "Notiz M0004 [anna]" in demo.git("log", "-1", "--format=%s")
    assert Client(make_app(demo.path, entry_points=[FIXTURE])).get("/api/fixture").status_code == 401


def test_an_api_token_never_reads_a_route_that_only_asks_for_a_login(client_for, demo):
    # ``login`` is a session: a read-only token (any scope) must not reach a module's own-data routes
    switch_on(demo, "fixture", "tokens")
    anna = client_for("anna")
    later = (dt.date.today() + dt.timedelta(days=30)).isoformat()
    r = anna.post("/api/tokens", {"name": "Tabelle", "scope": ["members.read"], "expires": later})
    assert r.status_code == 201, r.text
    bearer = {"Authorization": f"Bearer {r.json()['secret']}"}
    assert Client(anna.c.app).get("/api/fixture", headers=bearer).status_code == 403
    assert Client(anna.c.app).get("/api/members", headers=bearer).status_code == 200   # its scope still works


def test_the_public_route_and_the_instance_config(demo):
    switch_on(demo, "fixture")
    app = make_app(demo.path, entry_points=[FIXTURE],
                   modules={"external": ["fixture"], "fixture": {"url": "https://dienst.example.ch"}})
    assert Client(app).get("/api/fixture/public").json() == {"url": "https://dienst.example.ch"}


def test_module_settings_are_its_namespace_and_never_block_core_settings(client_for, demo):
    switch_on(demo, "fixture")
    anna = client_for("anna")
    assert anna.put("/api/fixture/settings", {"greeting": "Salü", "limit": 5}).status_code == 200
    assert demo.settings["fixture"] == {"greeting": "Salü", "limit": 5}
    assert "Einstellungen geändert: fixture" in demo.git("log", "-1", "--format=%s")
    r = anna.put("/api/fixture/settings", {"limit": "viele"})
    assert r.status_code == 422 and "fixture.limit" in r.json()["message"]
    with demo.write("von Hand verdorben"):
        demo.save_settings({**demo.settings, "fixture": {"limit": "kaputt"}})
    assert anna.get("/api/fixture").status_code == 422          # the module's own routes say so
    core = anna.get("/api/admin/settings").json()
    assert anna.put("/api/admin/settings", {**core, "name": "Neuer Name"}).status_code == 200


# ---------------------------------------------------------------- failure isolation

BROKEN = {
    "fixraise": "zaeme_module_fixture.raises:MODULE",
    "fixapi": "zaeme_module_fixture.broken:BAD_API",
    "fixsource": "zaeme_module_fixture.broken:NO_SOURCE",
    "members": "zaeme_module_fixture.broken:RESERVED",
    "fixperm": "zaeme_module_fixture.broken:BAD_PERMISSION",
    "fixout": "zaeme_module_fixture.broken:OUTSIDE",
    "fixcsrf": "zaeme_module_fixture.broken:NO_CSRF",
    "fixlogin": "zaeme_module_fixture.broken:NO_LOGIN",
    "fixmodel": "zaeme_module_fixture.broken:NO_MODEL",
    "fixrouter": "zaeme_module_fixture.broken:MISSING_ROUTER",
    "fixneeds": "zaeme_module_fixture.broken:NEEDS_BROKEN",
    "fixdict": "zaeme_module_fixture.broken:NOT_A_MODULE",
    "fixwrong": "zaeme_module_fixture.broken:GOOD",            # key fixgood != entry point name
}
BUILTIN_KEY = entry_point("bank", "zaeme_module_fixture.broken:GOOD")   # a built-in key always wins


def test_broken_modules_are_shown_with_the_reason_and_the_app_works(demo):
    eps = [entry_point(k, v) for k, v in BROKEN.items()] + [entry_point("fixgood", "zaeme_module_fixture.broken:GOOD"),
                                                            BUILTIN_KEY]
    app = make_app(demo.path, entry_points=eps)
    anna = Client(app)
    assert anna.login("anna").status_code == 200
    mods = describe(anna)
    assert "Name" in mods["members"]["unavailable_reason"]       # a reserved word (a core path)
    for key in BROKEN:
        assert mods[key]["broken"] and not mods[key]["available"] and mods[key]["unavailable_reason"], key
    assert "api 2.0" in mods["fixapi"]["unavailable_reason"]
    assert "ausserhalb von /api/fixout" in mods["fixout"]["unavailable_reason"]
    assert "CSRF" in mods["fixcsrf"]["unavailable_reason"]
    assert "ohne Anmeldung" in mods["fixlogin"]["unavailable_reason"]
    assert "response_model" in mods["fixmodel"]["unavailable_reason"]
    assert "kaputt beim Import" in mods["fixraise"]["unavailable_reason"]
    assert "fixapi" in mods["fixneeds"]["unavailable_reason"]
    assert not mods["fixgood"]["broken"] and not mods["bank"]["external"]
    # nothing of a broken module is served, and switching it on is refused quietly (no switch)
    assert anna.get("/api/members/stolen").status_code == 404
    on = {k: v["chosen"] for k, v in mods.items()}
    assert anna.put("/api/admin/modules", {"modules": {**on, "fixout": True, "fixgood": True}}).status_code == 200
    assert demo.settings["modules"].get("fixout") is False and demo.settings["modules"]["fixgood"] is True
    assert anna.get("/api/fixgood").json() == {"message": "good"}
    assert anna.get("/api/members").status_code == 200          # the built-ins work
    info = anna.get("/api/instance").json()
    listed = {m["key"]: m for m in info["modules"]}
    assert listed["fixapi"]["broken"] and not listed["fixgood"]["broken"] and "unavailable_reason" not in listed["fixapi"]


def test_two_packages_with_the_same_key_are_both_refused(demo):
    app = make_app(demo.path, entry_points=[FIXTURE, entry_point("fixture", "zaeme_module_fixture.broken:GOOD")])
    anna = Client(app)
    anna.login("anna")
    fx = describe(anna)["fixture"]
    assert fx["broken"] and "doppelt" in fx["unavailable_reason"]


def test_a_broken_built_in_fails_start_up(monkeypatch):
    monkeypatch.setitem(M.MODULES, "bank", M.MODULES["bank"])
    with pytest.raises(RuntimeError):
        M.mark_broken("bank", "kaputt")


# ---------------------------------------------------------------- uninstalling

def test_uninstalling_keeps_the_switch_and_the_data(client_for, demo):
    switch_on(demo, "fixture")
    anna = client_for("anna")
    assert anna.post("/api/fixture/M0004", {"text": "bleibt"}).status_code == 200
    gone = Client(make_app(demo.path))                          # the package is no longer installed
    gone.login("anna")
    listing = gone.get("/api/admin/modules").json()
    assert listing["missing"] == ["fixture"] and "fixture" not in {m["key"] for m in listing["modules"]}
    on = {m["key"]: m["chosen"] for m in listing["modules"]}
    assert gone.put("/api/admin/modules", {"modules": {**on, "budget": not on["budget"]}}).status_code == 200
    assert demo.settings["modules"]["fixture"] is True        # the board's choice survives the save
    assert demo.read_data("fixture/M0004.yaml")["text"] == "bleibt"
    dario = Client(make_app(demo.path))
    dario.login("dario")
    export = dario.get("/api/me/export.json").json()
    assert export["incomplete"] == ["fixture"] and "fixture" in export["incomplete_note"]
    assert export["bookings"]                                   # core exports the bookings generically
    # the member can't be deleted while the module that holds data about them is missing
    with demo.write("Dario ausgetreten, Frist abgelaufen"):
        Members(demo).update("M0004", {"status": "resigned", "left": "2001-12-31"}, board=True)
    r = gone.delete("/api/members/M0004")
    assert r.status_code == 422 and "fixture" in r.json()["message"]
    # installed again: everything is back
    back = Client(make_app(demo.path, entry_points=[FIXTURE]))
    back.login("dario")
    assert back.get("/api/fixture").json()["text"] == "bleibt"


# ---------------------------------------------------------------- core hooks

def test_export_has_the_module_part_and_survives_a_failing_hook(client_for, demo):
    switch_on(demo, "fixture")
    client_for("anna").post("/api/fixture/M0004", {"text": "meins"})
    dario = client_for("dario")
    export = dario.get("/api/me/export.json").json()
    assert export["modules"]["fixture"] == {"note": {"member": "M0004", "text": "meins"}}
    assert "incomplete" not in export and "expense_claims" in export and "groups" in export
    fixture_hooks.STATE["export_fails"] = True
    export = dario.get("/api/me/export.json").json()
    assert export["incomplete"] == ["fixture"] and "fixture" not in export.get("modules", {})
    assert export["member"]["id"] == "M0004"                    # a legal right is never blocked by a module


def test_export_and_deletion_hooks_run_while_the_module_is_off(client_for, demo):
    switch_on(demo, "fixture")
    client_for("anna").post("/api/fixture/M0006", {"text": "alt"})
    with demo.write("Fixture aus"):
        demo.save_settings({**demo.settings, "modules": {**demo.settings["modules"], "fixture": False}})
    with demo.write("Anna ausgetreten, Frist abgelaufen"):
        Members(demo).update("M0006", {"status": "resigned", "left": "2001-12-31"}, board=True)
    anna = client_for("anna")
    assert anna.get("/api/members/M0006").json()["purgeable"] is True
    head = demo.git("rev-parse", "HEAD").strip()
    assert anna.delete("/api/members/M0006").status_code == 200
    assert fixture_hooks.STATE["forgotten"] == ["M0006"]
    assert not (demo.path / "fixture/M0006.yaml").exists()
    # one commit for the member and the module's part
    assert demo.git("rev-list", "--count", f"{head}..HEAD").strip() == "1"


def test_blockers_and_keep_until_refuse_the_deletion(client_for, demo):
    with demo.write("Anna ausgetreten, Frist abgelaufen"):
        Members(demo).update("M0006", {"status": "resigned", "left": "2001-12-31"}, board=True)
    anna = client_for("anna")
    fixture_hooks.STATE["blocker"] = "Noch ein Turnier offen."
    assert anna.get("/api/members/M0006").json()["purgeable"] is False
    r = anna.delete("/api/members/M0006")
    assert r.status_code == 422 and r.json()["message"] == "Noch ein Turnier offen."
    fixture_hooks.STATE.update(blocker="", keep_until=dt.date.today() + dt.timedelta(days=30))
    r = anna.delete("/api/members/M0006")
    assert r.status_code == 422 and "aufbewahren" in r.json()["message"]
    fixture_hooks.STATE.update(keep_until=None, forget_fails=True)
    head = demo.git("rev-parse", "HEAD").strip()
    r = anna.delete("/api/members/M0006")                        # a half-deleted member is worse
    assert r.status_code == 422 and "nichts gelöscht" in r.json()["message"]
    assert demo.git("rev-parse", "HEAD").strip() == head and Members(demo).get("M0006")
    fixture_hooks.STATE["forget_fails"] = False
    assert anna.delete("/api/members/M0006").status_code == 200


@pytest.mark.parametrize("failure", ["hook", "commit"])
def test_a_rolled_back_deletion_keeps_the_local_login_link_and_feed(client_for, app, demo, monkeypatch, failure):
    """The OIDC link and sessions and the calendar token live in .zaeme/, outside git and its
    rollback: they go only once the deletion is committed, never when a later hook or the commit fails."""
    from zaeme.core.auth import Users
    from zaeme.core.repo import DataRepo
    from zaeme.modules.groups import core as G
    from zaeme.modules.oidc import core as O

    issuer = "https://id.example.org"
    with demo.write("Fritz ausgetreten, Frist abgelaufen, mit Login"):
        Members(demo).update("M0006", {"status": "resigned", "left": "2001-12-31"}, board=True)
        Users(demo).create("fritz", "M0006", password="ein-passwort-fritz-1")
    O.set_link(demo, "fritz", "M0006", issuer, "user-fritz", "hosting")
    zsid = O.register_session(demo, app.state.config, "fritz", {"iss": issuer, "sub": "user-fritz"}, "tok")
    feed = G.create_token(demo, "M0006")
    anna = client_for("anna")

    def local():
        return (O.link_of(demo, "fritz"), O.session_alive(demo, zsid, "fritz"), G.has_token(demo, "M0006"))

    head = demo.git("rev-parse", "HEAD").strip()
    if failure == "hook":                                        # the external module's hook runs after oidc's
        fixture_hooks.STATE["forget_fails"] = True
        r = anna.delete("/api/members/M0006")
        assert r.status_code == 422 and "nichts gelöscht" in r.json()["message"]
    else:                                                        # a full disk, a refusing git hook …
        commit = DataRepo.commit

        def failing(self, message, *a, **kw):
            if message.startswith("Mitglied M0006 gelöscht"):
                raise RuntimeError("Datenträger voll")
            return commit(self, message, *a, **kw)
        monkeypatch.setattr(DataRepo, "commit", failing)
        with pytest.raises(RuntimeError):
            anna.delete("/api/members/M0006")
        monkeypatch.setattr(DataRepo, "commit", commit)
    assert demo.git("rev-parse", "HEAD").strip() == head
    assert Members(demo).get("M0006") and Users(demo).get("fritz")
    link, alive, has_feed = local()
    assert link and link["member_id"] == "M0006" and alive and has_feed

    fixture_hooks.STATE["forget_fails"] = False
    assert anna.delete("/api/members/M0006").status_code == 200
    assert Members(demo).get("M0006") is None and local() == (None, False, False)


def test_a_failing_cleanup_after_the_commit_is_logged_and_the_deletion_stays(client_for, demo, monkeypatch, caplog):   # .zaeme/ is cleaned after the commit: a failure there must not undo it
    from zaeme.modules.groups import core as G

    with demo.write("Fritz ausgetreten, Frist abgelaufen"):
        Members(demo).update("M0006", {"status": "resigned", "left": "2001-12-31"}, board=True)
    G.create_token(demo, "M0006")

    def boom(repo, member_id):
        raise OSError("Datenträger voll")
    monkeypatch.setattr(G, "remove_token", boom)
    r = client_for("anna").delete("/api/members/M0006")
    assert r.status_code == 200, r.text                          # committed: the deletion is not undone
    assert Members(demo).get("M0006") is None
    assert any("groups" in rec.getMessage() and "M0006" in rec.getMessage() for rec in caplog.records)


def test_storno_keeps_the_link_and_the_guard_refuses(demo, client_for):
    client_for("anna")                                           # builds the app: the fixture is loaded
    ledger = Ledger(demo)
    with demo.write("Buchung mit Verweis"):
        txn = ledger.book(dt.date.today(), "Turniergebühr", [("Assets:1000-Kasse", 20), ("Income:3000-Mitgliederbeitraege", -20)],
                          meta={"kind": "fixture-fee", "fixture": "T1"})
    fixture_hooks.STATE["guard"] = "Schon abgerechnet."
    with pytest.raises(Exception, match="Schon abgerechnet"), demo.write("Storno"):
        ledger.reverse(txn)
    fixture_hooks.STATE["guard"] = ""
    with demo.write("Storno"):
        storno = ledger.reverse(txn)
    assert ledger.txn(storno).meta["fixture"] == "T1"


def test_after_write_runs_only_while_on_and_member_fields_follow_the_modules(client_for, demo):
    with demo.write("Spesen aus"):
        demo.save_settings({**demo.settings, "modules": {**demo.settings["modules"], "expenses": False}})
    anna = client_for("anna")
    anna.put("/api/admin/settings", anna.get("/api/admin/settings").json())
    assert fixture_hooks.STATE["written"] == 0
    assert "iban" not in {f["key"] for f in anna.get("/api/meta").json()["self_fields"]}
    switch_on(demo, "fixture")
    anna.post("/api/fixture/M0004", {"text": "x"})
    assert fixture_hooks.STATE["written"] == 1
    assert "iban" in {f["key"] for f in anna.get("/api/meta").json()["self_fields"]}   # member_fields_used


# ---------------------------------------------------------------- translations

def test_a_module_translates_in_its_own_domain_then_cores(client_for, demo):
    switch_on(demo, "fixture")
    anna = client_for("anna")
    fx = {m["key"]: m for m in anna.get("/api/admin/modules?lang=fr").json()["modules"]}["fixture"]
    assert fx["label"] == "Module de test" and fx["permissions"] == ["Gérer le module de test"]
    fr = anna.get("/api/fixture?lang=fr").json()
    assert fr["hello"] == "Bonjour du module de test" and fr["shared"] == i18n.catalog("fr")["Nicht gefunden."]
    it = anna.get("/api/fixture?lang=it").json()
    assert it["hello"] == "Grüezi vom Testmodul"               # missing in its it.json: German
    assert "Mitgliederbeiträge" not in i18n.catalog("fr", "fixture")   # never merged with core's


def test_the_module_catalog_check_finds_missing_texts():
    report = i18n.check_catalogs(FIXTURES / "zaeme_module_fixture", FIXTURES / "zaeme_module_fixture" / "locale")
    assert report["it"]["missing"] == ["Grüezi vom Testmodul"]
    assert report["fr"]["missing"] == []    # core's catalog counts ("Nicht gefunden.")


# ---------------------------------------------------------------- types

def test_core_schema_has_no_module_paths_and_a_module_schema_only_its_own():
    from zaeme.api import openapi

    core = openapi.schema()
    assert not [p for p in core["paths"] if p.startswith("/api/fixture")]
    own = openapi.schema("fixture", entry_points=[FIXTURE])
    assert own["paths"] and all(p.startswith("/api/fixture") for p in own["paths"])
    assert "MessageOut" in own["components"]["schemas"]


# ---------------------------------------------------------------- the built-ins

def test_builtin_list_matches_the_folders():
    folders = {p.name for p in (ROOT / "backend/src/zaeme/modules").iterdir() if (p / "module.py").exists()}
    assert set(M.BUILTIN) == folders
    assert [m.key for m in M.MODULES.values() if not m.external] == list(M.BUILTIN)


def test_every_first_path_segment_of_core_and_the_built_ins_is_reserved(tmp_path):
    from zaeme.api.app import create_app

    app = create_app(Config(data_dir=tmp_path / "x", secret_key="x"), external=False)
    segments = {p.split("/")[2] for p in app.openapi()["paths"] if p.startswith("/api/")}
    routes = (ROOT / "frontend/src/routes.ts").read_text(encoding="utf-8")
    segments |= set(re.findall(r'path: "/([a-z0-9-]+)', routes))
    # a key is [a-z][a-z0-9]{1,23}: a segment with a hyphen can't be a key anyway
    assert {s for s in segments if M.KEY_RE.match(s)} <= M.RESERVED


def test_descriptor_files_import_only_the_descriptor():
    for path in (ROOT / "backend/src/zaeme/modules").glob("*/module.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.level}
        assert imported <= {"core.i18n", "core.descriptor", "core"}, (path, imported)


def test_external_code_imports_only_the_stable_surface():
    """The fixture and the example package import nothing of Zäme but zaeme.module_api (and the test kit)."""
    for root in (FIXTURES / "zaeme_module_fixture", ROOT / "examples/zaeme-module-hello"):
        for path in root.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
            names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and not n.level and n.module}
            zaeme = {n for n in names if n == "zaeme" or n.startswith("zaeme.")}
            assert zaeme <= {"zaeme.module_api", "zaeme.testing"}, (path, zaeme)


def test_module_api_names_all_resolve():
    import zaeme.module_api as api

    for name in api.__all__:
        assert getattr(api, name) is not None, name
    with pytest.raises(AttributeError, match="modules may use only"):
        api.Users  # noqa: B018


def test_the_export_format_of_the_built_ins_is_unchanged(demo):
    dario = Client(make_app(demo.path))                          # no external module
    dario.login("dario")
    keys = set(json.loads(dario.get("/api/me/export.json").content))
    assert keys >= {"exported", "association", "member", "custom_fields", "login", "bookings", "groups", "messages",
                    "replies", "votes", "events", "circulars", "expense_claims", "assemblies", "households", "donations",
                    "inventory_loans", "event_signups", "calendar_feed", "two_factor_login", "api_tokens", "note"}
    assert "modules" not in keys and "incomplete" not in keys
