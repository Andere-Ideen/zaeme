"""CalDAV / CardDAV client and one-way sync (``core/davclient.py``, ``core/dav.py``), the page
*Kalender und Adressbücher* (``modules/addressbooks/dav_api.py``) and the hosting contract's
``/api/instance/dav``, against the small server in ``fakedav.py``."""

import json
import logging
import os
import stat
import subprocess

import pytest

from conftest import Client, make_app
from fakedav import BOOK_HOME, CAL_HOME, PASSWORD, USER, FakeDav
from zaeme.config import Config
from zaeme.core import dav, provider, secretbox
from zaeme.core import davclient as C
from zaeme.core import events as log
from zaeme.modules.addressbooks import core as A
from zaeme.modules.addressbooks import tasks
from zaeme.modules.groups import core as G

KEY = "instance-key-for-tests"


@pytest.fixture
def srv():
    with FakeDav() as s:
        yield s


def cfg(repo, **dav_cfg):
    return Config(data_dir=repo.path, secret_key=KEY, dav={"allow_private": True, **dav_cfg})


def chor(repo, members=("M0002", "M0004", "M0005")):
    gs = G.Groups(repo)
    with repo.write("Gruppe"):
        g = gs.create("Chor")
        gs.update(g, members=list(members))
        gs.create_meeting(g, {"title": "Probe", "start": "2027-03-04T19:30", "end": "2027-03-04T21:00"}, "anna")
    return g.key


def sync(repo, config):
    return tasks.provider_sync(repo, {}, config)


def connect(repo, config, srv, auto_create=True):
    dav.save(repo, config, srv.url, "", USER, PASSWORD, auto_create=auto_create)


# ---------------------------------------------------------------- secrets at rest

def test_secretbox_seals_and_refuses_another_key():
    box = secretbox.seal("k1", "dav-password", "geheim")
    assert "geheim" not in json.dumps(box)
    assert secretbox.open("k1", "dav-password", box) == "geheim"
    for key, purpose in (("k2", "dav-password"), ("k1", "smtp-password"), ("", "dav-password")):
        with pytest.raises(secretbox.KeyChanged):
            secretbox.open(key, purpose, box)
    with pytest.raises(secretbox.KeyChanged):
        secretbox.open("k1", "dav-password", {**box, "ct": box["ct"][:-4] + "AAA="})
    assert secretbox.seal("k1", "p", "x") != secretbox.seal("k1", "p", "x")       # random salt and nonce


def test_password_is_encrypted_in_a_private_file_and_a_new_key_asks_for_it_again(demo):
    config = cfg(demo)
    dav.save(demo, config, "https://dav.example.ch/", "", "verein", "s3cret-app-pw")
    path = demo.local / dav.FILE
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert "s3cret-app-pw" not in path.read_text()
    assert dav.load(demo, config).password == "s3cret-app-pw"
    other = Config(data_dir=demo.path, secret_key="a-new-key")
    conn = dav.load(demo, other)
    assert conn.password is None and conn.problem == "key"
    with pytest.raises(dav.DavSettingsError, match="neu eingeben"):
        dav.save(demo, other, "https://dav.example.ch/", "", "verein", None)
    dav.save(demo, other, "https://dav.example.ch/", "", "verein", "neu")      # typed again: fine
    assert dav.load(demo, other).password == "neu"
    # never in git
    assert "s3cret-app-pw" not in subprocess.run(["git", "log", "-p", "--all"], cwd=demo.path,
                                                 capture_output=True, text=True).stdout


def test_a_new_server_or_user_needs_the_password_typed_again(demo):
    config = cfg(demo)
    dav.save(demo, config, "https://dav.example.ch/", "", "verein", "pw1")
    assert dav.save(demo, config, "https://dav.example.ch/", "", "verein", None) is False   # same: kept
    for url, user in (("https://evil.example/", "verein"), ("https://dav.example.ch/", "other")):
        with pytest.raises(dav.DavSettingsError, match="Passwort neu eingeben"):
            dav.save(demo, config, url, "", user, None)
    assert dav.load(demo, config).url == "https://dav.example.ch/"


# ---------------------------------------------------------------- network safety

