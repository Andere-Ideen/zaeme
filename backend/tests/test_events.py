"""Module "events": public events with sign-up, places, waiting list, deletion of non-members' data,
and meeting series of groups (weekly / monthly) in the calendar files."""

import datetime as dt

import pytest
from conftest import Client, make_app

from zaeme.core import events as log
from zaeme.core import modules as M
from zaeme.modules.events import api as events_api
from zaeme.modules.events import core as E
from zaeme.modules.groups import core as G
from zaeme.modules.groups import ical


def _day(days: int) -> str:
    return (ical.now_local().date() + dt.timedelta(days=days)).isoformat()


def _event(client, **extra):
    body = {"title": "Sommerfest", "start": f"{_day(20)}T18:00", "end": f"{_day(20)}T23:00",
            "location": "Festplatz", "description": "Mit Grill und Musik.", "places": 5, "waitlist": True,
            "public": True, "group": "", "signup_until": ""}
    body.update(extra)
    r = client.post("/api/events", body)
    assert r.status_code == 201, r.text
    return r.json()["event"]


@pytest.fixture
def fast(monkeypatch):
    monkeypatch.setattr(events_api, "MIN_SECONDS", 0)


def _public(anon, event_id, **extra):
    token = anon.get(f"/api/public/events/{event_id}").json()["token"]
    data = {"name": "Hans Gast", "email": "hans@example.org", "people": 2, "note": "", "consent_privacy": True,
            "token": token, "website": ""}
    data.update(extra)
    return anon.post(f"/api/public/events/{event_id}", data)


# ---------------------------------------------------------------- core
def test_places_and_waiting_list_first_come_first_served(demo):
    with demo.write("Anlass"):
        ev = E.create(demo, {"title": "Kurs", "start": f"{_day(5)}T19:00", "places": 4, "waitlist": True}, "anna")
        a = E.sign_up(demo, ev, {"name": "A", "email": "a@example.org", "people": 3})
        b = E.sign_up(demo, ev, {"name": "B", "email": "b@example.org", "people": 2})       # 1 free: waits
        c = E.sign_up(demo, ev, {"name": "C", "email": "c@example.org", "people": 1})       # fits, but B was first
    assert (a["status"], b["status"], c["status"]) == ("confirmed", "waiting", "waiting")
    assert E.counts(ev, E.signups(demo, ev["id"])) == {"confirmed": 3, "waiting": 3, "signups": 3, "free": 1}
    with demo.write("Abmeldung"):
        __, moved = E.remove(demo, ev, a["id"])
    assert [r["id"] for r in moved] == [b["id"], c["id"]]
    with demo.write("Anlass ohne Warteliste"):
        full = E.create(demo, {"title": "Voll", "start": f"{_day(5)}T19:00", "places": 2}, "anna")
        E.sign_up(demo, full, {"name": "A", "email": "a@example.org", "people": 2})
    with pytest.raises(E.EventError, match="ausgebucht"):
        E.sign_up(demo, full, {"name": "B", "email": "b@example.org", "people": 1})
    with pytest.raises(E.EventError):
        E.sign_up(demo, full, {"name": "B", "email": "b@example.org", "people": E.MAX_PEOPLE + 1})


def test_a_member_does_not_take_places_ahead_of_the_waiting_list(demo):
    with demo.write("Anlass"):
        ev = E.create(demo, {"title": "Kurs", "start": f"{_day(5)}T19:00", "places": 3, "waitlist": True}, "anna")
        E.sign_up(demo, ev, {"name": "Dario", "email": "", "people": 1}, "M0004")
        waiting = E.sign_up(demo, ev, {"name": "B", "email": "b@example.org", "people": 3})
    assert waiting["status"] == "waiting" and E.free(ev, E.signups(demo, ev["id"])) == 2
    with pytest.raises(E.EventError, match="warten schon"):
        E.sign_up(demo, ev, {"people": 2}, "M0004")                     # one more place: B waits for it
    with demo.write("Weniger"):
        assert E.sign_up(demo, ev, {"people": 1, "note": "allein"}, "M0004")["note"] == "allein"   # no growth: fine


