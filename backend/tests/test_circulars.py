"""Circulars: e-mail to a filtered member list, part of the mail module."""

import json

import pytest

from conftest import Client, make_app
from zaeme.core import events
from zaeme.core.members import Members
from zaeme.modules.mail import circulars as C


def _client(app, name):
    c = Client(app)
    assert c.login(name).status_code == 200
    return c


@pytest.fixture
def mail_app(demo):
    return make_app(demo.path, smtp={"dry_run": True})


def _set(demo, member_id, **fields):
    m = Members(demo).get(member_id)
    m.update(fields)
    with demo.write("Test"):
        demo.write_data(f"members/{member_id}.yaml", m)


def _ids(rows):
    return [r["id"] for r in rows]


# ---------------------------------------------------------------- core
def test_filter_checks_statuses_categories_and_groups(demo):
    cfg = demo.settings
    flt = C.make_filter([], [], "", cfg)
    assert flt.statuses == ["active", "resigning"] and flt.categories == [] and flt.group == ""
    with pytest.raises(C.CircularError, match="Status"):
        C.make_filter(["deceased"], [], "", cfg)        # the dead are never mailed
    with pytest.raises(C.CircularError, match="Kategorie"):
        C.make_filter(["active"], ["schach"], "", cfg)
    with pytest.raises(C.CircularError, match="Gruppe"):
        C.make_filter(["active"], [], "chor", cfg)       # groups off: no group filter
    with pytest.raises(C.CircularError, match="Gruppe"):
        C.make_filter(["active"], [], "chor", cfg, lambda key: None)
    assert C.make_filter(["active"], [], "chor", cfg, lambda key: ["M0004"]).group == "chor"


def test_selection_splits_recipients_missing_addresses_and_opt_outs(demo):
    _set(demo, "M0004", no_group_mail=True)
    _set(demo, "M0002", status="resigned", left="2020-12-31")
    sel = C.select(Members(demo), C.make_filter([], [], "", demo.settings))
    assert _ids(sel.recipients) == ["M0005", "M0001", "M0003"]       # sorted by last name
    assert _ids(sel.without_email) == ["M0006"] and _ids(sel.opted_out) == ["M0004"]
    sel = C.select(Members(demo), C.make_filter(["resigned"], [], "", demo.settings))
    assert _ids(sel.recipients) == ["M0002"]
    sel = C.select(Members(demo), C.make_filter(["active"], ["aktiv"], "", demo.settings))
    assert _ids(sel.recipients) == ["M0001"] and _ids(sel.opted_out) == ["M0004"]
    sel = C.select(Members(demo), C.make_filter([], [], "x", demo.settings, lambda k: ["M0005"]), lambda k: ["M0005"])
    assert _ids(sel.recipients) == ["M0005"] and not sel.without_email


def test_text_is_checked():
    assert C.clean_text(" Probe\r\nBcc: x@example.org ", " Hallo \n") == ("Probe Bcc: x@example.org", "Hallo")
    for subject, body in (("", "x"), ("x", "  "), ("x" * 201, "x")):
        with pytest.raises(C.CircularError):
            C.clean_text(subject, body)


# ---------------------------------------------------------------- API
def test_preview_shows_who_gets_it_and_who_does_not(mail_app, demo):
    anna = _client(mail_app, "anna")
    r = anna.get("/api/mail/circulars")
    assert r.status_code == 200
    data = r.json()
    assert data["circulars"] == [] and data["default_statuses"] == ["active", "resigning"]
    assert "deceased" not in [s["key"] for s in data["statuses"]]
    assert {"aktiv", "passiv", "jugend", "ehren"} <= {c["key"] for c in data["categories"]}
    assert "auto-members" in [g["key"] for g in data["groups"]]
    r = anna.get("/api/mail/recipients")
    assert r.status_code == 200
    assert len(r.json()["recipients"]) == 5 and r.json()["without_email"] == [{"id": "M0006", "name": "Fritz Ehrenmann"}]
    r = anna.get("/api/mail/recipients", params={"status": "active", "category": "aktiv,jugend"})
    assert _ids(r.json()["recipients"]) == ["M0004", "M0005", "M0002", "M0001"]     # sorted by name
    assert anna.get("/api/mail/recipients", params={"category": "schach"}).status_code == 422
    assert anna.get("/api/mail/recipients", params={"status": "deceased"}).status_code == 422


