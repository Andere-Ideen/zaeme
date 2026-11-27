"""Module "tokens": read-only API tokens (create once, scope, expiry, revoke, never a write)."""

import datetime as dt
import json
import stat
import time

import pytest

from zaeme.core import events
from zaeme.core import totp as totp_mod
from zaeme.core.totp import Totp
from zaeme.modules.tokens import core as T

TODAY = dt.date.today()
LATER = (TODAY + dt.timedelta(days=30)).isoformat()
READ = {"members.read", "finance.read"}


def bearer(secret):
    return {"Authorization": f"Bearer {secret}"}


def make(client, name="Tabelle", scope=("finance.read",), expires=LATER):
    r = client.post("/api/tokens", {"name": name, "scope": list(scope), "expires": expires})
    assert r.status_code == 201, r.text
    return r.json()


def switch(client, **on):
    return client.put("/api/admin/modules", {"modules": on})


# ---------------------------------------------------------------- core

@pytest.mark.parametrize("name, scope, expires, message", [
    ("  ", ["finance.read"], LATER, "Namen"),
    ("x" * 61, ["finance.read"], LATER, "zu lang"),
    ("Export", [], LATER, "mindestens eine"),
    ("Export", ["finance.write"], LATER, "Leserechte"),
    ("Export", ["users.manage"], LATER, "Leserechte"),
    ("Export", ["members.read"], "morgen", "Ablaufdatum"),
    ("Export", ["members.read"], TODAY.isoformat(), "Zukunft"),
    ("Export", ["members.read"], (TODAY + dt.timedelta(days=T.MAX_DAYS + 1)).isoformat(), "höchstens"),
])
def test_check_new_refuses(name, scope, expires, message):
    with pytest.raises(ValueError, match=message):
        T.check_new(name, scope, expires, READ)


def test_check_new_only_what_the_creator_reads():
    assert T.check_new(" Kassen  buch ", ["finance.read", "finance.read"], LATER, READ) == ("Kassen buch", ["finance.read"], LATER)
    with pytest.raises(ValueError, match="Leserechte"):
        T.check_new("Liste", ["members.read"], LATER, {"finance.read"})


def test_store_only_the_hash_locally(repo):
    tokens = T.Tokens(repo)
    secret, entry = tokens.add("T1", "beat", "Tabelle", ["finance.read"], LATER)
    assert secret.startswith(T.PREFIX) and len(secret) > 40 and "hash" not in entry
    path = repo.path / ".zaeme" / T.FILE
    raw = path.read_text()
    assert secret not in raw and T._hash(secret) in raw
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert tokens.find(secret)["id"] == "T1" and tokens.find(secret + "x") is None
    assert tokens.find("") is None and tokens.find("Bearer") is None
    assert repo.git("ls-files", ".zaeme").strip() == ""   # never committed

    data = json.loads(raw)
    data["T1"]["expires"] = (TODAY - dt.timedelta(days=1)).isoformat()
    path.write_text(json.dumps(data))
    assert tokens.find(secret) is None and tokens.get("T1")   # expired: listed, but no longer valid
    data["T1"]["expires"] = TODAY.isoformat()   # valid through its expiry date
    path.write_text(json.dumps(data))
    assert tokens.find(secret)

    tokens.forget_user("anna")
    assert tokens.get("T1")
    tokens.forget_user("beat")
    assert tokens.get("T1") is None and tokens.find(secret) is None


def test_last_use_is_written_at_most_once_a_minute(repo):
    tokens = T.Tokens(repo)
    tokens.add("T1", "beat", "Tabelle", ["finance.read"], LATER)
    assert tokens.get("T1")["last_used"] is None
    tokens.touch("T1")
    first = tokens.get("T1")["last_used"]
    assert first
    tokens.touch("T1")
    assert tokens.get("T1")["last_used"] == first
    tokens.touch("T-none")   # a token revoked meanwhile: nothing happens
    assert T.personal_data(tokens, "beat") == [{"id": "T1", "name": "Tabelle", "scope": ["finance.read"],
                                                 "created": tokens.get("T1")["created"], "expires": LATER,
                                                 "last_used": first, "ended": None}]


