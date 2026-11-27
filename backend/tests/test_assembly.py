"""Module "assembly": general assembly with notice period, agenda, attendance, decisions, minutes (Art. 64–68 ZGB)."""

import datetime as dt
import shutil
import subprocess

import pytest

from conftest import Client, make_app
from zaeme.core import i18n
from zaeme.core.members import Members
from zaeme.modules.assembly import attendance
from zaeme.modules.assembly import core as A
from zaeme.modules.groups import ical

TODAY = ical.now_local().date()


def day(n: int) -> str:
    return (TODAY + dt.timedelta(days=n)).isoformat()


@pytest.fixture
def people(repo):
    with repo.write("Mitglieder"):
        ms = Members(repo)
        out = [ms.create({"first_name": f, "last_name": "Test", "email": e})
               for f, e in (("Anna", "anna@example.ch"), ("Beat", ""), ("Carla", "carla@example.ch"))]
        ms.create({"first_name": "Fritz", "last_name": "Alt", "status": "resigned", "left": "2020-12-31"})
    return out


def plan(repo, start=None, **kw):
    with repo.write("GV"):
        return A.create(repo, repo.settings, {"title": "Generalversammlung", "start": f"{day(30)}T19:30" if start is None else start,
                                              "location": "Saal", **kw}, "anna")


def invite(repo, a, on=None, members=None):
    ids = [m["id"] for m in A.voters(Members(repo))] if members is None else members
    with repo.write("Einladung"):
        return A.invite(repo, a, repo.settings, emailed=ids[:1], letters=ids[1:], text="Einladung", user="anna", on=on)


def held(repo, people, present=2):
    """An assembly invited 30 days ahead and held today, with attendance."""
    a = plan(repo)
    a = invite(repo, a, on=TODAY - dt.timedelta(days=30))
    a["start"] = a["invitations"][-1]["start"] = f"{TODAY}T19:30"     # time passes
    with repo.write("Präsenz"):
        return A.set_attendance(repo, a, [m["id"] for m in people[:present]], 1, {m["id"] for m in people})


# ---------------------------------------------------------------- core

def test_plan_with_the_usual_agenda_in_the_association_language(repo):
    a = plan(repo)
    assert a["id"] == f"A{day(30)[:4]}-01" and a["status"] == "planned" and a["kind"] == "ordinary"
    assert [i["id"] for i in a["agenda"]][:2] == ["t1", "t2"] and a["agenda"][-1]["title"] == "Verschiedenes"
    assert (repo.path / "assembly" / f"{a['id']}.yaml").exists()
    assert A.next_id(repo, int(a["id"][1:5])).endswith("-02")
    with i18n.using("fr"):
        assert A.template("fr")[0]["title"] == "Ouverture"
    b = plan(repo, kind="extraordinary")
    assert b["agenda"] == [] and b["id"].endswith("-02")


@pytest.mark.parametrize("data, message", [
    ({"title": " "}, "Titel"), ({"start": ""}, "Datum"), ({"start": "2020-01-01T19:00"}, "Vergangenheit"),
    ({"kind": "party"}, "Art"), ({"start": "2099-01-01T19:00", "end": "18:00"}, "Ende"),
])
def test_plan_checks_its_input(repo, data, message):
    with pytest.raises(ValueError, match=message):
        plan(repo, **data)


def test_agenda_keeps_ids_and_decided_items(repo, people):
    a = plan(repo, start=f"{day(30)}T19:30")
    items = [{"id": "t3", "title": "Protokoll", "kind": "vote"}, {"title": "Statutenänderung", "kind": "vote",
                                                                  "majority": "two_thirds", "text": "Art. 5 neu"}]
    with repo.write("Traktanden"):
        a = A.set_agenda(repo, a, items)
    assert [(i["id"], i["majority"]) for i in a["agenda"]] == [("t3", ""), ("t11", "two_thirds")]
    with pytest.raises(ValueError, match="Titel"), repo.write("x"):
        A.set_agenda(repo, a, [{"title": ""}])
    with pytest.raises(ValueError, match="Mehr"), repo.write("x"):
        A.set_agenda(repo, a, [{"title": "x", "kind": "vote", "majority": "most"}])
    a = held(repo, people)
    with repo.write("Beschluss"):
        a = A.decide(repo, a, "t3", {"yes": 2, "no": 0, "abstain": 0}, repo.settings, "anna")
    with pytest.raises(ValueError, match="nicht entfernt"), repo.write("x"):
        A.set_agenda(repo, a, [{"id": "t4", "title": "Jahresbericht", "kind": "vote"}])
    with pytest.raises(ValueError, match="Art kann nicht"), repo.write("x"):
        A.set_agenda(repo, a, [{"id": "t3", "title": "Protokoll", "kind": "info"}])