@pytest.mark.parametrize("address, blocked", [
    ("127.0.0.1", True), ("10.1.2.3", True), ("192.168.1.5", True), ("172.16.0.1", True),
    ("169.254.169.254", True), ("100.64.0.1", True), ("0.0.0.0", True), ("224.0.0.1", True),
    ("::1", True), ("fd00:ec2::254", True), ("fe80::1", True), ("::ffff:10.0.0.1", True),
    ("8.8.8.8", False), ("2a00:1450:4001::1", False),
])
def test_private_and_special_addresses_are_blocked(address, blocked):
    assert C.blocked_address(address) is blocked


def test_url_rules():
    o = C.Options()
    assert C.check_url("https://dav.example.ch/remote.php/dav#x", o) == "https://dav.example.ch/remote.php/dav"
    for url, code in (("ftp://dav.example.ch/", "scheme"), ("dav.example.ch", "scheme"),
                      ("https://user:pw@dav.example.ch/", "credentials"), ("http://dav.example.ch/", "http"),
                      ("https://10.0.0.5/", "private"), ("https://[::1]/", "private"),
                      ("https://169.254.169.254/latest/meta-data/", "private")):
        with pytest.raises(C.Refused) as exc:
            C.check_url(url, o)
        assert exc.value.code == code, url
    assert C.check_url("http://dav.example.ch/", C.Options(allow_http=True))
    with pytest.raises(C.Refused):                 # http to localhost is fine, but it is a private address
        C.check_url("http://127.0.0.1:5232/", o)
    assert C.check_url("http://127.0.0.1:5232/", C.Options(allow_private=True))


def test_a_name_resolving_to_a_private_address_is_refused_before_connecting():
    def resolve(host, port, **kw):
        return [(2, 1, 6, "", ("169.254.169.254", port))]
    c = C.Client("u", "p", ["https://dav.example.ch/"], C.Options(), resolve=resolve)
    with pytest.raises(C.Refused, match="privaten Netz"):
        c.propfind("https://dav.example.ch/", [C.CUP])
    mixed = C.Client("u", "p", ["https://dav.example.ch/"], C.Options(),
                     resolve=lambda h, p, **kw: [(2, 1, 6, "", ("8.8.8.8", p)), (2, 1, 6, "", ("10.0.0.1", p))])
    with pytest.raises(C.Refused):                 # one private answer is enough (DNS rebinding)
        mixed.propfind("https://dav.example.ch/", [C.CUP])


def test_private_servers_are_refused_without_the_operators_flag(demo, srv):
    with pytest.raises(dav.DavSettingsError, match="privaten Netz"):
        dav.save(demo, Config(data_dir=demo.path, secret_key=KEY), srv.url, "", USER, PASSWORD)
    connect(demo, cfg(demo), srv)                  # allowed by the operator, then switched off again
    assert "privaten Netz" in dav.run_check(demo, Config(data_dir=demo.path, secret_key=KEY))
    assert srv.log == []                           # nothing was sent


def test_discovery_follows_well_known_on_the_same_host(demo, srv):
    srv.add_collection(CAL_HOME + "default/", "calendar", "Persönlich")
    srv.add_collection(BOOK_HOME + "contacts/", "addressbook", "Kontakte")
    connect(demo, cfg(demo), srv)
    assert "2 Sammlungen gefunden" in dav.run_check(demo, cfg(demo))
    check = dav.last_check(demo)
    assert check["ok"] and check["caldav"]["home"] == srv.url.rstrip("/") + CAL_HOME
    assert {(c["kind"], c["name"]) for c in check["collections"]} == {("calendar", "Persönlich"), ("addressbook", "Kontakte")}
    assert [p for m, p, __ in srv.requests("PROPFIND")][:2] == ["/.well-known/caldav", "/dav/"]
    assert PASSWORD not in json.dumps(check)


def test_a_redirect_to_another_host_is_refused_and_gets_no_credentials(demo, srv):
    srv.redirect_well_known = "https://collector.example/dav/"
    connect(demo, cfg(demo), srv)
    result = dav.run_check(demo, cfg(demo))
    assert "fehlgeschlagen" in result and "nur an den eingerichteten Server" in result
    assert all(p.startswith("/.well-known/") for __, p, __h in srv.log)


def test_wrong_password_and_oversized_answers(demo, srv):
    dav.save(demo, cfg(demo), srv.url, "", USER, "wrong")
    assert "Anmeldung abgelehnt (401)" in dav.run_check(demo, cfg(demo))
    c = C.Client(USER, PASSWORD, [srv.url], C.Options(allow_private=True))
    srv.huge.add("/big/")
    with pytest.raises(C.DavError, match="zu gross"):
        c.propfind(srv.url + "big/", [C.GETETAG])