def test_only_the_board_sends_circulars_and_csrf_is_checked(mail_app, demo):
    beat, carla, dario = (_client(mail_app, n) for n in ("beat", "carla", "dario"))
    body = {"subject": "GV", "body": "Hallo"}
    for c in (carla, dario):                                         # auditor, plain member
        assert c.get("/api/mail/circulars").status_code == 403
        assert c.get("/api/mail/recipients").status_code == 403
        assert c.post("/api/mail/circulars", body).status_code == 403
    assert "mail.send" not in dario.get("/api/session").json()["user"]["permissions"]
    assert "mail.send" in beat.get("/api/session").json()["user"]["permissions"]   # treasurer and board
    r = beat.post("/api/mail/circulars", body, csrf=False)
    assert r.status_code == 403 and not demo.jobs.pending()
    assert Client(mail_app).get("/api/mail/circulars").status_code == 401


def test_circular_is_logged_and_queued_without_opt_outs(mail_app, demo):
    anna, dario = _client(mail_app, "anna"), _client(mail_app, "dario")
    assert dario.put("/api/me", {"no_group_mail": True}).status_code == 200
    _set(demo, "M0005", language="fr")
    r = anna.get("/api/mail/recipients")
    assert _ids(r.json()["opted_out"]) == ["M0004"] and "M0004" not in _ids(r.json()["recipients"])
    r = anna.post("/api/mail/circulars", {"subject": "Generalversammlung", "body": "Am 3. März um 19 Uhr.",
                                          "statuses": ["active"], "categories": [], "group": ""})
    assert r.status_code == 202, r.text
    out = r.json()
    assert out["mailed"] == 4 and out["without_email"] == 1 and out["opted_out"] == 1
    assert "4" in out["message"]
    assert demo.history(1)[0]["subject"] == "Rundschreiben an 4 Mitglieder [anna]"
    (event,) = events.query(demo, "circular")
    assert event["id"] == out["id"] and event["user"] == "anna" and event["subject"] == "Generalversammlung"
    assert sorted(event["recipients"]) == ["M0001", "M0002", "M0003", "M0005"]
    assert event["filter"] == {"statuses": ["active"], "categories": [], "group": ""}
    assert "body" not in event and "Am 3. März" not in json.dumps(event)    # no text in the log
    jobs = [j for j in demo.jobs.pending() if j.kind == "mail"]
    assert {j.payload["member"] for j in jobs} == {"M0001", "M0002", "M0003", "M0005"}
    assert all(j.payload["ref"] == {"circular": out["id"]} and j.payload["subject"] == "Generalversammlung"
               for j in jobs)
    erika = next(j for j in jobs if j.payload["member"] == "M0005").payload["body"]
    anna_mail = next(j for j in jobs if j.payload["member"] == "M0001").payload["body"]
    assert erika.startswith("Am 3. März um 19 Uhr.") and "« Mes données »" in erika     # footer in French
    assert "«Meine Daten»" in anna_mail and anna_mail.rstrip().endswith("/me")
    rows = anna.get("/api/mail/circulars").json()["circulars"]
    assert rows[0]["id"] == out["id"] and rows[0]["recipients"] == 4 and rows[0]["delivered"] == 0
    assert rows[0]["opted_out"] == 1 and rows[0]["without_email"] == 1
    # the opt-out is the member's own data: in the DSG export
    export = json.loads(dario.get("/api/me/export.json").content)
    assert export["member"]["no_group_mail"] is True