def test_invitation_keeps_the_notice_period(repo, people):
    a = plan(repo, start=f"{day(15)}T19:30")
    with pytest.raises(ValueError, match="Einladungsfrist von 20 Tagen") as err, repo.write("x"):
        A.invite(repo, a, repo.settings, emailed=[], letters=["M0001"], text="x", user="anna")
    assert A.notice_deadline(a, 20).strftime("%d.%m.%Y") in str(err.value)
    assert not A.get(repo, a["id"])["invitations"]          # nothing half done
    cfg = repo.settings
    cfg["assembly_notice_days"] = 10
    with repo.write("Frist"):
        repo.save_settings(cfg)
    a = invite(repo, A.get(repo, a["id"]))
    assert a["status"] == "invited" and a["invitations"][0]["emailed"] == ["M0001"]
    assert a["invitations"][0]["letters"] == ["M0002", "M0003"] and a["invitations"][0]["notice_days"] == 10
    assert A.announced(a) == {i["id"] for i in a["agenda"]} and not A.changed_since_invitation(a)
    assert (repo.path / f"documents/{day(15)[:4]}/assembly/{a['id']}-einladung.md").read_text() == "Einladung\n"
    with repo.write("Ort"):
        a = A.update(repo, a, {"location": "Turnhalle"})
    assert A.changed_since_invitation(a)
    b = plan(repo, kind="extraordinary")
    with pytest.raises(ValueError, match="Traktandenliste"), repo.write("x"):
        A.invite(repo, b, repo.settings, emailed=[], letters=["M0001"], text="x", user="anna")


def test_announced_items_stay_as_invited(repo, people):
    a = held(repo, people, present=3)
    assert {"t9", "t10"} <= A.announced(a)
    agenda = [i for i in a["agenda"] if i["id"] != "t10"]
    with repo.write("weg"):
        a = A.set_agenda(repo, a, agenda)
    with repo.write("neu"):                       # a new item never gets the id of an announced one
        a = A.set_agenda(repo, a, a["agenda"] + [{"title": "Auflösung des Vereins", "kind": "vote"}])
    assert a["agenda"][-1]["id"] == "t11" and "t11" not in A.announced(a)
    renamed = [{**i, "title": "Statutenänderung"} if i["id"] == "t9" else i for i in a["agenda"]]
    with repo.write("umbenannt"):                 # another title is another item
        a = A.set_agenda(repo, a, renamed)
    assert "t9" not in A.announced(a) and "t3" in A.announced(a)
    with pytest.raises(ValueError, match="Art. 67 Abs. 3 ZGB"), repo.write("x"):
        A.decide(repo, a, "t9", {"result": "accepted"}, repo.settings, "anna")


def test_no_decisions_after_the_date_moved_without_invitation(repo, people):
    a = held(repo, people)
    a["start"] = f"{TODAY}T18:00"                 # changed after the invitation, not invited again
    assert A.moved_since_invitation(a)
    with pytest.raises(ValueError, match="nochmals einladen"), repo.write("x"):
        A.decide(repo, a, "t3", {"result": "accepted"}, repo.settings, "anna")
    a = plan(repo)
    with repo.write("Datum"):                     # same time written differently: not a change
        a = A.update(repo, a, {"start": a["start"] + ":00"})
    assert a["start"].endswith("T19:30")


def test_voters_are_the_current_members(repo, people):
    assert [m["first_name"] for m in A.voters(Members(repo))] == ["Anna", "Beat", "Carla"]


