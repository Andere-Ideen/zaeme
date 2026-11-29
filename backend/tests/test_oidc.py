"""Login with OpenID Connect (module ``oidc``): the flow against the fake provider in
``fakeoidc.py``, token validation, links, the hosting API, the board's page, logout."""

import json
import subprocess
import time
from urllib.parse import parse_qs, urlsplit

import pytest

from conftest import PW, Client, make_app
from fakeoidc import CLIENT_ID, ISSUER, OTHER_RSA, SECRET, Provider, jwk, sign
from zaeme.core import events as log
from zaeme.core import modules as M
from zaeme.core.totp import Totp, code_at
from zaeme.modules.oidc import core
from zaeme.testing import switch_on

KEY = "instance-key-for-the-oidc-tests"
ENV = {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": SECRET}
HOSTING = {"Authorization": "Bearer tok"}


@pytest.fixture
def idp(monkeypatch):
    return Provider().install(monkeypatch)


def switch_off(repo, key):
    with repo.write(f"Modul aus: {key}"):
        chosen = M.chosen(repo.settings)
        repo.save_settings({**repo.settings, "modules": {**{k: k in chosen for k in M.MODULES}, key: False}})


def oidc_app(demo, on=True, **oidc):
    """The demo with the provider in the instance configuration (``ZAEME_OIDC__*``)."""
    (switch_on if on else switch_off)(demo, "oidc")
    return make_app(demo.path, secret_key=KEY, provision_token="tok", oidc={**ENV, **oidc})


@pytest.fixture
def app(demo, idp):
    return oidc_app(demo)


def link(demo, name="anna", sub="user-anna"):
    u = core_users(demo).get(name)
    core.set_link(demo, name, u["member_id"], ISSUER, sub, "hosting")


def core_users(demo):
    from zaeme.core.auth import Users
    return Users(demo)


def start(c, return_to="/"):
    r = c.post("/api/auth/oidc/start", {"return_to": return_to})
    assert r.status_code == 200, r.text
    return r.json()["url"]


def flow(c, idp, sub="user-anna", **claims):
    """Start, sign in at the provider, post code and state back like the SPA page /login/oidc."""
    code, state = idp.authorize(start(c), sub=sub, **claims)
    return c.post("/api/auth/oidc/callback", {"code": code, "state": state})


# ---------------------------------------------------------------- the flow
def test_happy_path_starts_a_session_and_returns_where_it_began(app, demo, idp):
    link(demo)
    c = Client(app)
    url = start(c, "/members?x=1")
    q = parse_qs(urlsplit(url).query)
    assert url.startswith(ISSUER + "/auth?")
    assert q["redirect_uri"] == ["http://localhost/login/oidc"] and q["code_challenge_method"] == ["S256"]
    assert len(q["state"][0]) >= 40 and len(q["nonce"][0]) >= 40 and q["scope"] == ["openid email profile"]
    code, state = idp.authorize(url)
    assert Client(app).get("/api/me").status_code == 401
    r = c.post("/api/auth/oidc/callback", {"code": code, "state": state})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["user"]["username"] == "anna" and out["return_to"] == "/members?x=1" and "totp_required" not in out
    c.csrf = out["csrf"]
    assert c.get("/api/me").status_code == 200
    # the token request: PKCE verifier, the redirect URI, client_secret_basic
    method, url, headers, body = [r for r in idp.requests if r[1].endswith("/token")][0]
    form = parse_qs(body.decode())
    assert form["grant_type"] == ["authorization_code"] and form["code_verifier"][0] and "client_secret" not in form
    assert headers["Authorization"].startswith("Basic ")
    # the session tells the login page what to show
    s = Client(app).session().json()
    assert s["oidc"] == {"label": "id.example.ch", "password_login": True}


def test_session_shows_no_button_while_off_or_unconfigured(demo, idp):
    assert Client(oidc_app(demo, on=False)).session().json()["oidc"] is None
    switch_on(demo, "oidc")
    assert Client(make_app(demo.path, secret_key=KEY)).session().json()["oidc"] is None


def test_wrong_reused_and_expired_state_and_another_browser(app, demo, idp, monkeypatch):
    link(demo)
    c = Client(app)
    code, state = idp.authorize(start(c))
    r = c.post("/api/auth/oidc/callback", {"code": code, "state": "falsch"})
    assert r.status_code == 422 and "abgelaufen oder ungültig" in r.json()["message"]
    assert c.post("/api/auth/oidc/callback", {"code": code, "state": state}).status_code == 200
    c2 = Client(app)
    code2, state2 = idp.authorize(start(c2))
    other = Client(app)                                # a state from another browser
    assert other.post("/api/auth/oidc/callback", {"code": code2, "state": state2}).status_code == 422
    r = c2.post("/api/auth/oidc/callback", {"code": code2, "state": state2})   # used once, also after a failure
    assert r.status_code == 422
    c3 = Client(app)
    code3, state3 = idp.authorize(start(c3))
    later = time.time() + core.PENDING_SECONDS + 1
    monkeypatch.setattr(core, "now", lambda: later)
    r = c3.post("/api/auth/oidc/callback", {"code": code3, "state": state3})
    assert r.status_code == 422 and "abgelaufen" in r.json()["message"]


def test_the_provider_cancelled(app, demo, idp):
    c = Client(app)
    __, state = idp.authorize(start(c))
    r = c.post("/api/auth/oidc/callback", {"error": "access_denied", "state": state})
    assert r.status_code == 422 and "abgebrochen" in r.json()["message"]


@pytest.mark.parametrize("claims, text", [
    ({"nonce": "andere"}, "passt nicht zu diesem Browser"),
    ({"iss": "https://evil.example.org/"}, "nicht vom eingerichteten"),
    ({"aud": "other-client"}, "nicht für Zäme"),
    ({"aud": [CLIENT_ID, "other"], "azp": "other"}, "nicht für Zäme"),
    ({"aud": ["other-client", CLIENT_ID]}, "nicht für Zäme"),     # an extra audience without azp
    ({"exp": int(time.time()) - 3600}, "abgelaufen"),
    ({"nbf": int(time.time()) + 3600}, "noch nicht gültig"),
    ({"iat": int(time.time()) - 7200}, "zu alt"),
    ({"alg": "none"}, "nicht sicher signiert"),
    ({"alg": "HS256"}, "nicht sicher signiert"),
    ({"kid": "unknown"}, "lässt sich nicht prüfen"),
    ({"key": OTHER_RSA}, "ungültig"),                        # a valid kid, but signed with another key
    ({"alg": "ES256", "kid": "rsa-1"}, "lässt sich nicht prüfen"),   # key type and algorithm differ
])
def test_id_token_is_validated_fully(app, demo, idp, claims, text):
    link(demo)
    r = flow(Client(app), idp, **claims)
    assert r.status_code == 422, r.text
    assert text in r.json()["message"]


def test_audience_list_with_matching_azp_and_ec_and_ps_keys(app, demo, idp):
    link(demo)
    assert flow(Client(app), idp, aud=[CLIENT_ID, "other"], azp=CLIENT_ID).status_code == 200
    assert flow(Client(app), idp, alg="ES256").status_code == 200
    assert flow(Client(app), idp, alg="PS256").status_code == 200


def test_hs256_only_when_the_operator_allows_it(demo, idp):
    link(demo)
    app = oidc_app(demo, allow_hs256=True)
    assert flow(Client(app), idp, alg="HS256").status_code == 200
    assert flow(Client(app), idp, alg="none").status_code == 422


def test_unknown_kid_refetches_the_keys_once(app, demo, idp, monkeypatch):
    link(demo)
    assert flow(Client(app), idp).status_code == 200
    idp.keys.append(jwk(OTHER_RSA, "rsa-2"))                    # key rotation at the provider
    assert flow(Client(app), idp, kid="rsa-2", key=OTHER_RSA).status_code == 200
    fetches = lambda: len([r for r in idp.requests if r[1].endswith("/certs")])  # noqa: E731
    before = fetches()
    assert flow(Client(app), idp, kid="rsa-3").status_code == 422     # unknown, and fetched a moment ago:
    assert flow(Client(app), idp, kid="rsa-4").status_code == 422     # not fetched again within a minute
    assert fetches() == before
    later = time.time() + core.JWKS_REFETCH + 1
    monkeypatch.setattr(core, "now", lambda: later)
    assert flow(Client(app), idp, kid="rsa-5").status_code == 422
    assert fetches() == before + 1
    assert flow(Client(app), idp, kid="").status_code == 422          # no kid and two RSA keys: ambiguous


def test_token_endpoint_errors_name_only_the_error_code(app, demo, idp, caplog):
    link(demo)
    idp.token_status, idp.token_error = 400, "invalid_grant"
    r = flow(Client(app), idp)
    assert r.status_code == 422 and "invalid_grant" in r.json()["message"]
    assert "secret detail" not in r.text and "secret detail" not in caplog.text


def test_unknown_account_is_refused_neutrally_and_logged_without_secrets(app, demo, idp, caplog):
    c = Client(app)
    code, state = idp.authorize(start(c), sub="stranger")
    r = c.post("/api/auth/oidc/callback", {"code": code, "state": state})
    assert r.status_code == 403 and "keine Anmeldung möglich" in r.json()["message"]
    assert "unknown-account" in caplog.text and code not in caplog.text and state not in caplog.text
    # an inactive login and a resigned member get the same answer
    link(demo, "dario", "user-dario")
    core_users(demo).set_roles("dario", [], active=False)
    assert flow(Client(app), idp, sub="user-dario").json()["message"] == r.json()["message"]
    link(demo, "erika", "user-erika")
    from zaeme.core.members import Members
    mid = core_users(demo).get("erika")["member_id"]
    with demo.write("ausgetreten"):
        Members(demo).update(mid, {"status": "resigned"}, board=True)
    assert flow(Client(app), idp, sub="user-erika").status_code == 403


def test_a_new_login_under_an_old_name_inherits_no_link(app, demo, idp):
    core.set_link(demo, "anna", "M9999", ISSUER, "user-anna", "hosting")
    assert flow(Client(app), idp).status_code == 403


def test_match_email_links_once_only_with_a_verified_unique_address(demo, idp):
    from zaeme.core.members import Members
    users, members = core_users(demo), Members(demo)
    email = members.get(users.get("dario")["member_id"])["email"]
    off = oidc_app(demo)
    assert flow(Client(off), idp, sub="new-dario", email=email, email_verified=True).status_code == 403
    on = oidc_app(demo, match_email=True)
    assert flow(Client(on), idp, sub="new-dario", email=email, email_verified=False).status_code == 403
    assert flow(Client(on), idp, sub="new-dario", email=email.upper()).status_code == 403    # no email_verified
    r = flow(Client(on), idp, sub="new-dario", email=email.upper(), email_verified=True)
    assert r.status_code == 200 and r.json()["user"]["username"] == "dario"
    assert core.link_of(demo, "dario")["by"] == "email"
    (ev,) = log.query(demo, "oidc-linked")
    assert ev["by"] == "email" and ev["member"] == users.get("dario")["member_id"] and "sub" not in ev
    # the next login goes by the link; a second account with the same address is not linked
    assert flow(Client(on), idp, sub="new-dario").status_code == 200
    assert flow(Client(on), idp, sub="other-dario", email=email, email_verified=True).status_code == 403


def test_match_email_needs_exactly_one_login(demo, idp):
    from zaeme.core.members import Members
    users, members = core_users(demo), Members(demo)
    email = members.get(users.get("dario")["member_id"])["email"]
    erika = users.get("erika")["member_id"]
    with demo.write("gleiche Adresse (von Hand, die App lässt das nicht zu)"):
        demo.write_data(f"members/{erika}.yaml", {**members.get(erika), "email": email})
    r = flow(Client(oidc_app(demo, match_email=True)), idp, sub="x", email=email, email_verified=True)
    assert r.status_code == 403


def test_two_factor_is_still_asked(app, demo, idp):
    link(demo)
    t = Totp(demo)
    secret = t.start("anna")
    t.enable("anna", secret, 0)
    c = Client(app)
    r = flow(c, idp)
    assert r.status_code == 200 and r.json()["totp_required"] and r.json()["user"] is None
    c.csrf = r.json()["csrf"]
    assert c.get("/api/me").status_code == 401
    r = c.post("/api/auth/totp", {"code": code_at(secret, int(time.time() // 30))})
    assert r.status_code == 200 and r.json()["user"]["username"] == "anna"
    c.csrf = r.json()["csrf"]
    assert c.get("/api/me").status_code == 200
    # the session came from the provider: its logout goes there too
    assert c.post("/api/auth/logout").json()["logout_url"].startswith(ISSUER + "/logout?")


def test_logout_during_the_second_factor_ends_the_login(app, demo, idp):
    """A back-channel logout (or an unlink) while the code is asked ends the login; the
    code is not spent on a session that is already over."""
    link(demo)
    t = Totp(demo)
    secret = t.start("anna")
    t.enable("anna", secret, 0)
    c = Client(app)
    r = flow(c, idp)
    assert r.json()["totp_required"]
    c.csrf = r.json()["csrf"]
    raw = Client(app).c
    assert raw.post("/api/auth/oidc/backchannel-logout", data={"logout_token": idp.logout_token()}).json() == {"ok": True}
    r = c.post("/api/auth/totp", {"code": code_at(secret, int(time.time() // 30))})
    assert r.status_code == 401 and "erneut anmelden" in r.json()["message"]
    assert c.get("/api/session").json()["user"] is None
    # the pending step is gone: the same code again is refused too
    assert c.post("/api/auth/totp", {"code": code_at(secret, int(time.time() // 30))}).status_code == 401
    # an unlink in between does the same
    c = Client(app)
    r = flow(c, idp)
    c.csrf = r.json()["csrf"]
    core.remove_link(demo, "anna")
    assert c.post("/api/auth/totp", {"code": code_at(secret, int(time.time() // 30))}).status_code == 401


def test_password_login_off_only_for_linked_logins(demo, idp):
    link(demo)
    app = oidc_app(demo, password_login=False, label="Vereinskonto")
    assert Client(app).session().json()["oidc"] == {"label": "Vereinskonto", "password_login": False}
    c = Client(app)
    r = c.login("anna")
    assert r.status_code == 403 and "Vereinskonto" in r.json()["message"]
    assert c.login("anna", "falsch").status_code == 401        # a wrong password says nothing more
    assert Client(app).login("beat").status_code == 200       # no link: the password still works
    assert flow(Client(app), idp).status_code == 200


def test_csrf_on_start_callback_and_link(app, demo, idp):
    link(demo)
    c = Client(app)
    c.session()
    assert c.post("/api/auth/oidc/start", {}, csrf=False).status_code == 403
    code, state = idp.authorize(start(c))
    assert c.post("/api/auth/oidc/callback", {"code": code, "state": state}, csrf=False).status_code == 403
    anna = Client(app)
    anna.login("beat")
    assert anna.post("/api/me/oidc/link", {"current_password": PW}, csrf=False).status_code == 403
    assert anna.post("/api/me/oidc/unlink", {"current_password": PW}, csrf=False).status_code == 403


def test_callback_is_rate_limited(app, demo, idp):
    c = Client(app)
    for __ in range(8):
        assert c.post("/api/auth/oidc/callback", {"code": "x", "state": "y"}).status_code == 422
    assert c.post("/api/auth/oidc/callback", {"code": "x", "state": "y"}).status_code == 429


def test_routes_are_gone_while_the_module_is_off(demo, idp):
    app = oidc_app(demo, on=False)
    anna = Client(app)
    anna.login("anna")
    for path in ("/api/auth/oidc/start", "/api/auth/oidc/callback", "/api/me/oidc/link", "/api/oidc/settings/check"):
        assert anna.post(path, {}).status_code == 404, path
    assert anna.get("/api/me/oidc").status_code == 404
    assert anna.get("/api/oidc/settings").status_code == 404
    assert anna.c.post("/api/auth/oidc/backchannel-logout", data={"logout_token": "x"}).status_code == 404


# ---------------------------------------------------------------- the member's own link
def test_link_needs_the_password_and_second_factor_then_the_flow(app, demo, idp):
    beat = Client(app)
    beat.login("beat")
    mine = beat.get("/api/me/oidc").json()
    assert mine["available"] and not mine["linked"] and mine["has_password"] and mine["label"] == "id.example.ch"
    r = beat.post("/api/me/oidc/link", {"current_password": "falsch"})
    assert r.status_code == 422 and "Passwort stimmt nicht" in r.json()["message"]
    t = Totp(demo)
    secret = t.start("beat")
    t.enable("beat", secret, 0)
    r = beat.post("/api/me/oidc/link", {"current_password": PW})
    assert r.status_code == 422 and "Code" in r.json()["message"]
    r = beat.post("/api/me/oidc/link", {"current_password": PW, "code": code_at(secret, int(time.time() // 30))})
    assert r.status_code == 200
    code, state = idp.authorize(r.json()["url"], sub="user-beat")
    # another login in another browser can't finish beat's link
    r2 = beat.post("/api/auth/oidc/callback", {"code": code, "state": state})
    assert r2.status_code == 200, r2.text
    assert r2.json()["return_to"] == "/me" and "Verknüpft" in r2.json()["message"]
    assert r2.json()["user"]["username"] == "beat"
    assert beat.get("/api/me/oidc").json()["linked"]
    (ev,) = log.query(demo, "oidc-linked")
    assert ev["user"] == "beat" and ev["by"] == "member" and ev["issuer"] == "id.example.ch"
    # the export shows the link, then the provider logs beat in (and asks for the code)
    export = beat.get("/api/me/export.json").json()
    assert export["oidc_link"]["sub"] == "user-beat" and export["oidc_link"]["issuer"] == ISSUER
    r = flow(Client(app), idp, sub="user-beat")
    assert r.json()["totp_required"]
    # unlinking needs the password too
    assert beat.post("/api/me/oidc/unlink", {"current_password": "falsch"}).status_code == 422
    r = beat.post("/api/me/oidc/unlink", {"current_password": PW, "code": code_at(secret, int(time.time() // 30) + 1)})
    assert r.status_code == 200, r.text
    assert not beat.get("/api/me/oidc").json()["linked"] and log.query(demo, "oidc-unlinked", user="beat")
    assert flow(Client(app), idp, sub="user-beat").status_code == 403


def test_an_account_links_to_one_login_only(app, demo, idp):
    link(demo, "anna", "user-x")
    beat = Client(app)
    beat.login("beat")
    code, state = idp.authorize(beat.post("/api/me/oidc/link", {"current_password": PW}).json()["url"], sub="user-x")
    r = beat.post("/api/auth/oidc/callback", {"code": code, "state": state})
    assert r.status_code == 422 and "anderen Login" in r.json()["message"]


def test_link_flow_must_end_in_the_same_login(app, demo, idp):
    beat = Client(app)
    beat.login("beat")
    url = beat.post("/api/me/oidc/link", {"current_password": PW}).json()["url"]
    beat.csrf = beat.post("/api/auth/logout").json()["csrf"]
    beat.login("carla")
    code, state = idp.authorize(url, sub="user-beat")
    assert beat.post("/api/auth/oidc/callback", {"code": code, "state": state}).status_code == 422
    assert core.link_of(demo, "beat") is None and core.link_of(demo, "carla") is None


def test_forgetting_the_member_removes_the_link(app, demo, idp):
    from zaeme.modules.oidc import hooks
    link(demo, "dario", "user-dario")
    mid = core_users(demo).get("dario")["member_id"]

    class Ctx:
        repo = demo
    after = hooks.forget_member(Ctx, mid)
    assert core.link_of(demo, "dario")                   # .zaeme/: only after the deletion's commit
    after()
    assert core.link_of(demo, "dario") is None


# ---------------------------------------------------------------- logout
def test_rp_initiated_logout_and_back_channel_logout(app, demo, idp):
    link(demo)
    c = Client(app)
    r = flow(c, idp)
    c.csrf = r.json()["csrf"]
    out = c.post("/api/auth/logout").json()
    q = parse_qs(urlsplit(out["logout_url"]).query)
    assert q["post_logout_redirect_uri"] == ["http://localhost/"] and q["client_id"] == [CLIENT_ID] and q["id_token_hint"]
    # a password login has no provider logout
    beat = Client(app)
    beat.login("beat")
    assert "logout_url" not in beat.post("/api/auth/logout").json()
    # back-channel: the provider ends anna's session (no cookie, no CSRF token)
    c = Client(app)
    c.csrf = flow(c, idp).json()["csrf"]
    assert c.get("/api/me").status_code == 200
    raw = Client(app).c
    assert raw.post("/api/auth/oidc/backchannel-logout", data={"logout_token": "kaputt"}).status_code == 400
    wrong = idp.logout_token(events=None)
    assert raw.post("/api/auth/oidc/backchannel-logout", data={"logout_token": wrong}).status_code == 400
    id_token = idp.id_token("n", "user-anna")                    # an ID token is no logout token
    assert raw.post("/api/auth/oidc/backchannel-logout", data={"logout_token": id_token}).status_code == 400
    other = idp.logout_token(sid="sid-someone-else", sub=None)
    assert raw.post("/api/auth/oidc/backchannel-logout", data={"logout_token": other}).status_code == 200
    assert c.get("/api/me").status_code == 200
    r = raw.post("/api/auth/oidc/backchannel-logout", data={"logout_token": idp.logout_token()})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert c.get("/api/me").status_code == 401
    # by sub alone: every session of that account
    c1, c2 = Client(app), Client(app)
    c1.csrf, c2.csrf = flow(c1, idp).json()["csrf"], flow(c2, idp).json()["csrf"]
    raw.post("/api/auth/oidc/backchannel-logout", data={"logout_token": idp.logout_token(sid=None)})
    assert c1.get("/api/me").status_code == 401 and c2.get("/api/me").status_code == 401


def test_a_session_in_use_outlives_its_login_time(app, demo, idp, monkeypatch):
    """The cookie's age slides with each request, so the OIDC session's entry counts from its
    last use: another OIDC login after session_max_age since this login must not end it."""
    link(demo)
    c = Client(app)
    c.csrf = flow(c, idp).json()["csrf"]
    t0, max_age = time.time(), app.state.config.session_max_age
    for step in range(1, 4):                  # used every half max_age, longer than max_age in all
        monkeypatch.setattr(core, "now", lambda s=step: t0 + s * max_age / 2)
        assert c.get("/api/me").status_code == 200
    # another OIDC login prunes old entries: this one was used a moment ago and stays
    core.register_session(demo, app.state.config, "beat", {"iss": ISSUER, "sub": "user-beat"}, "tok")
    assert c.get("/api/me").status_code == 200
    # entries unused for longer than the cookie lives go with the next OIDC login
    monkeypatch.setattr(core, "now", lambda: t0 + 2.5 * max_age + core.SEEN_EVERY + 60)
    core.register_session(demo, app.state.config, "dario", {"iss": ISSUER, "sub": "user-dario"}, "tok")
    assert [v["user"] for v in json.loads((demo.local / core.SESSIONS).read_text()).values()] == ["dario"]


# ---------------------------------------------------------------- network rules
def test_network_rules_http_private_and_redirects(demo, idp, monkeypatch):
    switch_on(demo, "oidc")
    link(demo)
    http = make_app(demo.path, secret_key=KEY, oidc={**ENV, "issuer": "http://id.example.ch/realms/verein"})
    r = Client(http).post("/api/auth/oidc/start", {})
    assert r.status_code == 422 and "https" in r.json()["message"]
    idp.address = "10.1.2.3"
    Provider.install(idp, monkeypatch)
    r = Client(oidc_app(demo)).post("/api/auth/oidc/start", {})
    assert r.status_code == 422 and "privaten Netz" in r.json()["message"]
    assert flow(Client(oidc_app(demo, allow_private=True)), idp).status_code == 200
    idp.address = "93.184.216.34"
    Provider.install(idp, monkeypatch)
    (demo.local / core.CACHE).unlink()
    idp.redirect_discovery = True
    r = Client(oidc_app(demo)).post("/api/auth/oidc/start", {})
    assert r.status_code == 422 and "weiter" in r.json()["message"]
    idp.redirect_discovery = False
    idp.discovery_extra = {"issuer": "https://other.example.ch"}
    r = Client(oidc_app(demo)).post("/api/auth/oidc/start", {})
    assert r.status_code == 422 and "anders als eingerichtet" in r.json()["message"]
    idp.discovery_extra = {"token_endpoint": "http://id.example.ch/token"}
    assert Client(oidc_app(demo)).post("/api/auth/oidc/start", {}).status_code == 422


def test_without_a_public_address_the_login_says_so(demo, idp):
    switch_on(demo, "oidc")
    app = make_app(demo.path, secret_key=KEY, oidc=ENV)
    c = Client(app)
    c.c.base_url = "http://verein.example.ch"
    c.session()
    r = c.post("/api/auth/oidc/start", {})
    assert r.status_code == 422 and "ZAEME_BASE_URL" in r.json()["message"]


def test_return_to_stays_inside_the_app():
    assert core.safe_return("/members") == "/members"
    for bad in ("https://evil.example.org", "//evil.example.org", "/\\evil", "members", "/login/oidc?x", ""):
        assert core.safe_return(bad) == "/"


# ---------------------------------------------------------------- the board's page
def board_body(**kw):
    return {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": SECRET, "current_password": PW, **kw}


def test_settings_page_permissions_and_csrf(demo, idp):
    switch_on(demo, "oidc")
    app = make_app(demo.path, secret_key=KEY)
    for name in ("beat", "carla", "dario"):
        c = Client(app)
        c.login(name)
        assert c.get("/api/oidc/settings").status_code == 403
        assert c.put("/api/oidc/settings", board_body()).status_code == 403
        assert c.post("/api/oidc/settings/remove", {"current_password": PW}).status_code == 403
        assert c.post("/api/oidc/settings/check").status_code == 403
    anna = Client(app)
    anna.login("anna")
    assert anna.put("/api/oidc/settings", board_body(), csrf=False).status_code == 403
    assert Client(app).get("/api/oidc/settings").status_code == 401


def test_board_sets_up_the_client_secret_write_only(demo, idp, caplog):
    switch_on(demo, "oidc")
    app = make_app(demo.path, secret_key=KEY)
    anna = Client(app)
    anna.login("anna")
    out = anna.get("/api/oidc/settings").json()
    assert out["client"] is None and out["redirect_uri"] == "http://localhost/login/oidc"
    assert out["backchannel_logout_uri"] == "http://localhost/api/auth/oidc/backchannel-logout"
    assert anna.put("/api/oidc/settings", board_body(current_password="falsch")).status_code == 422
    r = anna.put("/api/oidc/settings", board_body(issuer="https://nope.example.ch"))
    assert r.status_code == 422 and "nicht erreichbar" in r.json()["message"]       # discovery checked before saving
    r = anna.put("/api/oidc/settings", board_body(label="Vereinskonto", match_email=True))
    assert r.status_code == 200, r.text
    client = anna.get("/api/oidc/settings").json()["client"]
    assert client["secret_set"] and client["managed"] == "" and client["button"] == "Vereinskonto"
    assert client["auth_method"] == "client_secret_basic"
    raw = (demo.local / core.FILE).read_text()
    assert SECRET not in raw and oct((demo.local / core.FILE).stat().st_mode & 0o777) == "0o600"
    assert anna.post("/api/oidc/settings/check").json()["ok"]
    # an empty secret keeps it, for the same provider only
    assert anna.put("/api/oidc/settings", board_body(client_secret="")).status_code == 200
    assert core.load(demo, app.state.config).client_secret == SECRET
    r = anna.put("/api/oidc/settings", board_body(client_secret="", client_id="other"))
    assert r.status_code == 422 and "neu eingeben" in r.json()["message"]
    # the login works with the stored client
    link(demo)
    assert flow(Client(app), idp).status_code == 200
    (ev,) = log.query(demo, "oidc-configured")[:1]
    assert ev["user"] == "anna" and ev["issuer"] == "id.example.ch"
    every = json.dumps(anna.get("/api/oidc/settings").json()) + anna.get("/api/me/export.json").text
    every += Client(app).session().text + caplog.text
    every += subprocess.run(["git", "log", "-p", "--all"], cwd=demo.path, capture_output=True, text=True).stdout
    every += "".join(p.read_text() for p in (demo.path / "log").glob("*.jsonl"))
    assert SECRET not in every
    r = anna.post("/api/oidc/settings/remove", {"current_password": PW})
    assert r.status_code == 200 and core.load(demo, app.state.config) is None
    assert Client(app).session().json()["oidc"] is None


def test_board_page_is_read_only_for_a_managed_client(demo, idp):
    app = oidc_app(demo)
    anna = Client(app)
    anna.login("anna")
    out = anna.get("/api/oidc/settings").json()
    assert out["client"]["managed"] == "env" and out["client"]["secret_set"] and SECRET not in json.dumps(out)
    r = anna.put("/api/oidc/settings", board_body())
    assert r.status_code == 422 and "Betreiber oder Hosting-Dienst" in r.json()["message"]
    assert anna.post("/api/oidc/settings/remove", {"current_password": PW}).status_code == 422
    r = anna.put("/api/admin/modules", {"modules": {"oidc": False}})
    assert r.status_code == 422 and "nicht ausschalten" in r.json()["message"]


# ---------------------------------------------------------------- hosting API
def test_hosting_configures_the_client_and_switches_the_module_on(demo, idp):
    app = make_app(demo.path, secret_key=KEY, provision_token="tok")
    raw = Client(app).c
    body = {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": SECRET, "password_login": False}
    assert raw.put("/api/instance/oidc", json=body).status_code == 401
    assert Client(make_app(demo.path)).c.put("/api/instance/oidc", json=body, headers=HOSTING).status_code == 404
    assert raw.get("/api/instance/oidc").status_code == 401
    r = raw.put("/api/instance/oidc", json=body, headers=HOSTING)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["configured"] and out["managed"] == "hosting" and out["enabled"] and out["secret_set"]
    assert out["redirect_uri"] == "http://localhost/login/oidc"
    assert SECRET not in r.text and SECRET not in raw.get("/api/instance/oidc", headers=HOSTING).text
    assert "oidc" in M.enabled(demo.settings) and log.query(demo, "oidc-configured", user="hosting")
    assert raw.put("/api/instance/oidc", json={**body, "issuer": "ftp://x"}, headers=HOSTING).status_code == 422
    # the links: set, list, refused for a second login, removed
    assert raw.put("/api/instance/oidc/links/nobody", json={"issuer": ISSUER, "sub": "s"}, headers=HOSTING).status_code == 404
    r = raw.put("/api/instance/oidc/links/anna", json={"issuer": ISSUER, "sub": "user-anna"}, headers=HOSTING)
    assert r.status_code == 200 and r.json()["member_id"] == core_users(demo).get("anna")["member_id"]
    r = raw.put("/api/instance/oidc/links/beat", json={"issuer": ISSUER, "sub": "user-anna"}, headers=HOSTING)
    assert r.status_code == 409
    assert raw.put("/api/instance/oidc/links/anna", json={"issuer": ISSUER, "sub": ""}, headers=HOSTING).status_code == 422
    links = raw.get("/api/instance/oidc/links", headers=HOSTING).json()
    assert links["version"] == 1 and [(ln["login"], ln["sub"], ln["by"], ln["active"]) for ln in links["links"]] == \
        [("anna", "user-anna", "hosting", True)]
    assert raw.get("/api/instance/oidc/links").status_code == 401
    (ev,) = log.query(demo, "oidc-linked")
    assert ev["user"] == "hosting" and ev["login"] == "anna"
    # anna signs in through the provider; her password no longer works, beat's still does
    assert flow(Client(app), idp).status_code == 200
    assert Client(app).login("anna").status_code == 403 and Client(app).login("beat").status_code == 200
    anna = Client(app)
    anna.c.cookies.update(Client(app).c.cookies)
    board = Client(app)
    board.login("beat")
    r = raw.delete("/api/instance/oidc/links/anna", headers=HOSTING)
    assert r.json() == {"login": "anna", "unlinked": True} and log.query(demo, "oidc-unlinked", user="hosting")
    assert raw.delete("/api/instance/oidc/links/anna", headers=HOSTING).json()["unlinked"] is False
    assert Client(app).login("anna").status_code == 200
    # the hosting service removes its client; the board can't switch the module off while it is managed
    raw.put("/api/instance/oidc", json=body, headers=HOSTING)
    admin = Client(app)
    admin.login("anna")
    assert admin.put("/api/admin/modules", {"modules": {"oidc": False}}).status_code == 422
    r = raw.delete("/api/instance/oidc", headers=HOSTING)
    assert r.json()["configured"] is False and core.load(demo, app.state.config) is None


def test_a_new_link_ends_the_sessions_of_the_replaced_account(demo, idp):
    """The hosting service replaces anna's link (a reassigned or compromised account):
    the old account's sessions end, as with an unlink; the same link again ends nothing."""
    app = oidc_app(demo)
    raw = Client(app).c
    put = lambda sub: raw.put("/api/instance/oidc/links/anna", json={"issuer": ISSUER, "sub": sub}, headers=HOSTING)
    assert put("sub-old").status_code == 200
    old = Client(app)
    old.csrf = flow(old, idp, sub="sub-old").json()["csrf"]
    assert old.get("/api/me").status_code == 200
    beat = Client(app)
    beat.login("beat")
    assert put("sub-old").status_code == 200                      # unchanged: the session stays
    assert old.get("/api/me").status_code == 200
    assert put("sub-new").status_code == 200
    assert old.get("/api/me").status_code == 401
    assert not any(v.get("sub") == "sub-old" for v in core._read(demo, core.SESSIONS).values())
    assert flow(Client(app), idp, sub="sub-old").status_code == 403
    new = Client(app)
    new.csrf = flow(new, idp, sub="sub-new").json()["csrf"]
    assert new.get("/api/me").status_code == 200 and beat.get("/api/me").status_code == 200


def test_member_relinking_keeps_the_own_session(app, demo, idp):
    """The member links their own login to another account; the session they do it in
    stays, another session of the old account ends."""
    link(demo, "anna", "user-anna")
    anna, other = Client(app), Client(app)
    anna.csrf = flow(anna, idp).json()["csrf"]
    other.csrf = flow(other, idp).json()["csrf"]
    r = anna.post("/api/me/oidc/link", {"current_password": PW})
    assert r.status_code == 200, r.text
    code, state = idp.authorize(r.json()["url"], sub="user-anna-2")
    r = anna.post("/api/auth/oidc/callback", {"code": code, "state": state})
    assert r.status_code == 200 and "Verknüpft" in r.json()["message"]
    assert core.link_of(demo, "anna")["sub"] == "user-anna-2"
    assert anna.get("/api/me").status_code == 200 and other.get("/api/me").status_code == 401


def test_a_link_race_still_answers_409(demo, idp, monkeypatch):
    """The account was linked to another login after the route's check: still 409, not 422."""
    app = oidc_app(demo)
    link(demo, "beat", "dup")
    monkeypatch.setattr(core, "find", lambda *a, **kw: None)
    r = Client(app).c.put("/api/instance/oidc/links/anna", json={"issuer": ISSUER, "sub": "dup"}, headers=HOSTING)
    assert r.status_code == 409 and "beat" in r.text
    assert core.link_of(demo, "anna") is None


def test_hosting_api_is_refused_while_the_operator_configures_it(demo, idp):
    app = oidc_app(demo)
    r = Client(app).c.put("/api/instance/oidc", json={"issuer": ISSUER, "client_id": "x"}, headers=HOSTING)
    assert r.status_code == 409
    assert Client(app).c.get("/api/instance/oidc", headers=HOSTING).json()["managed"] == "env"


def test_provisioning_with_client_and_link_needs_no_password(tmp_path, idp):
    app = make_app(tmp_path / "new", secret_key=KEY, provision_token="tok")
    payload = {"name": "Neuer Verein", "first_name": "Ana", "last_name": "Neu", "username": "ana",
               "oidc": {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": SECRET, "password_login": False},
               "oidc_link": {"issuer": ISSUER, "sub": "hosted-ana"}}
    raw = Client(app).c
    r = raw.post("/api/instance/provision", json=payload, headers=HOSTING)
    assert r.status_code == 201, r.text
    assert SECRET not in r.text
    assert raw.get("/api/instance").json()["hosting_api"] == 1
    c = Client(app)
    r = flow(c, idp, sub="hosted-ana")
    assert r.status_code == 200 and r.json()["user"]["username"] == "ana" and "admin" in r.json()["user"]["roles"]
    bad = {**payload, "oidc_link": {"issuer": ISSUER, "sub": ""}}
    app2 = make_app(tmp_path / "other", secret_key=KEY, provision_token="tok")
    assert Client(app2).c.post("/api/instance/provision", json=bad, headers=HOSTING).status_code == 422
    assert not (tmp_path / "other" / "settings.yaml").exists()
    # a client authentication that needs a secret, without one: refused before anything is created
    bad = {**payload, "oidc": {"issuer": ISSUER, "client_id": CLIENT_ID, "token_auth": "client_secret_post"}}
    assert Client(app2).c.post("/api/instance/provision", json=bad, headers=HOSTING).status_code == 422
    assert not (tmp_path / "other" / "settings.yaml").exists()


def test_member_without_password_cannot_unlink(tmp_path, idp):
    app = make_app(tmp_path / "new", secret_key=KEY, provision_token="tok")
    payload = {"name": "V", "first_name": "Ana", "last_name": "Neu", "username": "ana",
               "oidc": {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": SECRET},
               "oidc_link": {"issuer": ISSUER, "sub": "hosted-ana"}}
    assert Client(app).c.post("/api/instance/provision", json=payload, headers=HOSTING).status_code == 201
    c = Client(app)
    c.csrf = flow(c, idp, sub="hosted-ana").json()["csrf"]
    mine = c.get("/api/me/oidc").json()
    assert mine["linked"] and not mine["has_password"] and mine["by"] == "hosting"
    r = c.post("/api/me/oidc/unlink", {"current_password": ""})
    assert r.status_code == 422 and "kein Passwort" in r.json()["message"]


def test_public_client_without_secret_posts_its_id(demo, idp):
    link(demo)
    app = oidc_app(demo, client_secret="", token_auth="none")
    assert flow(Client(app), idp).status_code == 200
    __, __, headers, body = [r for r in idp.requests if r[1].endswith("/token")][-1]
    form = parse_qs(body.decode())
    assert "Authorization" not in headers and form["client_id"] == [CLIENT_ID] and "client_secret" not in form
    app = oidc_app(demo, token_auth="client_secret_post")
    assert flow(Client(app), idp).status_code == 200
    __, __, headers, body = [r for r in idp.requests if r[1].endswith("/token")][-1]
    assert parse_qs(body.decode())["client_secret"] == [SECRET]


def test_the_module_is_off_for_old_and_new_data(tmp_path):
    assert "oidc" not in M.enabled({})
    assert M.defaults_new()["oidc"] is False


def test_sign_helper_makes_unsigned_tokens():
    token = sign({"a": 1}, "none", None, None)
    assert token.endswith(".") and token.count(".") == 2


# ---------------------------------------------------------------- invitations of linked logins
def invite(demo, name="anna"):
    with demo.write(f"Einladung [{name}]"):
        return core_users(demo).new_invite(name)


def test_an_invitation_without_a_link_asks_for_a_password_as_before(demo, idp):
    """No provider, the module off, or a login without a link: the page is the old one."""
    token = invite(demo)
    expected = {"username": "anna", "linked": False, "provider": "", "password_login": True}
    assert Client(make_app(demo.path)).get(f"/api/auth/invite/{token}").json() == expected
    link(demo)
    assert Client(oidc_app(demo, on=False)).get(f"/api/auth/invite/{token}").json() == expected
    app = oidc_app(demo, password_login=False, label="Vereinskonto")
    other = invite(demo, "beat")
    assert Client(app).get(f"/api/auth/invite/{other}").json() == {**expected, "username": "beat"}
    r = Client(app).post(f"/api/auth/invite/{other}", {"password": "Beat-Passwort-1", "password2": "Beat-Passwort-1"})
    assert r.status_code == 200 and Client(app).login("beat", "Beat-Passwort-1").status_code == 200


def test_a_linked_invitation_with_password_login_on_offers_an_optional_password(demo, idp):
    link(demo)
    app = oidc_app(demo, label="Vereinskonto")
    token = invite(demo)
    assert Client(app).get(f"/api/auth/invite/{token}").json() == {
        "username": "anna", "linked": True, "provider": "Vereinskonto", "password_login": True}
    # signing in with the provider leaves the link: it is the way to the fallback password
    assert flow(Client(app), idp).status_code == 200
    c = Client(app)
    assert c.get(f"/api/auth/invite/{token}").json()["linked"]
    r = c.post(f"/api/auth/invite/{token}", {"password": "Anna-Ersatz-123", "password2": "Anna-Ersatz-123"})
    assert r.status_code == 200
    assert Client(app).login("anna", "Anna-Ersatz-123").status_code == 200
    assert c.get(f"/api/auth/invite/{token}").status_code == 404   # used up by the password


def test_a_linked_invitation_with_password_login_off_sets_no_password(demo, idp):
    link(demo)
    app = oidc_app(demo, password_login=False, label="Vereinskonto")
    token = invite(demo)
    before = core_users(demo).get("anna")["password_hash"]
    c = Client(app)
    assert c.get(f"/api/auth/invite/{token}").json() == {
        "username": "anna", "linked": True, "provider": "Vereinskonto", "password_login": False}
    body = {"password": "Anna-Neu-12345", "password2": "Anna-Neu-12345"}
    r = c.post(f"/api/auth/invite/{token}", body)
    assert r.status_code == 409 and "Vereinskonto" in r.json()["message"] and "nicht festlegen" in r.json()["message"]
    r = c.post(f"/api/auth/invite/{token}", body, headers={"Accept-Language": "en"})
    assert r.status_code == 409
    assert r.json()["message"] == "This login signs in with Vereinskonto. A password for Zäme can't be set for it."
    assert core_users(demo).get("anna")["password_hash"] == before
    # the link still leads to the provider until the first sign-in there, which uses it up (one commit)
    assert c.get(f"/api/auth/invite/{token}").status_code == 200
    assert flow(Client(app), idp).status_code == 200
    assert c.get(f"/api/auth/invite/{token}").status_code == 404
    assert "invite" not in core_users(demo).get("anna")
    subject = demo.git("log", "-1", "--format=%s").strip()
    assert subject == "Einladungslink erledigt (Anmeldung mit OpenID Connect) [anna]"
    assert token not in demo.git("log", "-1", "-p")
    # a later sign-in has nothing to use up: no further commit
    head = demo.git("rev-parse", "HEAD").strip()
    assert flow(Client(app), idp).status_code == 200
    assert demo.git("rev-parse", "HEAD").strip() == head


def test_with_two_factor_the_link_ends_after_the_code(demo, idp):
    link(demo)
    app = oidc_app(demo, password_login=False)
    t = Totp(demo)
    secret = t.start("anna")
    t.enable("anna", secret, 0)
    token = invite(demo)
    c = Client(app)
    r = flow(c, idp)
    assert r.json()["totp_required"]
    assert Client(app).get(f"/api/auth/invite/{token}").status_code == 200   # not signed in yet
    c.csrf = r.json()["csrf"]
    assert c.post("/api/auth/totp", {"code": code_at(secret, int(time.time() // 30))}).status_code == 200
    assert Client(app).get(f"/api/auth/invite/{token}").status_code == 404


def test_an_older_invitation_shows_a_link_made_later(demo, idp):
    """Members added later: the page reads the link when it is opened, not when the link was made."""
    app = oidc_app(demo, password_login=False, label="Vereinskonto")
    token = invite(demo, "beat")
    c = Client(app)
    assert not c.get(f"/api/auth/invite/{token}").json()["linked"]
    r = c.c.put("/api/instance/oidc/links/beat", json={"issuer": ISSUER, "sub": "user-beat"}, headers=HOSTING)
    assert r.status_code == 200
    assert c.get(f"/api/auth/invite/{token}").json() == {
        "username": "beat", "linked": True, "provider": "Vereinskonto", "password_login": False}
    # a member who has left can't sign in with the provider: the page doesn't send them there
    from zaeme.core.members import Members
    with demo.write("Austritt"):
        Members(demo).update("M0002", {"status": "resigned"}, board=True)
    assert not c.get(f"/api/auth/invite/{token}").json()["linked"]
    with demo.write("Wieder aktiv"):
        Members(demo).update("M0002", {"status": "active"}, board=True)
    assert c.get(f"/api/auth/invite/{token}").json()["linked"]
    # a link to a former member's login does not count for the new member under that name
    u = core_users(demo).get("beat")
    core.set_link(demo, "beat", "M9999", ISSUER, "user-beat", "hosting")
    assert u["member_id"] != "M9999"
    assert not c.get(f"/api/auth/invite/{token}").json()["linked"]


@pytest.mark.parametrize("oidc_part, linked, expected", [
    ({"password_login": False}, True, {"invite_needed": False, "password_login": False}),
    ({"password_login": True}, True, {"invite_needed": False, "password_login": True}),
    ({}, True, {"invite_needed": False, "password_login": True}),            # zäme's default: password login on
    (None, True, {"invite_needed": True, "password_login": True}),            # a link, but no client yet
    ({"password_login": False}, False, {"invite_needed": True, "password_login": True}),
])
def test_provisioning_says_whether_the_invitation_is_needed(tmp_path, idp, oidc_part, linked, expected):
    app = make_app(tmp_path / "new", secret_key=KEY, provision_token="tok")
    payload = {"name": "Neuer Verein", "first_name": "Ana", "last_name": "Neu", "username": "ana"}
    if oidc_part is not None:
        payload["oidc"] = {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": SECRET, **oidc_part}
    if linked:
        payload["oidc_link"] = {"issuer": ISSUER, "sub": "hosted-ana"}
    r = Client(app).c.post("/api/instance/provision", json=payload, headers=HOSTING)
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["invite_link"].startswith("http://localhost/invite/")   # always there, for older services
    assert {k: out[k] for k in expected} == expected
    token = out["invite_link"].rsplit("/", 1)[-1]
    info = Client(app).get(f"/api/auth/invite/{token}").json()
    assert info["linked"] == (not expected["invite_needed"])
    assert info["password_login"] == expected["password_login"]


def test_provisioning_without_a_provider_needs_the_invitation(tmp_path):
    app = make_app(tmp_path / "new", provision_token="tok")
    r = Client(app).c.post("/api/instance/provision", headers=HOSTING,
                           json={"name": "V", "first_name": "Ana", "last_name": "Neu", "username": "ana"})
    assert r.status_code == 201 and r.json()["invite_needed"] and r.json()["password_login"]


def test_without_a_public_address_the_invitation_asks_for_a_password(tmp_path, idp):
    """The provider's sign-in needs ZAEME_BASE_URL (or this computer): without it a link can't be
    used, so the answer and the page don't send the person there."""
    from fastapi.testclient import TestClient
    app = make_app(tmp_path / "new", secret_key=KEY, provision_token="tok")
    raw = TestClient(app, base_url="https://verein.example.ch")
    payload = {"name": "V", "first_name": "Ana", "last_name": "Neu", "username": "ana",
               "oidc": {"issuer": ISSUER, "client_id": CLIENT_ID, "client_secret": SECRET},
               "oidc_link": {"issuer": ISSUER, "sub": "hosted-ana"}}
    r = raw.post("/api/instance/provision", json=payload, headers=HOSTING)
    assert r.status_code == 201 and r.json()["invite_needed"] and r.json()["password_login"]
    token = r.json()["invite_link"].rsplit("/", 1)[-1]
    assert not raw.get(f"/api/auth/invite/{token}").json()["linked"]
    # with the public address the same link leads to the provider
    app = make_app(tmp_path / "new", secret_key=KEY, provision_token="tok", base_url="https://verein.example.ch")
    assert TestClient(app, base_url="https://verein.example.ch").get(f"/api/auth/invite/{token}").json()["linked"]


def test_a_link_that_cant_sign_in_with_password_login_off_is_a_dead_end(demo, idp):
    """A member who has left (or a broken client): the provider refuses them and so does the
    password; the page says to ask the board, and no password is stored."""
    from zaeme.core.members import Members
    link(demo, "beat", "user-beat")
    app = oidc_app(demo, password_login=False, label="Vereinskonto")
    token = invite(demo, "beat")
    with demo.write("Austritt"):
        Members(demo).update("M0002", {"status": "resigned"}, board=True)
    c = Client(app)
    assert c.get(f"/api/auth/invite/{token}").json() == {
        "username": "beat", "linked": False, "provider": "Vereinskonto", "password_login": False}
    r = c.post(f"/api/auth/invite/{token}", {"password": "Beat-Passwort-1", "password2": "Beat-Passwort-1"})
    assert r.status_code == 409