# ---------------------------------------------------------------- sync

def test_sync_creates_collections_writes_cards_and_events_and_is_idempotent(demo, srv):
    key = chor(demo)
    config = cfg(demo, base_url="https://verein.example.ch")
    connect(demo, config, srv)
    assert provider.kind(config, demo) == "dav"
    result = sync(demo, config)
    assert "neu" in result and "Fehler" not in result
    books = {p: c for p, c in srv.collections.items() if c["kind"] == "addressbook"}
    cals = {p: c for p, c in srv.collections.items() if c["kind"] == "calendar"}
    assert BOOK_HOME + f"zaeme-{key}/" in books and BOOK_HOME + "zaeme-auto-directory/" in books
    assert CAL_HOME + f"zaeme-{key}/" in cals and books[BOOK_HOME + f"zaeme-{key}/"]["name"] == "Chor"
    # the board's directory: every current member, all fields
    assert len(srv.items(BOOK_HOME + "zaeme-auto-directory/")) == 6
    # the group's book follows the visibility rules: only those who share (Dario and Erika in the demo)
    chor_cards = "".join(srv.items(BOOK_HOME + f"zaeme-{key}/").values())
    assert chor_cards.count("BEGIN:VCARD") == 2 and "FN:Dario Beispiel" in chor_cards and "Beat" not in chor_cards
    (event,) = srv.items(CAL_HOME + f"zaeme-{key}/").values()
    assert "SUMMARY:Chor: Probe" in event and "METHOD" not in event and "BEGIN:VTIMEZONE" in event
    assert dav.mapping(demo)["calendar"][key].endswith(f"/zaeme-{key}/")     # created once, remembered
    # run again: nothing written
    puts, made = len(srv.requests("PUT")), len(srv.requests("MKCOL") + srv.requests("MKCALENDAR"))
    provider.forget(demo)
    sync(demo, config)
    assert len(srv.requests("PUT")) == puts and not srv.requests("DELETE")
    assert len(srv.requests("MKCOL") + srv.requests("MKCALENDAR")) == made


def test_updates_use_if_match_and_deletes_touch_only_zaemes_resources(demo, srv):
    key = chor(demo)
    config = cfg(demo)
    connect(demo, config, srv)
    sync(demo, config)
    col = BOOK_HOME + "zaeme-auto-directory/"
    foreign = srv.put_item(col + "private-contact.vcf", "BEGIN:VCARD\r\nUID:someone-else\r\nEND:VCARD\r\n")
    with demo.write("Telefon geändert"):
        m = demo.read_data("members/M0004.yaml")
        m["phone"] = "+41 79 000 00 00"
        demo.write_data("members/M0004.yaml", m)
    sync(demo, config)
    updates = [h for meth, p, h in srv.requests("PUT") if "If-Match" in h]
    assert updates and all(h["If-Match"].startswith('"e') for h in updates)     # his card in each book he is in
    # Dario leaves the association: his cards go, the contact Zäme didn't write stays
    with demo.write("Austritt"):
        m["status"] = "former"
        demo.write_data("members/M0004.yaml", m)
    sync(demo, config)
    deleted = [p for meth, p, h in srv.requests("DELETE")]
    assert len(deleted) == len(updates) and all("If-Match" in h for meth, p, h in srv.requests("DELETE"))
    assert "private-contact.vcf" in srv.items(col) and srv.collections[col]["items"]["private-contact.vcf"][1] == foreign
    assert "Dario" not in "".join(srv.items(BOOK_HOME + f"zaeme-{key}/").values())