@pytest.mark.parametrize("rule, yes, no, abstain, present, result", [
    ("present", 10, 5, 6, 21, "rejected"),       # Art. 67 ZGB: abstentions count against
    ("present", 11, 5, 5, 21, "accepted"),
    ("present", 3, 2, 0, 0, "accepted"),         # no attendance count: the votes are the base
    ("cast", 10, 5, 6, 21, "accepted"),
    ("cast", 5, 5, 0, 10, "rejected"),           # a tie is no majority
    ("two_thirds", 10, 5, 6, 21, "accepted"),
    ("two_thirds", 9, 5, 0, 14, "rejected"),
    ("two_thirds", 0, 0, 3, 3, "rejected"),
])
def test_majority_rules(rule, yes, no, abstain, present, result):
    assert A.computed_result(rule, yes, no, abstain, present) == result


def test_decisions_only_on_announced_items_and_after_the_day(repo, people):
    a = invite(repo, plan(repo))
    with pytest.raises(ValueError, match="noch nicht stattgefunden"), repo.write("x"):
        A.decide(repo, a, "t3", {"result": "accepted"}, repo.settings, "anna")
    a = held(repo, people, present=3)
    with repo.write("neues Traktandum"):
        a = A.set_agenda(repo, a, a["agenda"] + [{"title": "Antrag von Carla", "kind": "vote"}])
    for item_id, data, message in (
            ("t1", {"result": "accepted"}, "nur Information"),
            ("t11", {"result": "accepted"}, "Art. 67 Abs. 3 ZGB"),
            ("t3", {}, "Ergebnis"),
            ("t3", {"yes": 3, "no": 1}, "Mehr Stimmen"),
            ("t3", {"yes": "viele"}, "ganze Zahl"),
            ("t3", {"yes": 1, "no": 1, "abstain": 1, "result": "accepted"}, "Stichentscheid"),
            ("t8", {"yes": 3}, "wer gewählt"),
            ("t99", {"result": "accepted"}, "nicht gefunden")):
        with pytest.raises(ValueError, match=message), repo.write("x"):
            A.decide(repo, a, item_id, data, repo.settings, "anna")
    with repo.write("ok"):
        A.decide(repo, a, "t3", {"yes": 1, "no": 1, "abstain": 1, "result": "accepted",
                                 "note": "Stichentscheid der Präsidentin"}, repo.settings, "anna")
        A.decide(repo, a, "t4", {"yes": 2, "no": 0, "abstain": 1}, repo.settings, "anna")
        A.decide(repo, a, "t5", {"result": "accepted", "text": "einstimmig"}, repo.settings, "anna")
        a = A.decide(repo, a, "t8", {"yes": 3, "no": 0, "abstain": 0, "text": "Anna Test (Präsidentin)"},
                     repo.settings, "anna")
    d = a["decisions"]
    assert d["t4"]["result"] == "accepted" and d["t4"]["majority"] == "present" and d["t4"]["recorded_by"] == "anna"
    assert d["t5"]["yes"] is None and d["t5"]["result"] == "accepted"
    assert A.decision_line(A.item(a, "t8"), d["t8"]) == "Anna Test (Präsidentin): gewählt (Ja 3, Nein 0, Enthaltungen 0)"
    with repo.write("weg"):
        a = A.clear_decision(repo, a, "t5")
    assert "t5" not in a["decisions"]


def test_attendance_only_for_voters(repo, people):
    a = invite(repo, plan(repo))
    with pytest.raises(ValueError, match="noch nicht stattgefunden"), repo.write("x"):
        A.set_attendance(repo, a, ["M0001"], 0, {"M0001"})
    a["start"] = a["invitations"][-1]["start"] = f"{TODAY}T10:00"
    with pytest.raises(ValueError, match="M0004"), repo.write("x"):
        A.set_attendance(repo, a, ["M0001", "M0004"], 0, {"M0001"})
    with pytest.raises(ValueError, match="Gäste"), repo.write("x"):
        A.set_attendance(repo, a, ["M0001"], -1, {"M0001"})