def test_deliveries_are_counted_and_in_the_members_export(mail_app, demo):
    from zaeme.modules.mail import core as mail

    anna, erika = _client(mail_app, "anna"), _client(mail_app, "erika")
    out = anna.post("/api/mail/circulars", {"subject": "Info", "body": "x", "categories": ["jugend"]}).json()
    assert out["mailed"] == 1
    (job,) = [j for j in demo.jobs.pending() if j.kind == "mail"]
    msg = mail.build(demo, mail_app.state.config.smtp, job.payload)
    mail.note_sent(demo, job.payload, msg)
    assert mail.commit_sent(demo) == 1
    row = anna.get("/api/mail/circulars").json()["circulars"][0]
    assert row["delivered"] == 1
    export = json.loads(erika.get("/api/me/export.json").content)
    assert any(e["kind"] == "mail" and e.get("circular") == out["id"] and e["subject"] == "Info"
               for e in export["events"])
    assert [c["subject"] for c in export["circulars"] if c["id"] == out["id"]] == ["Info"]
    assert "recipients" not in export["circulars"][0]          # nothing about the other recipients
    assert json.loads(anna.get("/api/me/export.json").content)["circulars"] == []


def test_nothing_is_sent_without_recipients_or_text(mail_app, demo):
    anna = _client(mail_app, "anna")
    r = anna.post("/api/mail/circulars", {"subject": "x", "body": "y", "categories": ["ehren"]})   # Fritz: no address
    assert r.status_code == 422 and "E-Mail-Adresse" in r.json()["message"]
    assert anna.post("/api/mail/circulars", {"subject": "", "body": "y"}).status_code == 422
    assert anna.post("/api/mail/circulars", {"subject": "x", "body": ""}).status_code == 422
    assert not demo.jobs.pending() and not events.query(demo, "circular")


def test_group_filter_needs_the_groups_module(mail_app, demo):
    anna = _client(mail_app, "anna")
    r = anna.post("/api/groups", {"name": "Chor"})
    assert r.status_code == 201
    assert anna.put("/api/groups/chor", {"members": ["M0004", "M0005", "M0006"]}).status_code == 200
    r = anna.get("/api/mail/recipients", params={"group": "chor"})
    assert _ids(r.json()["recipients"]) == ["M0004", "M0005"] and _ids(r.json()["without_email"]) == ["M0006"]
    r = anna.get("/api/mail/recipients", params={"group": "chor", "category": "jugend"})
    assert _ids(r.json()["recipients"]) == ["M0005"]
    assert anna.get("/api/mail/recipients", params={"group": "nope"}).status_code == 422
    assert anna.put("/api/admin/modules", {"modules": {"groups": False, "addressbooks": False, "events": False}}).status_code == 200
    assert anna.get("/api/mail/circulars").json()["groups"] == []
    assert anna.get("/api/mail/recipients", params={"group": "chor"}).status_code == 422
    assert anna.get("/api/mail/recipients").status_code == 200


def test_routes_are_absent_when_mail_is_off(demo, client_for):
    anna = client_for("anna")                       # no SMTP on this instance: the module can't run
    assert anna.get("/api/mail/circulars").status_code == 404
    assert anna.post("/api/mail/circulars", {"subject": "x", "body": "y"}).status_code == 404
    assert "mail.send" not in anna.get("/api/session").json()["user"]["permissions"]
    app = make_app(demo.path, smtp={"dry_run": True})
    anna = _client(app, "anna")
    anna.post("/api/mail/circulars", {"subject": "Info", "body": "x"})
    assert anna.put("/api/admin/modules", {"modules": {"mail": False}}).status_code == 200
    assert anna.get("/api/mail/recipients").status_code == 404
    assert all(p["key"] != "mail.send" for p in anna.get("/api/meta").json()["permissions"])
    assert anna.put("/api/admin/modules", {"modules": {"mail": True}}).status_code == 200
    assert len(anna.get("/api/mail/circulars").json()["circulars"]) == 1       # the log is back
