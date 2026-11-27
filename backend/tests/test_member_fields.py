"""Custom member fields: defined in settings.yaml, stored per member under ``custom``."""

import csv
import io
import json

import pytest

from zaeme.core.errors import UserError
from zaeme.core.members import Members, custom_fields, field_key
from zaeme.core.settings import validate

FIELDS = [
    {"key": "instrument", "label": "Instrument", "type": "choice", "options": ["Trompete", "Posaune"],
     "member_visible": True, "member_editable": True},
    {"key": "lizenz", "label": "Lizenz-Nr.", "type": "text", "member_visible": True},
    {"key": "schuhe", "label": "Schuhgrösse", "type": "number", "member_editable": True},
    {"key": "pruefung", "label": "Prüfung", "type": "date"},
]


def with_fields(repo, fields=FIELDS):
    cfg = repo.settings
    cfg["member_fields"] = fields
    with repo.write("Felder"):
        repo.save_settings(cfg)


# ---------------------------------------------------------------- settings

def test_settings_validate_the_field_definitions():
    base = {"categories": {"aktiv": {"label": "Aktiv"}}}
    out = validate({**base, "member_fields": FIELDS})["member_fields"]
    assert [f["key"] for f in out] == ["instrument", "lizenz", "schuhe", "pruefung"]
    assert out[2]["member_visible"] is True          # editable implies visible
    assert out[1]["options"] == [] and out[3]["member_visible"] is False
    assert validate(base)["member_fields"] == [] and validate({**base, "member_fields": None})["member_fields"] == []
    trimmed = validate({**base, "member_fields": [{"key": "t", "label": " T ", "type": "choice",
                                                   "options": [" S ", "M", "S", ""]}]})["member_fields"][0]
    assert trimmed["label"] == "T" and trimmed["options"] == ["S", "M"]
    for bad, msg in [({"key": "Gross", "label": "x"}, "Feld-Schlüssel"),
                     ({"key": "a.b", "label": "x"}, "Feld-Schlüssel"),
                     ({"key": "a", "label": " "}, "Bezeichnung"),
                     ({"key": "a", "label": "x", "type": "file"}, "Feldtyp"),
                     ({"key": "a", "label": "x", "type": "choice", "options": [" "]}, "mindestens eine Auswahl")]:
        with pytest.raises(UserError, match=msg):
            validate({**base, "member_fields": [bad]})
    with pytest.raises(UserError, match="doppelt"):
        validate({**base, "member_fields": [{"key": "a", "label": "x"}, {"key": "a", "label": "y"}]})


def test_field_key_from_label():
    assert field_key("T-Shirt-Grösse") == "t_shirt_groesse"
    assert field_key("Numéro de licence") == "numero_de_licence"
    assert field_key("1. Instrument") == "f_1_instrument"
    assert field_key("???") == "feld"
    assert field_key("Instrument", {"instrument", "instrument_2"}) == "instrument_3"


# ---------------------------------------------------------------- core

def test_values_are_checked_normalised_and_kept_when_the_definition_goes(repo):
    with_fields(repo)
    members = Members(repo)
    with repo.write("x"):
        m = members.create({"first_name": "Ida", "last_name": "Muster", "custom.instrument": "Posaune",
                            "custom.schuhe": "42,5", "custom.pruefung": "3.4.2026", "custom.lizenz": " ",
                            "custom.unbekannt": "nein"})
    assert m["custom"] == {"instrument": "Posaune", "schuhe": "42.5", "pruefung": "2026-04-03"}
    for name, value, msg in [("custom.instrument", "Tuba", "Ungültige Auswahl"),
                             ("custom.schuhe", "gross", "Zahl"), ("custom.schuhe", "NaN", "Zahl"),
                             ("custom.schuhe", "1e999999", "Zahl"),
                             ("custom.pruefung", "morgen", "Ungültiges Datum")]:
        with pytest.raises(UserError, match=msg):
            with repo.write("x"):
                members.update(m["id"], {name: value}, board=True)
    with repo.write("x"):
        m, changed = members.update(m["id"], {"custom.schuhe": "", "custom.lizenz": "L-1"}, board=True)
    assert changed == ["custom.lizenz", "custom.schuhe"]
    assert m["custom"] == {"instrument": "Posaune", "pruefung": "2026-04-03", "lizenz": "L-1"}

    # the options change: the stored value may stay, but no other unknown one
    with_fields(repo, [dict(FIELDS[0], options=["Trompete"])] + FIELDS[1:])
    with repo.write("x"):
        m, changed = members.update(m["id"], {"custom.instrument": "Posaune", "city": "Bern"}, board=True)
    assert changed == ["city"] and m["custom"]["instrument"] == "Posaune"

    # the type changes: a stored value sent back unchanged doesn't block saving the form
    with_fields(repo, [FIELDS[0], dict(FIELDS[1], type="number"), FIELDS[2], FIELDS[3]])
    with repo.write("x"):
        m, changed = members.update(m["id"], {"custom.lizenz": "L-1", "city": "Biel"}, board=True)
    assert changed == ["city"] and m["custom"]["lizenz"] == "L-1"
    with pytest.raises(UserError, match="Zahl"):
        with repo.write("x"):
            members.update(m["id"], {"custom.lizenz": "L-2"}, board=True)
    with repo.write("x"):
        m, changed = members.update(m["id"], {"custom.lizenz": "1'250.50"}, board=True)
    assert m["custom"]["lizenz"] == "1250.50"
    with_fields(repo, FIELDS)
    with repo.write("x"):
        m, changed = members.update(m["id"], {"custom.lizenz": "L-1"}, board=True)

    # the definition is removed: the value stays in the file and can't be changed through the form
    with_fields(repo, FIELDS[1:])
    with repo.write("x"):
        m, changed = members.update(m["id"], {"custom.instrument": "Trompete", "custom.lizenz": ""}, board=True)
    assert changed == ["custom.lizenz"]
    assert members.get(m["id"])["custom"] == {"instrument": "Posaune", "pruefung": "2026-04-03"}