def test_minutes_approved_close_the_assembly(repo, people):
    a = held(repo, people)
    with pytest.raises(ValueError, match="Zuerst das Protokoll"), repo.write("x"):
        A.approve_minutes(repo, a, "anna")
    draft = A.draft_minutes(repo.settings, a, {m["id"]: m["first_name"] for m in people}, chair="Anna")
    assert draft.startswith("Protokoll: Generalversammlung") and "Anwesend: 2 stimmberechtigte Mitglieder, 1 Gäste" in draft
    assert "Vorsitz: Anna" in draft and "10. Verschiedenes" in draft
    with pytest.raises(ValueError, match="leer"), repo.write("x"):
        A.save_minutes(repo, a, "  ", "anna")
    with repo.write("Protokoll"):
        a = A.save_minutes(repo, a, draft, "anna")
    path = repo.path / a["minutes"]["path"]
    assert path.read_text().startswith("Protokoll:") and "/assembly/" in a["minutes"]["path"]
    with pytest.raises(ValueError, match="Zukunft"), repo.write("x"):
        A.approve_minutes(repo, a, "anna", day(1))
    with pytest.raises(ValueError, match="vor der Versammlung"), repo.write("x"):
        A.approve_minutes(repo, a, "anna", day(-1))
    with repo.write("genehmigt"):
        a = A.approve_minutes(repo, a, "anna")
    assert a["status"] == "closed" and A.minutes_approved(a) and a["minutes"]["approved"] == TODAY.isoformat()
    for change in (lambda: A.update(repo, a, {"title": "Neu"}), lambda: A.save_minutes(repo, a, "neu", "anna"),
                   lambda: A.decide(repo, a, "t3", {"result": "accepted"}, repo.settings, "anna"),
                   lambda: A.cancel(repo, a, "anna")):
        with pytest.raises(ValueError, match="abgeschlossen"), repo.write("x"):
            change()


def test_replies_and_cancel(repo, people):
    a = plan(repo)
    with pytest.raises(ValueError, match="nicht mehr an- oder abmelden"), repo.write("x"):
        A.reply(repo, a, "M0001", "yes")
    a = invite(repo, a)
    with pytest.raises(ValueError, match="Ich komme"), repo.write("x"):
        A.reply(repo, a, "M0001", "maybe")
    with repo.write("ja"):
        a = A.reply(repo, a, "M0001", "yes", "  mit   Apéro ")
    assert a["replies"]["M0001"]["note"] == "mit Apéro" and A.upcoming(repo)["id"] == a["id"]
    with repo.write("ab"):
        a = A.cancel(repo, a, "anna")
    assert a["status"] == "cancelled" and A.upcoming(repo) is None and a["invitations"]
    assert A.ical_meeting(a)["status"] == "cancelled"
    data = A.personal_data(repo, "M0001")
    assert data[0]["invited"] == ["email"] and data[0]["reply"]["answer"] == "yes" and not data[0]["present"]
    assert A.personal_data(repo, "M0002")[0]["invited"] == ["letter"]


# ---------------------------------------------------------------- API

def aid(client, title=None):
    rows = client.get("/api/assemblies").json()["assemblies"]
    return next(r["id"] for r in rows if title is None or r["title"] == title)


def set_notice(anna, days):
    s = anna.get("/api/admin/settings").json()
    s["assembly_notice_days"] = days
    assert anna.put("/api/admin/settings", s).status_code == 200


def test_demo_shows_the_last_and_the_next_assembly(client_for):
    dario = client_for("dario")
    data = dario.get("/api/assemblies").json()
    assert [r["status"] for r in data["assemblies"]] == ["invited", "closed"] and not data["can_manage"]
    assert data["assemblies"][0]["my_answer"] == "yes"
    closed = dario.get(f"/api/assemblies/{data['assemblies'][1]['id']}").json()
    assert closed["minutes"].startswith("Protokoll:") and "attendees" not in closed and "minutes_draft" not in closed
    assert closed["counts"]["present"] == 5 and closed["assembly"]["minutes_approved"]
    t8 = next(i for i in closed["assembly"]["agenda"] if i["id"] == "t8")
    assert t8["decision"]["result_label"] == "gewählt" and "Anna Muster" in t8["decision"]["line"]
    nxt = dario.get(f"/api/assemblies/{data['assemblies'][0]['id']}").json()
    assert nxt["can_reply"] and nxt["my_reply"]["answer"] == "yes" and nxt["minutes"] is None
    assert all(i["announced"] for i in nxt["assembly"]["agenda"])
    assert dario.get("/api/dashboard").json()["assembly"]["id"] == nxt["assembly"]["id"]
    export = dario.get("/api/me/export.json").json()
    assert {x["id"] for x in export["assemblies"]} == {r["id"] for r in data["assemblies"]}