def test_more_places_move_the_waiting_list_up(demo):
    with demo.write("Anlass"):
        ev = E.create(demo, {"title": "Kurs", "start": f"{_day(5)}T19:00", "places": 1, "waitlist": True}, "anna")
        E.sign_up(demo, ev, {"name": "A", "email": "a@example.org", "people": 1})
        b = E.sign_up(demo, ev, {"name": "B", "email": "b@example.org", "people": 1})
        ev, moved = E.update(demo, ev, {"places": 2})
    assert b["status"] == "waiting" and [r["id"] for r in moved] == [b["id"]]


def test_signup_closes_at_the_deadline_and_when_cancelled(demo):
    with demo.write("Anlass"):
        ev = E.create(demo, {"title": "Kurs", "start": f"{_day(5)}T19:00",
                             "signup_until": f"{_day(1)}T12:00"}, "anna")
    later = ical.parse_local(f"{_day(2)}T08:00")
    with pytest.raises(E.EventError, match="keine Anmeldung"):
        E.sign_up(demo, ev, {"name": "A", "email": "a@example.org", "people": 1}, now=later)
    with pytest.raises(E.EventError, match="Anmeldeschluss"):
        E.update(demo, ev, {"signup_until": f"{_day(9)}T12:00"})
    with demo.write("Absage"):
        E.cancel(demo, ev)
    assert not E.is_open(ev)


def test_non_members_signups_are_deleted_after_the_event(demo):
    with demo.write("Anlass"):
        before = ical.parse_local(f"{_day(-50)}T08:00")
        ev = E.create(demo, {"title": "Konzert", "start": f"{_day(-40)}T19:00", "places": 0}, "anna")
        E.sign_up(demo, ev, {"name": "Gast", "email": "gast@example.org", "people": 3}, now=before)
        E.sign_up(demo, ev, {"name": "Dario Beispiel", "email": "dario@example.ch", "people": 1}, "M0004", now=before)
        fresh = E.create(demo, {"title": "Probe", "start": f"{_day(-3)}T19:00"}, "anna")
        E.sign_up(demo, fresh, {"name": "Gast", "email": "gast@example.org", "people": 1}, now=before)
    assert [e["id"] for e in E.due_for_cleanup(demo)] == [ev["id"]]   # 30 days by default
    from zaeme.modules.events import tasks

    assert "1 Anmeldungen" in tasks.cleanup(demo, {})
    rows = E.signups(demo, ev["id"])
    assert [r["member"] for r in rows] == ["M0004"]                    # members' sign-ups stay
    assert E.get(demo, ev["id"])["purged"]["people"] == 3
    assert len(E.signups(demo, fresh["id"])) == 1
    deleted = log.query(demo, "event-signups-deleted")
    assert deleted[-1]["event"] == ev["id"] and deleted[-1]["signups"] == 1
    assert "gast" not in str(deleted).lower()                          # no names in the log
    assert "gelöscht" in demo.git("log", "-1", "--format=%s")
    assert tasks.cleanup(demo, {}) == "nothing to do"
    settings = demo.settings
    settings["event_signup_retention_days"] = 0
    with demo.write("Frist"):
        demo.save_settings(settings)
    assert [e["id"] for e in E.due_for_cleanup(demo)] == [fresh["id"]]


def test_cleanup_job_is_scheduled_with_the_module(tmp_path):
    from zaeme.config import Config
    from zaeme_worker.main import schedules

    cfg = Config(data_dir=tmp_path)
    assert "events-cleanup" in schedules(cfg, {"groups", "events"})
    assert "events-cleanup" not in schedules(cfg, {"groups"})
    assert M.JOB_MODULE["events-cleanup"] == "events"


