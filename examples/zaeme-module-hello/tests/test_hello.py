"""The hello module through the API, as the SPA uses it (fixtures from zaeme.testing)."""

import json

from zaeme.testing import Client, make_app, switch_on


def test_off_until_the_board_switches_it_on(client_for, demo):
    anna = client_for("anna")
    assert anna.get("/api/hello").status_code == 404
    switch_on(demo, "hello")
    assert anna.get("/api/hello").json() == {"greeting": "", "until": "", "read": False}


def test_board_writes_members_read(client_for, demo):
    switch_on(demo, "hello")
    anna, dario = client_for("anna"), client_for("dario")
    assert dario.put("/api/hello", {"greeting": "Hoi"}).status_code == 403     # hello.manage: board, admin
    assert anna.put("/api/hello", {"greeting": "Hoi"}, csrf=False).status_code == 403
    r = anna.put("/api/hello?lang=fr", {"greeting": "Hoi zäme"})
    assert r.status_code == 200 and r.json()["message"] == "Message enregistré."
    assert demo.settings["hello"] == {"greeting": "Hoi zäme", "until": ""}
    assert dario.get("/api/hello/dashboard").json() == {"greeting": "Hoi zäme", "read": False, "readers": None}
    assert dario.post("/api/hello/read").status_code == 200
    assert "Gruss gelesen: M0004" in demo.git("log", "-1", "--format=%s")
    assert anna.get("/api/hello/dashboard").json()["readers"] == 1
    assert Client(make_app(demo.path)).get("/api/hello").status_code == 404   # not installed: no routes


def test_the_export_has_what_the_module_stores(client_for, demo):
    switch_on(demo, "hello")
    dario = client_for("dario")
    dario.post("/api/hello/read")
    export = json.loads(dario.get("/api/me/export.json").content)
    assert export["modules"]["hello"]["read"]