def test_planned_assemblies_are_for_the_board_only(client_for):
    anna, dario = client_for("anna"), client_for("dario")
    r = anna.post("/api/assemblies", {"title": "Ausserordentliche GV", "kind": "extraordinary",
                                      "start": f"{day(40)}T19:00", "location": "Saal"})
    assert r.status_code == 201, r.text
    new = r.json()["assembly"]
    assert new["status"] == "planned" and new["agenda"] == []
    assert dario.get(f"/api/assemblies/{new['id']}").status_code == 404
    assert new["id"] not in [x["id"] for x in dario.get("/api/assemblies").json()["assemblies"]]
    assert dario.get(f"/api/assemblies/{new['id']}/invitation.pdf").status_code == 404
    board = anna.get(f"/api/assemblies/{new['id']}").json()
    assert board["can_manage"] and len(board["attendees"]) == 6 and board["majorities"]["present"].startswith("Mehrheit")
    assert anna.get(f"/api/assemblies/{new['id']}/invitation.pdf").content.startswith(b"%PDF")
    assert anna.post(f"/api/assemblies/{new['id']}/cancel", {}).status_code == 200
    assert dario.get(f"/api/assemblies/{new['id']}").status_code == 404     # cancelled before inviting
    assert new["id"] not in [x["id"] for x in dario.get("/api/assemblies").json()["assemblies"]]
    assert anna.get("/api/assemblies/A1999-01").status_code == 404
    assert anna.get("/api/assemblies/..%2Fsettings").status_code == 404


def test_permissions_and_csrf(client_for):
    anna = client_for("anna")
    a = anna.post("/api/assemblies", {"title": "GV", "start": f"{day(40)}T19:00"}).json()["assembly"]
    base = f"/api/assemblies/{a['id']}"
    for user in ("dario", "carla"):          # a member, an auditor
        c = client_for(user)
        assert c.post("/api/assemblies", {"title": "GV", "start": f"{day(40)}T19:00"}).status_code == 403
        assert c.put(base, {"title": "x"}).status_code in (403, 404)
        nxt = aid(c)
        for method, url, body in (("put", "", {"title": "x"}), ("put", "/agenda", {"items": []}),
                                  ("post", "/invite", {}), ("put", "/attendance", {"present": []}),
                                  ("post", "/decisions/t3", {"result": "accepted"}), ("delete", "/decisions/t3", None),
                                  ("put", "/minutes", {"text": "x"}), ("post", "/minutes/approve", {}),
                                  ("post", "/cancel", {})):
            r = getattr(c, method)(f"/api/assemblies/{nxt}{url}", *([body] if body is not None else []))
            assert r.status_code == 403, (user, url, r.status_code)
        assert c.get(f"/api/assemblies/{nxt}/letters.pdf").status_code == 403
        assert c.get(f"/api/assemblies/{nxt}/attendance.pdf").status_code == 403   # it lists the members
    assert client_for("beat").get(base).status_code == 200       # board
    r = anna.c.post("/api/assemblies", json={"title": "GV", "start": f"{day(40)}T19:00"})
    assert r.status_code == 403                                   # no CSRF header
    dario = client_for("dario")
    assert dario.c.post(f"/api/assemblies/{aid(dario)}/reply", json={"answer": "no"}).status_code == 403
    assert client_for().get("/api/assemblies").status_code == 401


