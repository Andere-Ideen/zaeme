"""Two-factor login (offered, never required)."""

import time

from conftest import Client, make_app
from zaeme.core import totp as T
from zaeme.core.totp import Totp


def test_rfc6238_test_vector():
    # RFC 6238, appendix B, SHA-1 secret "12345678901234567890", T = 59 s -> 94287082 (8 digits)
    import base64
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert T.code_at(secret, 59 // 30) == "287082"            # the same value, 6 digits
    assert T.matching_step(secret, "287 082", now=59) == 1
    assert T.matching_step(secret, "000000", now=59) is None


def _now_code(secret, offset=0):
    return T.code_at(secret, int(time.time() // T.PERIOD) + offset)


def test_setup_login_with_code_and_recovery_and_switch_off(client_for, demo):
    beat = client_for("beat")
    assert beat.get("/api/me/totp").json() == {"enabled": False, "recovery_left": 0}
    started = beat.post("/api/me/totp/start").json()
    assert started["uri"].startswith("otpauth://totp/") and started["qr_svg"].lstrip().startswith("<")
    secret = started["secret"].replace(" ", "")
    assert beat.post("/api/me/totp/confirm", {"code": "000000"}).status_code == 422
    r = beat.post("/api/me/totp/confirm", {"code": _now_code(secret)})
    assert r.status_code == 200, r.text
    codes = r.json()["recovery_codes"]
    assert len(codes) == 8
    # the secret never goes into git, the switch does (event log)
    assert secret not in demo.git("log", "-p", "-3")
    assert any("totp-enabled" in f.read_text() for f in (demo.path / "log").glob("*.jsonl"))

    c = Client(make_app(demo.path))
    first = c.login("beat")
    assert first.status_code == 200 and first.json()["totp_required"] and first.json()["user"] is None
    assert c.get("/api/finance").status_code == 401                       # no session yet
    assert c.post("/api/auth/totp", {"code": "123456"}).status_code == 401
    # a code from the next step; the same text again below (a new 30 s step between the two
    # requests would otherwise give a new, unused code)
    next_code = _now_code(secret, 1)
    ok = c.post("/api/auth/totp", {"code": next_code})
    assert ok.status_code == 200 and ok.json()["user"]["username"] == "beat"
    c.csrf = ok.json()["csrf"]
    assert c.get("/api/finance").status_code == 200

    # a code works once; a recovery code works once
    c2 = Client(make_app(demo.path))
    c2.login("beat")
    assert c2.post("/api/auth/totp", {"code": next_code}).status_code == 401
    assert c2.post("/api/auth/totp", {"code": codes[0]}).status_code == 200
    c3 = Client(make_app(demo.path))
    c3.login("beat")
    assert c3.post("/api/auth/totp", {"code": codes[0]}).status_code == 401
    assert Totp(demo).recovery_left("beat") == 7

    assert beat.post("/api/me/totp/disable", {"password": "falsch-falsch-1", "code": codes[1]}).status_code == 422
    assert beat.post("/api/me/totp/disable", {"password": "demo-passwort-1"}).status_code == 422   # no code: the password alone does not switch it off
    assert beat.post("/api/me/totp/disable", {"password": "demo-passwort-1", "code": codes[1]}).status_code == 200
    assert "totp_required" not in Client(make_app(demo.path)).login("beat").json()


def test_admin_resets_a_lost_second_factor(client_for, demo):
    Totp(demo).start("dario")
    secret = Totp(demo)._load()["dario"]["pending"]
    Totp(demo).confirm("dario", _now_code(secret))
    anna = client_for("anna")
    row = next(u for u in anna.get("/api/admin/users").json()["users"] if u["username"] == "dario")
    assert row["totp"] is True
    assert client_for("beat").post("/api/admin/users/dario/totp/reset").status_code == 403
    assert anna.post("/api/admin/users/dario/totp/reset").status_code == 200
    assert not Totp(demo).enabled("dario")
    assert "user" in Client(make_app(demo.path)).login("dario").json()


def test_the_code_step_expires_and_is_rate_limited(demo):
    Totp(demo).start("carla")
    Totp(demo).confirm("carla", _now_code(Totp(demo)._load()["carla"]["pending"]))
    c = Client(make_app(demo.path))
    c.login("carla")
    codes = [c.post("/api/auth/totp", {"code": "111111"}).status_code for __ in range(9)]
    assert codes[:8] == [401] * 8 and codes[8] == 429
    assert Client(make_app(demo.path)).post("/api/auth/totp", {"code": "111111"}).status_code == 401  # no password step


def test_version_changes_with_every_switch_and_never_comes_back(repo):   # API tokens are tied to it
    t = Totp(repo)
    seen = [t.version("beat")]
    t.start("beat")
    assert t.version("beat") == seen[-1]          # setting up alone changes nothing
    for __ in range(2):
        secret = t.start("beat")
        t.enable("beat", secret, int(time.time() // T.PERIOD))
        seen.append(t.version("beat"))
        t.remove("beat")
        seen.append(t.version("beat"))
    assert len(set(seen)) == len(seen) and not t.enabled("beat") and t.users() == set()
    t.remove("beat", forget=True)
    assert t.version("beat") == "-" and "beat" not in (repo.read_json(".zaeme", T.FILE, default={}) or {})