def test_granted_never_widens():
    assert T.granted({"scope": ["finance.read", "finance.write", "users.manage"]}) == {"finance.read"}
    assert T.granted({}) == set()


# ---------------------------------------------------------------- API

def test_create_shows_the_token_once_and_logs_it(client_for, demo):
    beat = client_for("beat")
    res = make(beat, scope=["finance.read", "members.read"])
    secret, token = res["secret"], res["token"]
    assert secret.startswith("zaeme_") and "nur dieses eine Mal" in res["message"]
    assert token["state"] == "active" and token["mine"] and token["user"] == "beat"
    assert [s["key"] for s in token["scope"]] == ["members.read", "finance.read"]
    assert demo.history()[0]["subject"] == f"API-Token {token['id']} erstellt [beat]"
    (e,) = events.query(demo, T.EVENT_CREATED)
    assert e["token"] == token["id"] and e["user"] == "beat" and e["scope"] == ["finance.read", "members.read"]
    assert secret not in json.dumps(e)
    for f in (demo.path / "log").glob("*.jsonl"):
        assert secret not in f.read_text()
    listed = beat.get("/api/tokens").json()
    assert [t["id"] for t in listed["rows"]] == [token["id"]] and secret not in json.dumps(listed)
    assert {s["key"] for s in listed["scopes"]} == READ and not listed["all"] and listed["max_days"] == T.MAX_DAYS


def test_a_token_reads_its_scope_and_nothing_else(client_for):
    beat = client_for("beat")
    fin = make(beat, scope=["finance.read"])["secret"]
    both = make(beat, "Beides", scope=["finance.read", "members.read"])["secret"]
    anon = client_for()
    assert anon.get("/api/finance/journal", headers=bearer(fin)).status_code == 200
    assert anon.get("/api/finance/reports", headers=bearer(fin)).status_code == 200
    assert anon.get("/api/invoices", headers=bearer(fin)).status_code == 200
    assert anon.get("/api/members", headers=bearer(fin)).status_code == 403
    r = anon.get("/api/members", headers=bearer(both))
    assert r.status_code == 200 and r.json()["rows"]
    assert anon.get("/api/members/export.csv", headers=bearer(both)).status_code == 200
    # what the scope can't hold, routes that only ask for a login (own data), the token list itself
    for url in ("/api/admin/users", "/api/finance/close", "/api/me", "/api/dashboard", "/api/session",
                "/api/tokens", "/api/me/export.json", "/api/meetings", "/api/expenses/mine"):
        assert anon.get(url, headers=bearer(both)).status_code == 403, url


def test_a_token_never_writes(client_for, demo):
    beat = client_for("beat")
    secret = make(beat, scope=["finance.read", "members.read"])["secret"]
    head = demo.history()[0]
    anon = client_for()
    assert anon.c.post("/api/members", json={"first_name": "X", "last_name": "Y"}, headers=bearer(secret)).status_code == 403
    assert anon.c.post("/api/tokens", json={"name": "n", "scope": ["finance.read"], "expires": LATER},
                       headers=bearer(secret)).status_code == 403
    assert anon.c.put("/api/admin/modules", json={"modules": {}}, headers=bearer(secret)).status_code == 403
    assert anon.c.delete("/api/members/M0004", headers=bearer(secret)).status_code == 403
    assert anon.c.post("/api/auth/logout", headers=bearer(secret)).status_code == 403
    # a session's CSRF token alongside does not help either: with a token, a write is refused
    csrf = beat.session().json()["csrf"]
    r = beat.c.post("/api/members", json={"first_name": "X", "last_name": "Y"},
                    headers={"X-CSRF-Token": csrf, **bearer(secret)})
    assert r.status_code == 403
    assert demo.history()[0] == head