def test_changed_on_the_server_zaeme_wins_and_a_foreign_resource_is_a_conflict(demo, srv):
    chor(demo)
    config = cfg(demo)
    connect(demo, config, srv)
    sync(demo, config)
    col = BOOK_HOME + "zaeme-auto-directory/"
    name = sorted(srv.items(col))[0]
    srv.put_item(col + name, srv.items(col)[name].replace("FN:", "FN:Edited "))     # edited in a phone
    provider.forget(demo)
    sync(demo, config)
    assert "Edited" not in srv.items(col)[name]
    # lost local record: Zäme adopts what carries its own UID, and never what doesn't
    other = sorted(srv.items(col))[1]
    srv.put_item(col + other, "BEGIN:VCARD\r\nUID:not-zaeme\r\nEND:VCARD\r\n")
    (demo.local / dav.TRACK).unlink()
    provider.forget(demo)
    with pytest.raises(provider.ProviderError, match="gehört nicht Zäme"):
        sync(demo, config)
    assert "not-zaeme" in srv.items(col)[other]
    status = dav.tracked(demo)["collections"]
    assert any(c["status"]["conflicts"] == 1 for c in status.values())
    assert sum(len(c["items"]) for c in status.values()) >= 6 - 1


def test_a_412_during_put_is_retried_with_the_fresh_etag(demo, srv, monkeypatch):
    chor(demo)
    config = cfg(demo)
    connect(demo, config, srv)
    sync(demo, config)
    real_put = C.Client.put
    calls = []

    def racing_put(self, url, text, ctype, etag=None):
        if not calls and etag:                       # somebody changes it right before Zäme's PUT
            calls.append(url)
            path = url.split(srv.url.rstrip("/"), 1)[1]
            srv.put_item(path, "BEGIN:VCARD\r\nUID:x\r\nEND:VCARD\r\n")
        return real_put(self, url, text, ctype, etag)
    monkeypatch.setattr(C.Client, "put", racing_put)
    with demo.write("Telefon geändert"):
        m = demo.read_data("members/M0001.yaml")
        m["phone"] = "+41 31 000 00 00"
        demo.write_data("members/M0001.yaml", m)
    sync(demo, config)
    assert calls and "+41 31 000 00 00" in next(t for n, t in srv.items(BOOK_HOME + "zaeme-auto-directory/").items()
                                                 if calls[0].endswith(n))


def test_unchosen_collections_are_cleaned_up_and_chosen_ones_used(demo, srv):
    key = chor(demo)
    config = cfg(demo)
    existing = srv.add_collection(CAL_HOME + "vereinskalender/", "calendar", "Vereinskalender")
    connect(demo, config, srv, auto_create=False)
    dav.run_check(demo, config)
    with pytest.raises(dav.DavSettingsError):
        dav.set_mapping(demo, config, {"calendar": {key: "https://elsewhere.example/cal/"}})
    dav.set_mapping(demo, config, {"calendar": {key: existing}, "addressbook": {A.DIRECTORY: dav.NEW}})
    sync(demo, config)
    assert len(srv.items(CAL_HOME + "vereinskalender/")) == 1
    assert set(srv.collections) == {CAL_HOME + "vereinskalender/", BOOK_HOME + "zaeme-auto-directory/"}
    srv.put_item(CAL_HOME + "vereinskalender/own.ics", "BEGIN:VCALENDAR\r\nUID:mine\r\nEND:VCALENDAR\r\n")
    dav.set_mapping(demo, config, {"calendar": {key: ""}, "addressbook": {A.DIRECTORY: dav.mapping(demo)["addressbook"][A.DIRECTORY]}})
    provider.forget(demo)
    sync(demo, config)
    assert list(srv.items(CAL_HOME + "vereinskalender/")) == ["own.ics"]       # Zäme's event gone, the other kept


def test_missing_password_fails_the_sync_with_a_hint(demo, srv):
    chor(demo)
    connect(demo, cfg(demo), srv)
    with pytest.raises(provider.ProviderError, match="neu eingeben"):
        sync(demo, Config(data_dir=demo.path, secret_key="changed", dav={"allow_private": True}))
    assert "neu eingeben" in provider.last(demo)["error"]


# ---------------------------------------------------------------- API

@pytest.fixture
def dav_app(demo):
    return make_app(demo.path, secret_key=KEY, dav={"allow_private": True})


def login(app, name):
    c = Client(app)
    assert c.login(name).status_code == 200
    return c


def body(srv, **kw):
    return {"url": srv.url, "username": USER, "password": PASSWORD, "current_password": "demo-passwort-1",
            "auto_create": True, **kw}