def test_a_member_changes_only_the_editable_fields(repo):
    with_fields(repo)
    members = Members(repo)
    with repo.write("x"):
        m = members.create({"first_name": "Ida", "last_name": "Muster", "custom.lizenz": "L-1"})
        m, changed = members.update(m["id"], {"custom.instrument": "Trompete", "custom.lizenz": "L-2",
                                              "custom.pruefung": "2026-01-01", "custom.schuhe": "40"})
    assert changed == ["custom.instrument", "custom.schuhe"]
    assert m["custom"] == {"lizenz": "L-1", "instrument": "Trompete", "schuhe": "40"}
    assert [f["key"] for f in custom_fields(repo.settings, "self")] == ["instrument", "lizenz", "schuhe"]
    assert [f["key"] for f in custom_fields(repo.settings, "edit")] == ["instrument", "schuhe"]
    with repo.write("x"):
        m, __ = members.update(m["id"], {"custom.instrument": "", "custom.schuhe": ""})
    assert m["custom"] == {"lizenz": "L-1"}


# ---------------------------------------------------------------- API

def settings_body(c, **changes):
    return {**c.get("/api/admin/settings").json(), **changes}


def test_board_defines_fields_in_the_settings(client_for, demo):
    anna = client_for("anna")
    cfg = anna.get("/api/admin/settings").json()
    assert [f["key"] for f in cfg["member_fields"]] == ["instrument", "uniform"]
    rows = cfg["member_fields"] + [{"key": "", "label": "T-Shirt-Grösse", "type": "choice", "options": ["S", "M", ""],
                                    "member_editable": True},
                                   {"key": "", "label": "Notfallkontakt", "type": "text"}]
    r = anna.put("/api/admin/settings", settings_body(anna, member_fields=rows))
    assert r.status_code == 200, r.text
    fields = demo.settings["member_fields"]
    assert [f["key"] for f in fields] == ["instrument", "uniform", "t_shirt_groesse", "notfallkontakt"]
    assert fields[2] == {"key": "t_shirt_groesse", "label": "T-Shirt-Grösse", "type": "choice", "options": ["S", "M"],
                         "member_visible": True, "member_editable": True}
    assert demo.history()[0]["subject"].startswith("Einstellungen geändert")

    # saving without member_fields keeps them; an empty label removes one, its values stay
    assert anna.put("/api/admin/settings", {**settings_body(anna), "member_fields": None}).status_code == 200
    assert len(demo.settings["member_fields"]) == 4
    rows = [dict(f, label="") if f["key"] == "instrument" else f for f in anna.get("/api/admin/settings").json()["member_fields"]]
    assert anna.put("/api/admin/settings", settings_body(anna, member_fields=rows)).status_code == 200
    assert "instrument" not in [f["key"] for f in demo.settings["member_fields"]]
    assert Members(demo).get("M0001")["custom"]["instrument"] == "Trompete"

    bad = anna.put("/api/admin/settings", settings_body(anna, member_fields=[{"label": "Wahl", "type": "choice"}]))
    assert bad.status_code == 422 and "mindestens eine Auswahl" in bad.json()["message"]
    # only admins change settings, and only with the CSRF token
    beat = client_for("beat")
    assert beat.put("/api/admin/settings", settings_body(anna)).status_code == 403
    assert anna.put("/api/admin/settings", settings_body(anna), csrf=False).status_code == 403