def test_with_a_token_the_session_does_not_count(client_for):
    secret = make(client_for("beat"))["secret"]
    anna = client_for("anna")   # admin, logged in
    assert anna.get("/api/admin/users").status_code == 200
    assert anna.get("/api/admin/users", headers=bearer(secret)).status_code == 403
    assert anna.get("/api/members", headers=bearer(secret)).status_code == 403   # beat's token: finance only


def test_invalid_expired_and_revoked_tokens(client_for, demo):
    beat = client_for("beat")
    res = make(beat)
    secret, tid = res["secret"], res["token"]["id"]
    anon = client_for()
    r = anon.get("/api/finance/journal", headers=bearer("zaeme_wrong"))
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer" and "ungültig" in r.json()["message"]
    assert anon.get("/api/finance/journal", headers={"Authorization": "Basic abc"}).status_code == 401  # not a token: no login
    assert anon.get("/api/finance/journal", headers=bearer(secret)).status_code == 200
    assert beat.get("/api/tokens").json()["rows"][0]["last_used"]

    path = demo.path / ".zaeme" / T.FILE
    data = json.loads(path.read_text())
    good = data[tid]["expires"]
    data[tid]["expires"] = (TODAY - dt.timedelta(days=1)).isoformat()
    path.write_text(json.dumps(data))
    assert anon.get("/api/finance/journal", headers=bearer(secret)).status_code == 401
    assert beat.get("/api/tokens").json()["rows"][0]["state"] == "expired"
    data[tid]["expires"] = good
    path.write_text(json.dumps(data))

    assert beat.delete(f"/api/tokens/{tid}").status_code == 200
    assert anon.get("/api/finance/journal", headers=bearer(secret)).status_code == 401
    assert beat.get("/api/tokens").json()["rows"] == []
    assert demo.history()[0]["subject"] == f"API-Token {tid} widerrufen [beat]"
    (e,) = events.query(demo, T.EVENT_REVOKED)
    assert e["token"] == tid and e["owner"] == "beat" and e["user"] == "beat"
    assert beat.delete(f"/api/tokens/{tid}").status_code == 404


def test_losing_the_role_or_the_login_ends_the_token_for_good(client_for):
    beat, anna = client_for("beat"), client_for("anna")
    secret = make(beat, scope=["finance.read", "members.read"])["secret"]
    kept = make(anna, "Anna")["secret"]
    anon = client_for()
    # beat keeps only the member role (no tokens.manage): the token ends, and stays ended
    assert anna.put("/api/admin/users/beat", {"roles": ["member"], "active": True}).status_code == 200
    assert anon.get("/api/finance/journal", headers=bearer(secret)).status_code == 401
    states = {t["user"]: t["state"] for t in anna.get("/api/tokens").json()["rows"]}
    assert states == {"beat": "ended", "anna": "active"}
    assert anna.put("/api/admin/users/beat", {"roles": ["board", "treasurer"], "active": True}).status_code == 200
    assert anon.get("/api/finance/journal", headers=bearer(secret)).status_code == 401
    assert anon.get("/api/finance/journal", headers=bearer(kept)).status_code == 200   # other logins: untouched

    # switching the login off ends a new token as well, also once it is on again
    beat = client_for("beat")
    again = make(beat)["secret"]
    assert anna.put("/api/admin/users/beat", {"roles": ["board", "treasurer"], "active": False}).status_code == 200
    assert anon.get("/api/finance/journal", headers=bearer(again)).status_code == 401
    assert {t["state"] for t in anna.get("/api/tokens").json()["rows"] if t["user"] == "beat"} == {"inactive"}
    assert anna.put("/api/admin/users/beat", {"roles": ["board", "treasurer"], "active": True}).status_code == 200
    assert anon.get("/api/finance/journal", headers=bearer(again)).status_code == 401
    assert {t["state"] for t in anna.get("/api/tokens").json()["rows"] if t["user"] == "beat"} == {"ended"}
    # a role change that keeps tokens.manage keeps the token
    third = make(client_for("beat"))["secret"]
    assert anna.put("/api/admin/users/beat", {"roles": ["treasurer"], "active": True}).status_code == 200
    assert anon.get("/api/finance/journal", headers=bearer(third)).status_code == 200