def test_api_permissions_csrf_and_module_off(dav_app, demo, srv):
    anna, beat, dario = login(dav_app, "anna"), login(dav_app, "beat"), login(dav_app, "dario")
    for c in (beat, dario):                                  # board and treasurer: not settings.manage
        assert c.get("/api/address-books/server").status_code == 403
        assert c.put("/api/address-books/server", body(srv)).status_code == 403
        assert c.post("/api/address-books/server/check").status_code == 403
        assert c.put("/api/address-books/server/collections", {}).status_code == 403
        assert c.post("/api/address-books/server/remove", {"current_password": "demo-passwort-1"}).status_code == 403
    assert Client(dav_app).get("/api/address-books/server").status_code == 401
    assert anna.put("/api/address-books/server", body(srv), csrf=False).status_code == 403
    assert not (demo.local / dav.FILE).exists()
    anna.put("/api/admin/modules", {"modules": {"addressbooks": False}})
    assert anna.get("/api/address-books/server").status_code == 404
    assert anna.put("/api/address-books/server", body(srv)).status_code == 404


def test_api_sets_the_connection_never_returns_the_password_and_logs_an_event(dav_app, demo, srv, caplog):
    caplog.set_level(logging.DEBUG)
    anna = login(dav_app, "anna")
    r = anna.get("/api/address-books/server")
    assert r.status_code == 200 and r.json()["connection"] is None
    r = anna.put("/api/address-books/server", body(srv, current_password="falsch"))
    assert r.status_code == 422 and "Passwort stimmt nicht" in r.json()["message"]
    assert not (demo.local / dav.FILE).exists()
    r = anna.put("/api/address-books/server", body(srv))
    assert r.status_code == 200, r.text
    assert any(j.kind == dav.CHECK_JOB for j in demo.jobs.pending())
    out = anna.get("/api/address-books/server").json()
    conn = out["connection"]
    assert conn["password_set"] and conn["password_set_at"] and conn["password_problem"] == "" and conn["managed"] == ""
    # the worker tests the connection; the page shows what it found
    tasks.dav_check(demo, {}, Config(data_dir=demo.path, secret_key=KEY, dav={"allow_private": True}))
    out = anna.get("/api/address-books/server").json()
    assert out["check"]["ok"] and out["check"]["current"] and out["check"]["caldav"]
    assert [g["addressbook"] for g in out["groups"] if g["key"] == A.DIRECTORY] == ["new"]
    (ev,) = log.query(demo, "dav-connection-set")
    assert ev["server"] == "127.0.0.1" and ev["user"] == "anna"
    # an empty password keeps the stored one; switching off is fine
    r = anna.put("/api/address-books/server", body(srv, password="", enabled=False))
    assert r.status_code == 200 and dav.load(demo, dav_app.state.config).password == PASSWORD
    # the password is nowhere: API answers, git, events, jobs, logs
    every = json.dumps(out) + anna.get("/api/address-books").text + anna.get("/api/me/export.json").text
    every += subprocess.run(["git", "log", "-p", "--all"], cwd=demo.path, capture_output=True, text=True).stdout
    every += "".join(p.read_text() for p in (demo.local / "jobs").rglob("*.json"))
    every += "".join(p.read_text() for p in (demo.path / "log").glob("*.jsonl")) + caplog.text
    assert PASSWORD not in every
    r = anna.post("/api/address-books/server/remove", {"current_password": "demo-passwort-1"})
    assert r.status_code == 200 and not (demo.local / dav.FILE).exists()
    assert log.query(demo, "dav-connection-removed")