# ---------------------------------------------------------------- API: board and members
def test_board_creates_members_sign_up_and_the_board_exports(client_for, demo):
    anna, dario, erika = client_for("anna"), client_for("dario"), client_for("erika")
    assert dario.post("/api/events", {"title": "X", "start": f"{_day(3)}T10:00"}).status_code == 403
    ev = _event(anna)
    assert dario.post(f"/api/events/{ev['id']}/signup", {"people": 2}, csrf=False).status_code == 403
    r = dario.post(f"/api/events/{ev['id']}/signup", {"people": 2, "note": "mit Partnerin"})
    assert r.status_code == 200 and r.json()["event"]["my_signup"]["status"] == "confirmed"
    assert dario.post(f"/api/events/{ev['id']}/signup", {"people": 3}).json()["event"]["my_signup"]["people"] == 3
    assert erika.post(f"/api/events/{ev['id']}/signup", {"people": 3}).json()["event"]["my_signup"]["status"] == "waiting"
    view = dario.get(f"/api/events/{ev['id']}").json()
    assert "signups" not in view and view["event"]["counts"]["free"] == 2
    assert dario.get(f"/api/events/{ev['id']}/signups.csv").status_code == 403
    assert dario.put(f"/api/events/{ev['id']}", {"places": 50}).status_code == 403
    board = anna.get(f"/api/events/{ev['id']}").json()
    assert [s["member"] for s in board["signups"]] == ["M0004", "M0005"]
    assert board["public_url"].endswith(f"/signup/{ev['id']}")
    csv = anna.get(f"/api/events/{ev['id']}/signups.csv")
    assert csv.status_code == 200 and "Dario Beispiel" in csv.text and "Warteliste" in csv.text
    assert dario.delete(f"/api/events/{ev['id']}/signup").json()["message"]
    assert E.signups(demo, ev["id"])[0]["status"] == "confirmed"       # Erika moved up
    lst = erika.get("/api/events").json()
    assert lst["can_create"] is False and lst["upcoming"][0]["my_signup"]["status"] == "confirmed"
    sid = E.signups(demo, ev["id"])[0]["id"]
    assert dario.delete(f"/api/events/{ev['id']}/signups/{sid}").status_code == 403
    assert anna.delete(f"/api/events/{ev['id']}/signups/{sid}").status_code == 200
    assert dario.post(f"/api/events/{ev['id']}/cancel", {}).status_code == 403
    assert anna.post(f"/api/events/{ev['id']}/cancel", {}).json()["event"]["status"] == "cancelled"
    assert dario.post(f"/api/events/{ev['id']}/signup", {"people": 1}).status_code == 422
    assert dario.delete(f"/api/events/{ev['id']}").status_code == 403
    assert anna.delete(f"/api/events/{ev['id']}").status_code == 200
    assert anna.get(f"/api/events/{ev['id']}").status_code == 404


def test_group_leaders_manage_their_groups_events(client_for, demo):
    with demo.write("Gruppe"):
        gs = G.Groups(demo)
        group = gs.create("Chor", key="chor")
        gs.update(group, members=["M0004", "M0005"], leaders=["M0004"])
    anna, dario, erika = client_for("anna"), client_for("dario"), client_for("erika")
    assert dario.get("/api/events").json()["groups"] == [{"key": "chor", "name": "Chor"}]
    assert dario.post("/api/events", {"title": "Ohne Gruppe", "start": f"{_day(3)}T10:00"}).status_code == 403
    ev = _event(dario, group="chor", places=0)
    assert ev["can_manage"] and ev["group"]["key"] == "chor" and ev["counts"]["free"] is None
    assert dario.put(f"/api/events/{ev['id']}", {"group": ""}).status_code == 403     # would lose it
    assert erika.put(f"/api/events/{ev['id']}", {"title": "Neu"}).status_code == 403
    assert dario.put(f"/api/events/{ev['id']}", {"title": "Offenes Singen"}).json()["event"]["title"] == "Offenes Singen"
    assert dario.get(f"/api/events/{ev['id']}/signups.csv").status_code == 200
    assert anna.post("/api/events", {"title": "X", "start": f"{_day(3)}T10:00", "group": "gibtsnicht"}).status_code == 422