def test_the_creators_role_still_limits_the_scope(repo):
    """ctx.can() with a token: its scope, and of that only what the creator's role still allows."""
    tokens, totp = T.Tokens(repo), Totp(repo)
    user = {"username": "beat", "active": True, "roles": ["treasurer"], "password_hash": "h1"}
    secret, entry = tokens.add("T1", "beat", "x", ["finance.read"], LATER, T.binding(user, totp))
    assert T.state(tokens.find(secret), user, totp) == "active"
    assert T.state(entry, None, totp) == "inactive"
    assert T.state(entry, user | {"active": False}, totp) == "inactive"
    assert T.state(entry, user | {"roles": ["auditor"]}, totp) == "ended"        # no tokens.manage
    assert T.state(entry, user | {"password_hash": "h2"}, totp) == "ended"        # a new password
    assert T.state(entry | {"bound": ""}, user, totp) == "ended"                  # made before the binding
    assert T.state(entry | {"ended": "2026-11-25T10:00:00+01:00"}, user, totp) == "ended"
    assert T.state(entry, user, totp, TODAY + dt.timedelta(days=31)) == "expired"
    totp.enable("beat", *_pending(totp, "beat"))
    assert T.state(entry, user, totp) == "ended"                                  # two-factor switched on
    tokens.end_user("anna")
    assert not tokens.get("T1").get("ended")
    tokens.end_user("beat")
    assert tokens.get("T1")["ended"]