def test_api_asks_for_the_second_factor_when_it_is_on(dav_app, demo, srv):
    from zaeme.core.totp import Totp, code_at
    import time
    anna = login(dav_app, "anna")
    t = Totp(demo)
    secret = t.start("anna")
    t.enable("anna", secret, 0)
    r = anna.put("/api/address-books/server", body(srv))
    assert r.status_code == 422 and "Code" in r.json()["message"]
    assert anna.get("/api/address-books/server").json()["needs_code"] is True
    r = anna.put("/api/address-books/server", body(srv, code=code_at(secret, int(time.time() // 30))))
    assert r.status_code == 200, r.text


def test_api_shows_a_changed_key_and_validates_input(dav_app, demo, srv):
    anna = login(dav_app, "anna")
    r = anna.put("/api/address-books/server", body(srv, url="http://dav.example.ch/"))
    assert r.status_code == 422 and "https" in r.json()["message"]
    r = anna.put("/api/address-books/server", body(srv, url="https://u:p@dav.example.ch/"))
    assert r.status_code == 422 and "gehören nicht in die Adresse" in r.json()["message"]
    assert anna.put("/api/address-books/server", body(srv)).status_code == 200
    other = Client(make_app(demo.path, secret_key="another-key", dav={"allow_private": True}))
    assert other.login("anna").status_code == 200
    conn = other.get("/api/address-books/server").json()["connection"]
    assert conn["password_problem"] == "key" and conn["password_set"]
    r = other.put("/api/address-books/server", body(srv, password=""))
    assert r.status_code == 422 and "neu eingeben" in r.json()["message"]
    r = anna.put("/api/address-books/server/collections", {"calendar": {"nope": "new"}})
    assert r.status_code == 422


def test_env_managed_connection_is_read_only(demo, srv, monkeypatch):
    monkeypatch.setenv("ZAEME_DAV__URL", srv.url)
    monkeypatch.setenv("ZAEME_DAV__USERNAME", USER)
    monkeypatch.setenv("ZAEME_DAV__PASSWORD", PASSWORD)
    monkeypatch.setenv("ZAEME_DAV__ALLOW_PRIVATE", "true")
    from zaeme.config import load_config
    config = load_config(data_dir=str(demo.path), secret_key=KEY)
    assert config.dav.url == srv.url and provider.kind(config, demo) == "dav"
    anna = Client(make_app(demo.path, secret_key=KEY, dav=config.dav.model_dump()))
    anna.login("anna")
    out = anna.get("/api/address-books/server").json()
    assert out["connection"]["managed"] == "env" and out["connection"]["password_set"]
    assert PASSWORD not in json.dumps(out)
    r = anna.put("/api/address-books/server", body(srv))
    assert r.status_code == 422 and "Hosting-Dienst" in r.json()["message"]
    dav.run_check(demo, config)
    assert anna.put("/api/address-books/server/collections", {"addressbook": {A.DIRECTORY: ""}}).status_code == 200
    assert not (demo.local / dav.FILE).read_text().count(PASSWORD)


def test_hosting_sets_and_removes_the_account(demo, srv):
    app = make_app(demo.path, secret_key=KEY, provision_token="tok", dav={"allow_private": True})
    c = Client(app)
    account = {"url": srv.url, "username": USER, "password": PASSWORD}
    assert c.c.put("/api/instance/dav", json=account).status_code == 401
    assert Client(make_app(demo.path)).c.put("/api/instance/dav", json=account).status_code == 404
    r = c.c.put("/api/instance/dav", json=account, headers={"Authorization": "Bearer tok"})
    assert r.status_code == 200 and r.json() == {"server": "127.0.0.1", "connected": True}
    conn = dav.load(demo, app.state.config)
    assert conn.managed == "hosting" and conn.auto_create and conn.password == PASSWORD
    assert log.query(demo, "dav-connection-set", user="hosting")
    anna = Client(app)
    anna.login("anna")
    assert anna.get("/api/address-books/server").json()["connection"]["managed"] == "hosting"
    assert anna.post("/api/address-books/server/remove", {"current_password": "demo-passwort-1"}).status_code == 422
    r = c.c.delete("/api/instance/dav", headers={"Authorization": "Bearer tok"})
    assert r.json() == {"server": "", "connected": False} and dav.load(demo, app.state.config) is None


def test_provisioning_can_bring_the_account(tmp_path, srv):
    app = make_app(tmp_path / "new", secret_key=KEY, provision_token="tok", dav={"allow_private": True})
    c = Client(app)
    payload = {"name": "Neuer Verein", "first_name": "Ana", "last_name": "Neu", "modules": ["groups", "addressbooks"],
               "dav": {"url": srv.url, "username": USER, "password": PASSWORD}}
    r = c.c.post("/api/instance/provision", json=payload, headers={"Authorization": "Bearer tok"})
    assert r.status_code == 201, r.text
    from zaeme.core.repo import DataRepo
    repo = DataRepo(tmp_path / "new")
    assert dav.load(repo, app.state.config).managed == "hosting"
    assert PASSWORD not in r.text
    bad = {**payload, "dav": {**payload["dav"], "url": "ftp://x"}}
    app2 = make_app(tmp_path / "other", secret_key=KEY, provision_token="tok")
    r = Client(app2).c.post("/api/instance/provision", json=bad, headers={"Authorization": "Bearer tok"})
    assert r.status_code == 422 and not os.path.exists(tmp_path / "other" / "settings.yaml")