# ---------------------------------------------------------------- API: public sign-up
def test_public_signup_without_login(client_for, demo, fast):
    anna = client_for("anna")
    ev = _event(anna, places=3, waitlist=False)
    private = _event(anna, title="Nur für Mitglieder", public=False)
    anon = Client(client_for().c.app)
    listing = anon.get("/api/public/events").json()
    assert [e["id"] for e in listing["events"]] == [ev["id"]]
    assert anon.get(f"/api/public/events/{private['id']}").status_code == 404
    form = anon.get(f"/api/public/events/{ev['id']}").json()
    assert form["event"]["free"] == 3 and form["retention_days"] == 30 and "email" not in str(form["event"])
    assert _public(anon, ev["id"], consent_privacy=False).status_code == 422
    assert _public(anon, ev["id"], email="kein-mail").status_code == 422
    r = _public(anon, ev["id"])
    assert r.status_code == 201 and r.json()["status"] == "confirmed"
    assert "[online]" in demo.git("log", "-1", "--format=%s")
    full = _public(anon, ev["id"], name="Zweite", email="z@example.org", people=2)    # 1 free, no waiting list
    assert full.status_code == 422 and "frei: 1" in full.json()["message"]
    assert _public(anon, ev["id"], people=1).status_code == 201
    r = _public(anon, ev["id"], people=1, name="Vierte")
    assert r.status_code == 422 and "ausgebucht" in r.json()["message"]
    assert anon.get(f"/api/public/events/{ev['id']}").json()["event"]["free"] == 0
    rows = E.signups(demo, ev["id"])
    assert [r["member"] for r in rows] == ["", ""] and rows[0]["email"] == "hans@example.org"
    # someone else's form token does not work for this event
    other = anon.get(f"/api/public/events/{_event(anna)['id']}").json()["token"]
    assert _public(anon, ev["id"], token=other).status_code == 422
    assert anon.post(f"/api/public/events/{ev['id']}", {"name": "x"}, csrf=False).status_code == 403


def test_public_signup_spam_protection_and_rate_limit(client_for, demo, monkeypatch):
    from zaeme.core.auth import RateLimiter

    ev = _event(client_for("anna"), places=0)
    anon = client_for()
    assert _public(anon, ev["id"]).json()["status"] == ""                  # too fast: pretends success
    monkeypatch.setattr(events_api, "MIN_SECONDS", 0)
    assert _public(anon, ev["id"], website="http://spam").json()["status"] == ""   # honeypot
    assert E.signups(demo, ev["id"]) == []
    assert _public(anon, ev["id"], token="forged.token").status_code == 422
    anon.c.app.state.event_limiter = RateLimiter(limit=2, window=3600)
    assert _public(anon, ev["id"], email="a1@example.org").status_code == 201
    assert _public(anon, ev["id"], email="a2@example.org").status_code == 201
    assert _public(anon, ev["id"], email="a3@example.org").status_code == 429
    anon.c.app.state.event_limiter = RateLimiter()
    anon.c.app.state.event_error_limiter = RateLimiter(limit=2, window=3600)
    assert _public(anon, ev["id"], email="falsch").status_code == 422     # mistakes count separately
    assert _public(anon, ev["id"], email="falsch").status_code == 422
    assert _public(anon, ev["id"]).status_code == 429


def test_confirmation_mail_and_cancel_link(demo, fast):
    app = make_app(demo.path, smtp={"dry_run": True})
    anna = Client(app)
    anna.login("anna")
    ev = _event(anna, places=2)
    anon = Client(app)
    assert _public(anon, ev["id"]).json()["status"] == "confirmed"
    assert _public(anon, ev["id"], name="Wartende", email="w@example.org", people=1).json()["status"] == "waiting"
    mails = [j.payload for j in demo.jobs.pending() if j.kind == "mail"]
    first, second = mails[-2], mails[-1]
    assert first["to"] == "hans@example.org" and first["attach"]["type"] == "event-ics"
    assert "Anmeldung bestätigt" in first["subject"] and "Warteliste" in second["subject"]
    assert first["ref"] == {"event": ev["id"], "signup": E.signups(demo, ev["id"])[0]["id"], "mail": "event-confirmed"}
    link = next(line for line in first["body"].splitlines() if "?cancel=" in line)
    token = link.split("?cancel=")[1]
    assert anon.post(f"/api/public/events/{ev['id']}/cancel", {"token": "forged"}).status_code == 404
    r = anon.post(f"/api/public/events/{ev['id']}/cancel", {"token": token})
    assert r.status_code == 200
    assert [s["name"] for s in E.signups(demo, ev["id"])] == ["Wartende"]
    assert E.signups(demo, ev["id"])[0]["status"] == "confirmed"
    promoted = [j.payload for j in demo.jobs.pending() if j.kind == "mail"][-1]
    assert promoted["to"] == "w@example.org" and "einen Platz" in promoted["subject"]
    assert anon.post(f"/api/public/events/{ev['id']}/cancel", {"token": token}).status_code == 422   # used
    from zaeme.modules.mail import core as mail

    msg = mail.build(demo, app.state.config.smtp, first)
    ics = next(p for p in msg.iter_attachments()).get_content()
    assert "UID:zaeme-event-" in ics and "SUMMARY:Sommerfest" in ics