def add_board_only_field(client):
    rows = client.get("/api/admin/settings").json()["member_fields"] + [
        {"key": "intern", "label": "Intern", "type": "text"}]
    assert client.put("/api/admin/settings", settings_body(client, member_fields=rows)).status_code == 200


def test_meta_shows_members_only_the_fields_they_may_see(client_for):
    anna, dario = client_for("anna"), client_for("dario")
    add_board_only_field(anna)
    board = anna.get("/api/meta").json()["custom_fields"]
    assert [f["key"] for f in board] == ["instrument", "uniform", "intern"]
    assert board[0]["options"][0] == "Trompete" and board[0]["member_editable"] is True
    assert [f["key"] for f in dario.get("/api/meta").json()["custom_fields"]] == ["instrument", "uniform"]


def test_member_form_and_self_service(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    add_board_only_field(anna)
    r = anna.put("/api/members/M0004", {"custom.intern": "zahlt bar", "custom.uniform": "7"})
    assert r.status_code == 200, r.text
    assert r.json()["changed"] == ["custom.uniform", "custom.intern"]
    assert anna.get("/api/members/M0004").json()["member"]["custom"] == {
        "instrument": "Schlagzeug", "uniform": "7", "intern": "zahlt bar"}
    assert anna.get("/api/members", params={"q": "zahlt bar"}).json()["rows"][0]["id"] == "M0004"
    assert anna.put("/api/members/M0004", {"custom.instrument": "Harfe"}).status_code == 422

    me = dario.get("/api/me").json()["member"]
    assert me["custom"] == {"instrument": "Schlagzeug", "uniform": "7"}       # not the board-only field
    assert dario.get("/api/dashboard").json()["me"]["custom"] == me["custom"]
    r = dario.put("/api/me", {"custom.instrument": "Posaune", "custom.uniform": "99", "custom.intern": "x"})
    assert r.status_code == 200 and r.json()["changed"] == ["custom.instrument"]
    assert Members(demo).get("M0004")["custom"] == {"instrument": "Posaune", "uniform": "7", "intern": "zahlt bar"}
    assert dario.put("/api/me", {"custom.instrument": "Posaune"}, csrf=False).status_code == 403
    # another member's record stays closed
    assert dario.put("/api/members/M0004", {"custom.uniform": "1"}).status_code == 403


def test_csv_and_personal_data_export_include_every_value(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    add_board_only_field(anna)
    anna.put("/api/members/M0004", {"custom.intern": "zahlt bar"})
    rows = [f for f in anna.get("/api/admin/settings").json()["member_fields"] if f["key"] != "uniform"]
    assert anna.put("/api/admin/settings", settings_body(anna, member_fields=rows)).status_code == 200

    text = anna.get("/api/members/export.csv").content.decode("utf-8-sig")
    table = list(csv.DictReader(io.StringIO(text), delimiter=";"))
    head = text.splitlines()[0].split(";")
    assert head[-3:] == ["custom.instrument", "custom.intern", "custom.uniform"]   # removed field last
    dario_row = next(r for r in table if r["id"] == "M0004")
    assert (dario_row["custom.instrument"], dario_row["custom.intern"], dario_row["custom.uniform"]) == (
        "Schlagzeug", "zahlt bar", "14")
    assert client_for("dario").get("/api/members/export.csv").status_code == 403

    data = json.loads(dario.get("/api/me/export.json").content)    # Art. 25 DSG: everything, also hidden
    assert data["member"]["custom"] == {"instrument": "Schlagzeug", "uniform": "14", "intern": "zahlt bar"}
    assert data["custom_fields"] == {"instrument": "Instrument", "intern": "Intern"}
    assert "uniform" not in dario.get("/api/me").json()["member"].get("custom", {})   # removed: not shown


def test_csv_import_takes_custom_columns(tmp_path, demo):
    from zaeme.cli import main
    path = tmp_path / "import.csv"
    path.write_text("first_name;last_name;custom.instrument;custom.nichts\nIda;Neu;Posaune;x\n", encoding="utf-8")
    assert main(["import-members", str(demo.path), str(path)]) == 0
    ida = next(m for m in Members(demo).all() if m["first_name"] == "Ida")
    assert ida["custom"] == {"instrument": "Posaune"}


def test_serialized_values_are_strings_and_members_see_only_visible_ones():
    from zaeme.api import serialize as S
    m = {"id": "M0001", "first_name": "Ida", "last_name": "Muster", "notes": "intern",
         "custom": {"uniform": 12, "intern": "x", "leer": None}}   # hand-edited member file
    assert S.member(m)["custom"] == {"uniform": "12", "intern": "x"}
    own = S.member(m, scope="self", visible=["uniform"])
    assert own["custom"] == {"uniform": "12"} and "notes" not in own
    assert "custom" not in S.member(m, scope="self") and "custom" not in S.member(m, scope="address")