def test_invite_by_mail_and_letters(demo, tmp_path):
    import email
    from email import policy

    from zaeme.modules.mail import core as mail

    app = make_app(demo.path, smtp={"dry_run": True})
    anna = Client(app)
    anna.login("anna")
    a = anna.post("/api/assemblies", {"title": "GV 2030", "start": f"{day(25)}T19:30", "end": "22:00",
                                      "location": "Krone"}).json()["assembly"]
    assert a["notice_deadline"] == day(5)
    r = anna.post(f"/api/assemblies/{a['id']}/invite", {"email": True})
    assert r.status_code == 200, r.text
    assert r.json()["emailed"] == 5 and r.json()["letters"] == 1          # Fritz has no e-mail address
    jobs = [j for j in demo.jobs.pending() if j.payload.get("ref", {}).get("assembly") == a["id"]]
    assert len(jobs) == 5
    payload = jobs[0].payload
    assert "1. Begrüssung" in payload["body"] and f"/assembly/{a['id']}" in payload["body"]
    msg = email.message_from_bytes(bytes(mail.build(demo, app.state.config.smtp, payload)), policy=policy.default)
    ics = next(msg.iter_attachments()).get_content()
    assert f"UID:zaeme-assembly-{a['id']}@zaeme" in ics and "Traktanden" in ics
    letters = anna.get(f"/api/assemblies/{a['id']}/letters.pdf")
    assert letters.status_code == 200 and letters.content.startswith(b"%PDF")
    assert anna.get(f"/api/assemblies/{a['id']}/letters.pdf?all=1").status_code == 200
    detail = anna.get(f"/api/assemblies/{a['id']}").json()
    assert detail["invitations"][0]["emailed"] == 5 and detail["assembly"]["status"] == "invited"
    assert (demo.path / f"documents/{day(25)[:4]}/assembly/{a['id']}-einladung.md").exists()
    assert demo.history(1)[0]["subject"].startswith(f"Einladung zur Versammlung {a['id']}")
    # too late for the notice period
    late = anna.post("/api/assemblies", {"title": "Zu spät", "start": f"{day(10)}T19:30"}).json()["assembly"]
    r = anna.post(f"/api/assemblies/{late['id']}/invite", {"email": True})
    assert r.status_code == 422 and "Einladungsfrist" in r.json()["message"]
    # cancelled: everybody with an address hears it
    r = anna.post(f"/api/assemblies/{a['id']}/cancel", {"email": True})
    assert r.status_code == 200 and "5 E-Mails" in r.json()["message"]


def test_whole_assembly_through_the_api(client_for, demo):
    anna, dario, erika = client_for("anna"), client_for("dario"), client_for("erika")
    set_notice(anna, 0)
    a = anna.post("/api/assemblies", {"title": "GV heute", "start": f"{TODAY}T23:30"}).json()["assembly"]
    base = f"/api/assemblies/{a['id']}"
    items = [{"id": i["id"], "title": i["title"], "kind": i["kind"], "text": i["text"]} for i in a["agenda"]]
    items.append({"title": "Statutenänderung", "kind": "vote", "majority": "two_thirds", "text": "Art. 3 neu"})
    r = anna.put(f"{base}/agenda", {"items": items})
    assert r.status_code == 200 and r.json()["assembly"]["agenda"][-1]["majority"] == "two_thirds"
    assert anna.post(f"{base}/invite", {"email": False}).json()["letters"] == 6
    assert dario.post(f"{base}/reply", {"answer": "yes"}).status_code == 200
    assert erika.post(f"{base}/reply", {"answer": "no", "note": "Ferien"}).json()["message"].startswith("Danke")
    assert dario.post(f"{base}/reply", {"answer": "maybe"}).status_code == 422
    counts = dario.get(base).json()["counts"]
    assert counts["yes"] == 1 and counts["no"] == 1 and counts["voters"] == 6
    r = anna.put(f"{base}/attendance", {"present": ["M0001", "M0002", "M0004"], "guests": 2})
    assert r.status_code == 200 and "3 Stimmberechtigte" in r.json()["message"]
    assert anna.put(f"{base}/attendance", {"present": ["M9999"]}).status_code == 422
    r = anna.post(f"{base}/decisions/t11", {"yes": 2, "no": 1, "abstain": 0})
    assert r.status_code == 200 and r.json()["assembly"]["agenda"][-1]["decision"]["result"] == "accepted"
    assert anna.post(f"{base}/decisions/t3", {"yes": 1, "no": 1, "abstain": 1}).json()["assembly"]["agenda"][2]["decision"]["result"] == "rejected"
    assert anna.post(f"{base}/decisions/t1", {"result": "accepted"}).status_code == 422
    assert anna.delete(f"{base}/decisions/t3").status_code == 200
    board = anna.get(base).json()
    assert board["minutes_draft"].startswith("Protokoll: GV heute") and "Entschuldigt: Erika Jung" in board["minutes_draft"]
    assert {x["member_id"] for x in board["attendees"] if x["present"]} == {"M0001", "M0002", "M0004"}
    assert anna.put(f"{base}/minutes", {"text": board["minutes_draft"]}).status_code == 200
    assert dario.get(base).json()["minutes"] is None                     # not approved yet
    assert dario.get(f"{base}/minutes.pdf").status_code == 404
    assert anna.get(f"{base}/minutes.pdf").content.startswith(b"%PDF")
    r = anna.post(f"{base}/minutes/approve", {})
    assert r.status_code == 200 and r.json()["assembly"]["status"] == "closed"
    assert dario.get(base).json()["minutes"].startswith("Protokoll: GV heute")
    assert dario.get(f"{base}/minutes.pdf").status_code == 200
    assert anna.put(f"{base}/minutes", {"text": "neu"}).status_code == 422
    assert erika.post(f"{base}/reply", {"answer": "yes"}).status_code == 422
    ics = dario.get(f"{base}/calendar.ics")
    assert ics.headers["content-type"].startswith("text/calendar") and "SUMMARY:Musikverein Zäme: GV heute" in ics.text