def _pending(totp, name):
    secret = totp.start(name)
    return secret, int(time.time() // totp_mod.PERIOD)


def _totp_on(client):
    """Switch on two-factor login for the client's login (with a valid code from the 'app')."""
    secret = client.post("/api/me/totp/start").json()["secret"].replace(" ", "")
    code = totp_mod.code_at(secret, int(time.time() // totp_mod.PERIOD))
    r = client.post("/api/me/totp/confirm", {"code": code})
    assert r.status_code == 200, r.text
    return r.json()["recovery_codes"]


def test_a_new_password_ends_the_token(client_for):
    beat, anna = client_for("beat"), client_for("anna")
    secret = make(beat)["secret"]
    anon = client_for()
    r = beat.post("/api/me/password", {"old": "demo-passwort-1", "new": "neues-passwort-2", "new2": "neues-passwort-2"})
    assert r.status_code == 200, r.text
    assert anon.get("/api/finance/journal", headers=bearer(secret)).status_code == 401
    assert beat.get("/api/tokens").json()["rows"][0]["state"] == "ended"
    fresh = make(beat)["secret"]                     # a token made after the change works
    assert anon.get("/api/finance/journal", headers=bearer(fresh)).status_code == 200
    # a password set with a link from the board (forgot password, new invitation) ends it too
    link = anna.post("/api/members/M0002/login", {}).json()["invite_link"]
    r = anon.post(f"/api/auth/invite/{link.rsplit('/', 1)[1]}", {"password": "drittes-passwort-3",
                                                                "password2": "drittes-passwort-3"})
    assert r.status_code == 200, r.text
    assert anon.get("/api/finance/journal", headers=bearer(fresh)).status_code == 401


def test_two_factor_on_off_or_reset_ends_the_token(client_for):
    beat, anna = client_for("beat"), client_for("anna")
    anon = client_for()
    before = make(beat)["secret"]
    _totp_on(beat)
    assert anon.get("/api/finance/journal", headers=bearer(before)).status_code == 401
    during = make(beat)["secret"]
    assert anon.get("/api/finance/journal", headers=bearer(during)).status_code == 200
    assert anna.post("/api/admin/users/beat/totp/reset").status_code == 200   # lost phone
    assert anon.get("/api/finance/journal", headers=bearer(during)).status_code == 401
    assert {t["state"] for t in beat.get("/api/tokens").json()["rows"]} == {"ended"}
    after = make(beat)["secret"]
    codes = _totp_on(beat)
    assert beat.post("/api/me/totp/disable", {"password": "demo-passwort-1", "code": codes[0]}).status_code == 200
    assert anon.get("/api/finance/journal", headers=bearer(after)).status_code == 401


def test_permissions_and_csrf(client_for):
    for name in ("carla", "dario"):   # auditor, member: no tokens.manage
        c = client_for(name)
        assert c.get("/api/tokens").status_code == 403
        assert c.post("/api/tokens", {"name": "x", "scope": ["finance.read"], "expires": LATER}).status_code == 403
    assert client_for().get("/api/tokens").status_code == 401
    beat = client_for("beat")
    r = beat.post("/api/tokens", {"name": "x", "scope": ["finance.read"], "expires": LATER}, csrf=False)
    assert r.status_code == 403
    r = beat.post("/api/tokens", {"name": "x", "scope": ["users.manage"], "expires": LATER})
    assert r.status_code == 422 and "Leserechte" in r.json()["message"]
    assert beat.get("/api/tokens").json()["rows"] == []


def test_admin_sees_and_revokes_every_token(client_for):
    beat, anna = client_for("beat"), client_for("anna")
    mine = make(anna, "Website")["token"]["id"]
    theirs = make(beat)["token"]["id"]
    rows = anna.get("/api/tokens").json()
    assert rows["all"] and {t["id"]: t["mine"] for t in rows["rows"]} == {mine: True, theirs: False}
    assert [t["id"] for t in beat.get("/api/tokens").json()["rows"]] == [theirs]
    assert beat.delete(f"/api/tokens/{mine}").status_code == 404     # not his to see
    assert anna.delete(f"/api/tokens/{theirs}").status_code == 200
    assert beat.get("/api/tokens").json()["rows"] == []


def test_too_many_tokens_and_failed_attempts(client_for, demo, monkeypatch):
    monkeypatch.setattr(T, "MAX_PER_LOGIN", 2)
    beat = client_for("beat")
    old = make(beat)["token"]["id"]
    make(beat)
    r = beat.post("/api/tokens", {"name": "drei", "scope": ["finance.read"], "expires": LATER})
    assert r.status_code == 422 and "Höchstens 2" in r.json()["message"]
    # an expired or ended token no longer counts toward the limit (it stays listed until revoked)
    path = demo.path / ".zaeme" / T.FILE
    data = json.loads(path.read_text())
    data[old]["expires"] = (TODAY - dt.timedelta(days=1)).isoformat()
    path.write_text(json.dumps(data))
    make(beat, "drei")
    assert beat.post("/api/tokens", {"name": "vier", "scope": ["finance.read"], "expires": LATER}).status_code == 422
    r = beat.post("/api/me/password", {"old": "demo-passwort-1", "new": "neues-passwort-2", "new2": "neues-passwort-2"})
    assert r.status_code == 200
    make(beat, "vier")
    make(beat, "fünf")
    assert len(beat.get("/api/tokens").json()["rows"]) == 5
    assert beat.post("/api/tokens", {"name": "sechs", "scope": ["finance.read"], "expires": LATER}).status_code == 422
    anon = client_for()
    codes = [anon.get("/api/finance/journal", headers=bearer(f"zaeme_guess{i}")).status_code for i in range(10)]
    assert codes[:8] == [401] * 8 and codes[-1] == 429


def test_module_off_means_no_tokens_and_back_on_they_work(client_for, demo):
    anna = client_for("anna")
    secret = make(anna)["secret"]
    anon = client_for()
    assert switch(anna, tokens=False).status_code == 200
    assert anna.get("/api/tokens").status_code == 404
    assert anna.post("/api/tokens", {"name": "x", "scope": ["finance.read"], "expires": LATER}).status_code == 404
    assert anon.get("/api/finance/journal", headers=bearer(secret)).status_code == 401
    assert "tokens.manage" not in anna.get("/api/session").json()["user"]["permissions"]
    assert all(p["key"] != "tokens.manage" for p in anna.get("/api/meta").json()["permissions"])
    assert switch(anna, tokens=True).status_code == 200
    assert anon.get("/api/finance/journal", headers=bearer(secret)).status_code == 200


def test_personal_data_export_lists_the_tokens(client_for):
    beat = client_for("beat")
    res = make(beat)
    export = beat.get("/api/me/export.json").json()
    assert [t["id"] for t in export["api_tokens"]] == [res["token"]["id"]]
    assert res["secret"] not in json.dumps(export) and "hash" not in export["api_tokens"][0]


@pytest.mark.parametrize("lang, invalid, refused", [
    ("fr", "jeton API n'est pas valable", "ne peut que lire"),
    ("it", "token API non è valido", "può soltanto leggere"),
    ("en", "API token is invalid", "can only read"),
])
def test_token_messages_follow_the_language(client_for, lang, invalid, refused):
    secret = make(client_for("beat"))["secret"]
    anon = client_for()
    r = anon.get(f"/api/finance/journal?lang={lang}", headers=bearer("zaeme_nope"))
    assert r.status_code == 401 and invalid in r.json()["message"]
    r = anon.get(f"/api/me?lang={lang}", headers=bearer(secret))
    assert r.status_code == 403 and refused in r.json()["message"]


# ---------------------------------------------------------------- routes that only need a login (read with an API token)

def _chor(anna, members):
    key = anna.post("/api/groups", {"name": "Chor"}).json()["group"]["key"]
    assert anna.put(f"/api/groups/{key}", {"members": list(members)}).status_code == 200
    return key


def test_login_routes_read_with_a_token_by_its_scope(client_for, demo):
    """Invoice view and PDF, documents, groups, assemblies and /api/meta accept a token where its
    scope covers them, with the session's own rules but never the board's managing rights."""
    anna, beat = client_for("anna"), client_for("beat")
    fin = make(anna, "Kasse", scope=["finance.read"])["secret"]
    mem = make(anna, "Liste", scope=["members.read"])["secret"]
    beats = make(beat, "Beat", scope=["members.read"])["secret"]
    anon = client_for()

    number = anna.get("/api/invoices").json()["rows"][0]["number"]
    for url in (f"/api/invoices/{number}", f"/api/invoices/{number}/pdf", f"/api/invoices/{number}/qr.svg"):
        assert anon.get(url, headers=bearer(fin)).status_code == 200, url
        assert anon.get(url, headers=bearer(mem)).status_code == 403, url      # not in its scope
    assert anon.get("/api/invoices/2099-9999", headers=bearer(fin)).status_code == 404
    view = anon.get(f"/api/invoices/{number}", headers=bearer(fin)).json()
    assert view["money"] == [] and view["member"]["name"]   # finance.write never comes with a token

    # documents: those for all members; board documents stay hidden although anna may read them
    assert {r["id"] for r in anna.get("/api/documents").json()["rows"]} == {"DOK0001", "DOK0002", "DOK0003"}
    docs = anon.get("/api/documents", headers=bearer(mem))
    assert docs.status_code == 200 and {r["id"] for r in docs.json()["rows"]} == {"DOK0001", "DOK0002"}
    assert anon.get("/api/documents/DOK0001", headers=bearer(mem)).json()["history"] == []
    assert anon.get("/api/documents/DOK0001/file", headers=bearer(mem)).status_code == 200
    assert anon.get("/api/documents/DOK0001/versions/1", headers=bearer(mem)).status_code == 200
    assert anon.get("/api/documents/DOK0003", headers=bearer(mem)).status_code == 404
    assert anon.get("/api/documents/DOK0003/file", headers=bearer(mem)).status_code == 404
    assert anon.get("/api/documents", headers=bearer(fin)).status_code == 403

    # groups: the creator's own groups, not every group (groups.manage never comes with a token)
    key = _chor(anna, members=("M0002", "M0004"))
    assert key in {g["key"] for g in anna.get("/api/groups").json()["groups"]}
    listed = anon.get("/api/groups", headers=bearer(mem)).json()
    assert key not in {g["key"] for g in listed["groups"]} and not listed["can_manage"]
    assert anon.get(f"/api/groups/{key}", headers=bearer(mem)).status_code == 403
    assert key in {g["key"] for g in anon.get("/api/groups", headers=bearer(beats)).json()["groups"]}
    detail = anon.get(f"/api/groups/{key}", headers=bearer(beats)).json()
    assert not detail["can_lead"] and not detail["can_manage"] and "candidates" not in detail
    meeting = anna.post(f"/api/groups/{key}/meetings", {"title": "Probe", "start": "2027-03-01T19:00"}).json()["meeting"]
    assert anon.get(f"/api/groups/{key}/meetings/{meeting['id']}", headers=bearer(beats)).status_code == 200
    assert anon.get(f"/api/groups/{key}/meetings/{meeting['id']}.ics", headers=bearer(beats)).status_code == 200
    assert anon.get("/api/groups", headers=bearer(fin)).status_code == 403

    # assemblies: those the members see, never one still being planned
    planned = anna.post("/api/assemblies", {"title": "Ausserordentliche GV", "start": "2027-06-01T19:00"}).json()
    pid = planned["assembly"]["id"]
    rows = anon.get("/api/assemblies", headers=bearer(mem)).json()
    assert pid not in {a["id"] for a in rows["assemblies"]} and rows["assemblies"] and not rows["can_manage"]
    assert anon.get(f"/api/assemblies/{pid}", headers=bearer(mem)).status_code == 404
    closed = next(a["id"] for a in rows["assemblies"] if a["status"] == "closed")
    detail = anon.get(f"/api/assemblies/{closed}", headers=bearer(mem)).json()
    assert detail["minutes"] and "attendees" not in detail and not detail["can_manage"]
    for url in (f"/api/assemblies/{closed}/minutes.pdf", f"/api/assemblies/{closed}/invitation.pdf",
                f"/api/assemblies/{closed}/calendar.ics"):
        assert anon.get(url, headers=bearer(mem)).status_code == 200, url
    assert anon.get(f"/api/assemblies/{closed}/attendance.pdf", headers=bearer(mem)).status_code == 403  # board only
    assert anon.get("/api/assemblies", headers=bearer(fin)).status_code == 403

    # /api/meta with any scope; the board's view of the custom fields only with members.read
    assert anon.get("/api/meta", headers=bearer(fin)).status_code == 200
    assert anon.get("/api/meta", headers=bearer(mem)).json()["currency"] == "CHF"


def test_login_routes_still_refuse_writes_and_off_modules_with_a_token(client_for, demo):
    anna = client_for("anna")
    secret = make(anna, scope=["finance.read", "members.read"])["secret"]
    head = demo.history()[0]
    anon = client_for()
    for method, url in (("post", "/api/groups"), ("put", "/api/assemblies/A2027-01"), ("post", "/api/assemblies/A2027-01/reply"),
                        ("put", "/api/documents/DOK0001"), ("post", "/api/invoices/2026-0001/payments")):
        r = getattr(anon.c, method)(url, json={}, headers=bearer(secret))
        assert r.status_code == 403, url
    assert demo.history()[0] == head
    assert switch(anna, documents=False, assembly=False).status_code == 200
    assert anon.get("/api/documents", headers=bearer(secret)).status_code == 404
    assert anon.get("/api/assemblies", headers=bearer(secret)).status_code == 404
    assert switch(anna, documents=True, assembly=True).status_code == 200
    assert anon.get("/api/documents", headers=bearer(secret)).status_code == 200
    # an ended token gets 401 on these routes too
    assert anna.post("/api/me/password", {"old": "demo-passwort-1", "new": "neues-passwort-2",
                                          "new2": "neues-passwort-2"}).status_code == 200
    assert anon.get("/api/documents", headers=bearer(secret)).status_code == 401