def test_events_module_off_is_404_and_off_for_old_data(client_for, demo):
    anna = client_for("anna")
    ev = _event(anna)
    cfg = demo.settings
    cfg["modules"] = {**cfg["modules"], "events": False}
    with demo.write("aus"):
        demo.save_settings(cfg)
    anon = client_for()
    assert anna.get("/api/events").status_code == 404
    assert anon.get(f"/api/public/events/{ev['id']}").status_code == 404
    assert anon.get("/api/public/events").status_code == 404
    assert "events.manage" not in anna.get("/api/session").json()["user"]["permissions"]
    cfg["modules"]["events"] = True
    with demo.write("an"):
        demo.save_settings(cfg)
    assert anna.get(f"/api/events/{ev['id']}").status_code == 200        # the data is back
    assert "events" not in M.enabled({})                                   # a new way in: off for old data
    with pytest.raises(Exception):
        M.check_change({"events"})                                         # needs groups


def test_member_export_and_feed_have_the_signups(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    ev = _event(anna)
    dario.post(f"/api/events/{ev['id']}/signup", {"people": 1})
    export = dario.get("/api/me/export.json").json()
    assert export["event_signups"][0]["event"] == ev["id"]
    url = dario.post("/api/meetings/feed").json()["url"]
    feed = Client(dario.c.app).get(url).content.decode().replace("\r\n ", "")
    assert f"UID:zaeme-event-{ev['id']}@" in feed and f"/events/{ev['id']}" in feed
    with demo.write("Alter Anlass"):                                   # long over: not in the feed any more
        old = E.create(demo, {"title": "Altjahr", "start": f"{_day(-200)}T19:00"}, "anna")
        E.sign_up(demo, old, {"name": "Dario", "people": 1}, "M0004", now=ical.parse_local(f"{_day(-210)}T08:00"))
    feed = Client(dario.c.app).get(url).content.decode().replace("\r\n ", "")
    assert f"zaeme-event-{ev['id']}@" in feed and f"zaeme-event-{old['id']}@" not in feed


def test_settings_keep_the_retention_period(client_for, demo):
    anna = client_for("anna")
    cfg = anna.get("/api/admin/settings").json()
    assert cfg["event_signup_retention_days"] == 30
    body = {k: cfg[k] for k in ("name", "street", "house_no", "postcode", "city", "country", "email", "iban",
                                "language", "statutes_url", "privacy_url")}
    body["categories"] = cfg["categories"]
    body["event_signup_retention_days"] = 999
    assert anna.put("/api/admin/settings", body).status_code == 200
    assert demo.settings["event_signup_retention_days"] == 365


# ---------------------------------------------------------------- meeting series (groups)
def test_series_dates():
    start = dt.date(2027, 1, 12)                                    # the second Tuesday
    assert ical.series_dates(start, "monthly-day", dt.date(2027, 4, 30)) == [
        dt.date(2027, 1, 12), dt.date(2027, 2, 9), dt.date(2027, 3, 9), dt.date(2027, 4, 13)]
    last = dt.date(2027, 1, 29)                                     # the fifth Friday: the last one
    assert ical.series_dates(last, "monthly-day", dt.date(2027, 3, 31))[1:] == [dt.date(2027, 2, 26), dt.date(2027, 3, 26)]
    assert ical.series_dates(dt.date(2027, 1, 31), "monthly", dt.date(2027, 5, 31)) == [
        dt.date(2027, 1, 31), dt.date(2027, 3, 31), dt.date(2027, 5, 31)]   # months without a 31st have none
    assert len(ical.series_dates(start, "biweekly", dt.date(2027, 2, 23))) == 4
    m = {"id": "20270112-abcdef", "title": "Probe", "start": "2027-01-12T19:30", "end": "2027-01-12T21:30",
         "status": "planned", "repeat": {"freq": "monthly-day", "until": "2027-04-30", "skip": ["2027-03-09"]}}
    assert ical.rrule(m) == "FREQ=MONTHLY;BYDAY=2TU;COUNT=4"
    lines = ical.event(m, "chor", "Chor")
    assert "RRULE:FREQ=MONTHLY;BYDAY=2TU;COUNT=4" in lines
    assert "EXDATE;TZID=Europe/Zurich:20270309T193000" in lines
    single = ical.expand(m)
    assert [x["start"] for x in single] == ["2027-01-12T19:30", "2027-02-09T19:30", "2027-04-13T19:30"]
    assert single[0]["id"] == "20270112-abcdef-20270112" and single[0]["series"] == m["id"]
    assert G.meeting_end(m) == dt.datetime(2027, 4, 13, 21, 30)


def test_weekly_series_in_the_api_and_the_feed(client_for, demo):
    with demo.write("Gruppe"):
        gs = G.Groups(demo)
        group = gs.create("Chor", key="chor")
        gs.update(group, members=["M0004"], leaders=["M0001"])
    anna, dario = client_for("anna"), client_for("dario")
    first = ical.now_local().date() - dt.timedelta(days=7)
    body = {"title": "Probe", "start": f"{first}T23:59",          # today's date is never over yet
            "repeat": {"freq": "weekly", "until": (first + dt.timedelta(days=28)).isoformat(),
                       "skip": [(first + dt.timedelta(days=14)).isoformat()]}}
    bad = dict(body, repeat={**body["repeat"], "skip": [(first + dt.timedelta(days=3)).isoformat()]})
    assert anna.post("/api/groups/chor/meetings", bad).status_code == 422          # not a date of the series
    too_long = dict(body, repeat={"freq": "weekly", "until": (first + dt.timedelta(days=7 * 120)).isoformat()})
    assert anna.post("/api/groups/chor/meetings", too_long).status_code == 422
    r = anna.post("/api/groups/chor/meetings", body)
    assert r.status_code == 201, r.text
    m = r.json()["meeting"]
    assert m["repeat"]["freq"] == "weekly" and m["next"]["start"] == f"{first + dt.timedelta(days=7)}T23:59"
    detail = dario.get("/api/groups/chor").json()
    assert detail["meetings"]["upcoming"][0]["id"] == m["id"]                     # not over before the last date
    assert dario.get("/api/groups").json()["groups"][-1]["next_meeting"]["start"] == m["next"]["start"]
    ics = dario.get(f"/api/groups/chor/meetings/{m['id']}.ics").content.decode()
    assert "RRULE:FREQ=WEEKLY;COUNT=5" in ics and "EXDATE" in ics
    url = dario.post("/api/meetings/feed").json()["url"]
    feed = Client(dario.c.app).get(url).content.decode().replace("\r\n ", "")
    assert feed.count(f"UID:zaeme-chor-{m['id']}-") == 4                          # one skipped
    assert "RRULE:FREQ=WEEKLY" not in feed and f"/groups/chor/meetings/{m['id']}" in feed
    # a change of the texts keeps the series; repeat {"freq": ""} ends it
    kept = anna.put(f"/api/groups/chor/meetings/{m['id']}", {"title": "Gesamtprobe"}).json()["meeting"]
    assert kept["repeat"]["freq"] == "weekly"
    single = anna.put(f"/api/groups/chor/meetings/{m['id']}", {"repeat": {"freq": ""}}).json()["meeting"]
    assert single.get("repeat") is None


def test_public_signup_answers_in_the_guests_language(client_for, fast):
    ev = _event(client_for("anna"), places=1, waitlist=False)
    anon = client_for()
    anon.c.cookies.set("zaeme_lang", "fr")
    assert _public(anon, ev["id"], people=1).json()["message"] == "Merci ! Votre inscription est confirmée."
    r = _public(anon, ev["id"], people=1, email="b@example.org")
    assert r.status_code == 422 and r.json()["message"] == "L'événement est complet."


# ---------------------------------------------------------------- external people
def _external(demo, username="xena"):
    from zaeme.core.auth import Users
    from zaeme.core.members import Members
    with demo.write("Externe Person"):
        m = Members(demo).create({"first_name": "Xena", "last_name": "Extern", "status": "external"})
        Users(demo).create(username, m["id"], password="demo-passwort-1")
    return m


def test_external_people_see_only_public_events_and_those_of_their_groups(client_for, demo):
    m = _external(demo)
    with demo.write("Gruppen"):
        gs = G.Groups(demo)
        gs.update(gs.create("Fest", key="fest"), members=["M0004", m["id"]], leaders=["M0004"])
        gs.update(gs.create("Chor", key="chor"), members=["M0004"], leaders=["M0004"])
    anna = client_for("anna")
    public = _event(anna, title="Sommerfest")
    private = _event(anna, title="Nur für Mitglieder", public=False)
    fest = _event(anna, title="Festvorbereitung", public=False, group="fest")
    chor = _event(anna, title="Chorprobe", public=False, group="chor")
    xena = client_for("xena")
    listed = {e["id"] for e in xena.get("/api/events").json()["upcoming"]}
    assert listed == {public["id"], fest["id"]}
    for ev in (private, chor):                       # hidden like other members-only things
        assert xena.get(f"/api/events/{ev['id']}").status_code == 404
        assert xena.post(f"/api/events/{ev['id']}/signup", {"people": 1}).status_code == 404
        assert xena.delete(f"/api/events/{ev['id']}/signup").status_code == 404
    for ev in (public, fest):
        assert xena.get(f"/api/events/{ev['id']}").status_code == 200
        assert xena.post(f"/api/events/{ev['id']}/signup", {"people": 1}).status_code == 200
    # members see them all, as before
    assert {private["id"], chor["id"]} <= {e["id"] for e in client_for("erika").get("/api/events").json()["upcoming"]}
    # out of the group: the event is hidden, but the own sign-up can still be cancelled
    with demo.write("Gruppe ohne Xena"):
        gs = G.Groups(demo)
        gs.update(gs.get("fest"), members=["M0004"])
    assert xena.get(f"/api/events/{fest['id']}").status_code == 404
    assert xena.delete(f"/api/events/{fest['id']}/signup").status_code == 200
    assert xena.delete(f"/api/events/{fest['id']}/signup").status_code == 404


def test_external_group_leaders_and_managers_keep_their_events(client_for, demo):
    m = _external(demo)
    with demo.write("Gruppe"):
        gs = G.Groups(demo)
        gs.update(gs.create("Technik", key="technik"), members=[], leaders=[m["id"]])
    xena = client_for("xena")
    ev = _event(xena, title="Aufbau", public=False, group="technik")
    assert ev["can_manage"]
    assert ev["id"] in {e["id"] for e in xena.get("/api/events").json()["upcoming"]}
    assert xena.put(f"/api/events/{ev['id']}", {"title": "Aufbau Bühne"}).status_code == 200
    assert xena.get(f"/api/events/{ev['id']}/signups.csv").status_code == 200
    private = _event(client_for("anna"), title="Vorstandsessen", public=False)
    assert xena.get(f"/api/events/{private['id']}").status_code == 404
    from zaeme.core.auth import Users
    from zaeme.core.members import Members
    with demo.write("Externe Person im Vorstand"):
        y = Members(demo).create({"first_name": "Yves", "last_name": "Extern", "status": "external"})
        Users(demo).create("yves", y["id"], roles=["board"], password="demo-passwort-1")
    assert client_for("yves").get(f"/api/events/{private['id']}").json()["event"]["can_manage"]