def test_settings_for_the_assembly(client_for):
    anna = client_for("anna")
    s = anna.get("/api/admin/settings").json()
    assert s["assembly_notice_days"] == 20 and s["assembly_majority"] == "present" and "cast" in s["majorities"]
    s.update(assembly_notice_days=30, assembly_majority="cast")
    assert anna.put("/api/admin/settings", s).status_code == 200
    s = anna.get("/api/admin/settings").json()
    assert (s["assembly_notice_days"], s["assembly_majority"]) == (30, "cast")
    s["assembly_majority"] = "loudest"
    assert anna.put("/api/admin/settings", s).status_code == 422
    del s["assembly_majority"], s["assembly_notice_days"]               # not sent: kept
    s.pop("majorities")
    assert anna.put("/api/admin/settings", s).status_code == 200
    assert anna.get("/api/admin/settings").json()["assembly_notice_days"] == 30


def test_calendar_feed_has_the_assembly(client_for):
    dario = client_for("dario")
    url = dario.post("/api/meetings/feed").json()["url"]
    text = client_for().get(url).text
    assert "UID:zaeme-assembly-A" in text and "Generalversammlung" in text


def test_switching_off_hides_routes_keeps_data(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    nxt = aid(dario)
    assert anna.put("/api/admin/modules", {"modules": {"assembly": False, "invoices": True, "groups": True}}).status_code == 200
    for url in ("/api/assemblies", f"/api/assemblies/{nxt}", f"/api/assemblies/{nxt}/calendar.ics",
                f"/api/assemblies/{nxt}/attendance.pdf"):
        assert anna.get(url).status_code == 404, url
    assert dario.post(f"/api/assemblies/{nxt}/reply", {"answer": "no"}).status_code == 404
    assert "assembly" not in dario.get("/api/dashboard").json()
    assert "assembly.manage" not in anna.get("/api/session").json()["user"]["permissions"]
    assert dario.get("/api/me/export.json").json()["assemblies"]          # Art. 25 DSG: still exported
    url = dario.post("/api/meetings/feed").json()["url"]
    assert "zaeme-assembly" not in client_for().get(url).text
    assert (demo.path / "assembly").is_dir()
    assert anna.put("/api/admin/modules", {"modules": {"assembly": True, "invoices": True}}).status_code == 200
    assert len(anna.get("/api/assemblies").json()["assemblies"]) == 2


def test_assembly_does_not_need_groups(client_for):
    anna = client_for("anna")
    assert anna.put("/api/admin/modules", {"modules": {"assembly": True}}).status_code == 200
    assert anna.get(f"/api/assemblies/{aid(anna)}").status_code == 200


def test_french_labels(client_for):
    dario = client_for("dario")
    data = dario.get("/api/assemblies?lang=fr").json()
    assert data["assemblies"][0]["status_label"] == "convoquée" and data["kinds"]["ordinary"] == "Assemblée générale ordinaire"
    closed = dario.get(f"/api/assemblies/{data['assemblies'][1]['id']}?lang=fr").json()
    t8 = next(i for i in closed["assembly"]["agenda"] if i["id"] == "t8")
    assert t8["decision"]["result_label"] == "élu·e" and t8["kind_label"] == "Élection"
    mods = {m["key"]: m for m in client_for("anna").get("/api/admin/modules?lang=fr").json()["modules"]}
    assert mods["assembly"]["label"] == "Assemblée générale"


# ---------------------------------------------------------------- attendance list, calendar file per language
def pdf_text(data: bytes, tmp_path) -> str | None:
    if not shutil.which("pdftotext"):
        return None
    (tmp_path / "list.pdf").write_bytes(data)
    return subprocess.run(["pdftotext", "-layout", str(tmp_path / "list.pdf"), "-"], capture_output=True, text=True).stdout


def test_attendance_list_rows_and_pdf(repo, people, tmp_path):
    a = invite(repo, plan(repo))
    with repo.write("Antworten"):
        a = A.reply(repo, a, people[0]["id"], "yes")
        a = A.reply(repo, a, people[1]["id"], "no", "Ferien")
    voters = A.voters(Members(repo))
    assert attendance.rows(a, voters) == [["1", "Anna Test", "", "angemeldet"], ["2", "Beat Test", "", "entschuldigt"],
                                          ["3", "Carla Test", "", ""]]
    data = attendance.render(repo.settings, a, voters)
    assert data.startswith(b"%PDF")
    text = pdf_text(data, tmp_path)
    if text is not None:
        assert "Präsenzliste: Generalversammlung" in text and "Unterschrift" in text and "Wo: Saal" in text
        assert "Anna Test" in text and "entschuldigt" in text and "Fritz" not in text      # resigned: no vote
        assert "3 Stimmberechtigte, 1 angemeldet, 1 entschuldigt" in text and "Gäste ohne Stimmrecht:" in text
    # a long list runs over several pages, each with the column headings
    many = [{"id": f"M{n:04d}", "first_name": "Mitglied", "last_name": str(n)} for n in range(1, 61)]
    text = pdf_text(attendance.render(repo.settings, a, many), tmp_path)
    if text is not None:
        assert "Seite 3" in text and text.count("Unterschrift") == 3 and "Mitglied 60" in text


def test_attendance_list_through_the_api(client_for, demo, tmp_path):
    anna, beat, dario = client_for("anna"), client_for("beat"), client_for("dario")
    nxt = aid(dario)
    r = beat.get(f"/api/assemblies/{nxt}/attendance.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF")
    assert "praesenzliste" in r.headers["content-disposition"]
    text = pdf_text(r.content, tmp_path)
    if text is not None:
        assert "Dario Beispiel" in text and "Präsenzliste" in text
    # in the association's language, whatever the board member's language
    fr = anna.get(f"/api/assemblies/{nxt}/attendance.pdf?lang=fr")
    text = pdf_text(fr.content, tmp_path)
    if text is not None:
        assert "Präsenzliste" in text
    assert anna.get("/api/assemblies/A1999-01/attendance.pdf").status_code == 404


def test_invitation_calendar_file_in_the_members_language(demo):
    import email
    from email import policy

    from zaeme.modules.mail import core as mail

    app = make_app(demo.path, smtp={"dry_run": True})
    anna = Client(app)
    anna.login("anna")
    with demo.write("Sprache"):
        Members(demo).update("M0004", {"language": "fr"}, board=True)
    a = anna.post("/api/assemblies", {"title": "GV 2031", "start": f"{day(25)}T19:30"}).json()["assembly"]
    assert anna.post(f"/api/assemblies/{a['id']}/invite", {"email": True}).status_code == 200
    jobs = {j.payload["member"]: j.payload for j in demo.jobs.pending()
            if j.payload.get("ref", {}).get("assembly") == a["id"]}
    assert jobs["M0004"]["attach"]["lang"] == "fr" and jobs["M0001"]["attach"]["lang"] == "de"

    def ics(payload):
        msg = email.message_from_bytes(bytes(mail.build(demo, app.state.config.smtp, payload)), policy=policy.default)
        return next(msg.iter_attachments()).get_content()

    assert "Ordre du jour" in ics(jobs["M0004"]) and "Traktanden" not in ics(jobs["M0004"])
    assert "Traktanden" in ics(jobs["M0001"])
    # a job queued before (without "lang"): the association's language
    old = {**jobs["M0004"], "attach": {k: v for k, v in jobs["M0004"]["attach"].items() if k != "lang"}}
    assert "Traktanden" in ics(old)
