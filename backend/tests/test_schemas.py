"""The typed API: response models on every JSON route, the OpenAPI schema for api-types.ts."""

import json

import pytest
from pydantic import ValidationError

from conftest import make_app
from zaeme.api import schemas
from zaeme.api.openapi import schema
from zaeme.core.ledger import Ledger


def test_every_json_route_has_a_response_model():
    """A new route without a model would be `unknown` in the SPA: give it one, or mark it a file
    (``schemas.file(...)``)."""
    missing, checked = [], 0
    for path, ops in schema()["paths"].items():
        for method, op in ops.items():
            for code, resp in op["responses"].items():
                if not code.startswith("2") or resp.get("description") == "A file":
                    continue
                checked += 1
                if not resp.get("content", {}).get("application/json", {}).get("schema"):
                    missing.append(f"{method.upper()} {path}")
    assert missing == [] and checked > 60


def test_strict_mode_rejects_undeclared_fields():
    assert schemas.STRICT  # switched on in conftest.py
    with pytest.raises(ValidationError, match="undeclared response fields"):
        schemas.MessageOut.model_validate({"message": "ok", "secret": "x"})
    # open records (a member's own fields) keep what is stored
    m = schemas.Member.model_validate({"id": "M1", "name": "A", "status_label": "", "category_label": "", "tshirt": "L",
                                       "postcode": 3000})
    assert m.model_dump() == {"id": "M1", "name": "A", "status_label": "", "category_label": "", "tshirt": "L",
                              "postcode": "3000"}


def test_parts_not_set_stay_out_of_the_answer():
    """A field with a default that the handler does not set is not sent (e.g. the board's dashboard
    figures for a plain member), so nobody sees that the key exists."""
    class Part(schemas.Partial):
        always: str
        board: int | None = None

    assert Part.model_validate({"always": "x"}).model_dump() == {"always": "x"}
    assert Part.model_validate({"always": "x", "board": None}).model_dump() == {"always": "x", "board": None}


def test_openapi_schema_without_server_or_data():
    a, b = schema(), schema()
    assert a == b                                     # stable: the generated file only changes with the models
    text = json.dumps(a)
    assert '"title": "Member Id"' not in text         # generated titles are dropped …
    assert a["info"]["title"] == "Zäme API"           # … but not the API's own
    comp = a["components"]["schemas"]
    assert comp["Invoice"]["properties"]["open"]["type"] == "string"   # money is a string, never a number
    assert comp["Invoice"]["properties"]["status"]["type"] == "string"
    assert "title" in comp["Meeting"]["properties"]   # a field called title stays
    assert not any("__" in name for name in comp)     # no two models share a name
    ok = a["paths"]["/api/invoices/{number}"]["get"]["responses"]["200"]["content"]["application/json"]
    assert ok["schema"] == {"$ref": "#/components/schemas/InvoiceView"}
    pdf = a["paths"]["/api/invoices/{number}/pdf"]["get"]["responses"]["200"]["content"]
    assert list(pdf) == ["application/pdf"]
    # the dashboard's board parts are optional, the member's own part is always there
    assert set(comp["Dashboard"]["required"]) == {"me", "my_invoices"}


def test_spa_pages_validate_against_their_models(demo, client_for):
    """Every page the SPA reads, as the board and as a plain member: with STRICT on, a field the
    handler sends but the model lacks (or a missing one) fails here."""
    ledger = Ledger(demo)
    inv = ledger.invoices()[0]
    txn = ledger.transactions()[-1]
    board = client_for("anna")
    for url in ["/api/session", "/api/meta", "/api/dashboard", "/api/me", "/api/me/totp", "/api/me/resign",
                "/api/members", "/api/members?status=all", "/api/members/M0001", "/api/finance",
                "/api/finance/journal", "/api/finance/journal?account=Assets:1020", "/api/finance/accounts",
                "/api/finance/reports", "/api/finance/close", f"/api/finance/transactions/{txn.id}",
                "/api/invoices", "/api/invoices?status=all", f"/api/invoices/{inv.number}", "/api/reminders",
                "/api/bank/imports", "/api/admin/users", "/api/admin/settings", "/api/admin/data",
                "/api/admin/modules", "/api/admin/mail", "/api/groups", "/api/meetings", "/api/apply",
                "/api/instance", "/healthz"]:
        r = board.get(url)
        assert r.status_code == 200, (url, r.text)
    dash = board.get("/api/dashboard").json()
    assert isinstance(dash["finance"]["open_total"], str) and "members" in dash
    member = client_for("dario")
    for url in ["/api/session", "/api/dashboard", "/api/me", "/api/groups", "/api/meetings"]:
        assert member.get(url).status_code == 200, url
    own = member.get("/api/me").json()["member"]
    assert "notes" not in own and "no_reminders" not in own   # the board's fields stay out, not even null


def test_settings_form_gets_defaults_for_missing_values(demo):
    cfg = demo.settings
    cfg.pop("statutes_url", None)
    with demo.write("Statuten-Link entfernt"):
        demo.save_settings(cfg)
    from conftest import Client
    c = Client(make_app(demo.path))
    c.login("anna")
    out = c.get("/api/admin/settings").json()
    assert out["statutes_url"] == "" and out["fiscal_year_start_month"] == 1


# ---------------------------------------------------------------- request bodies
def test_every_json_write_route_takes_a_request_model():
    """A write's body is a named model in the schema (``Model<"…">`` and ``Payload<…>`` in the SPA):
    no loose ``dict``. File uploads are multipart forms, some routes take no body at all; the
    OpenID provider's back-channel logout is a form (``logout_token``) as its standard says."""
    loose, typed = [], 0
    for path, ops in schema()["paths"].items():
        for method, op in ops.items():
            if method == "get" or "requestBody" not in op:
                continue
            content = op["requestBody"]["content"]
            if "multipart/form-data" in content:
                continue
            if "application/x-www-form-urlencoded" in content:
                assert path == "/api/auth/oidc/backchannel-logout", path
                continue
            ref = content["application/json"]["schema"].get("$ref", "")
            if not (ref.startswith("#/components/schemas/") and op["requestBody"].get("required")):
                loose.append(f"{method.upper()} {path}")
            typed += 1
    assert loose == [] and typed > 60


def test_member_request_models_cover_the_member_fields():
    from zaeme.core.members import BOARD_FIELDS, SELF_FIELDS
    assert set(schemas.MeIn.model_fields) == {k for k, __, ___ in SELF_FIELDS}
    assert set(schemas.MemberIn.model_fields) == {k for k, __, ___ in SELF_FIELDS + BOARD_FIELDS}
    comp = schema()["components"]["schemas"]
    # custom fields (custom.<key>) are the extra keys: strings
    assert comp["MemberIn"]["additionalProperties"]["anyOf"][0] == {"type": "string"}
    body = schemas.MemberIn.model_validate({"city": "Thun", "custom.instrument": "Horn"})
    assert body.given() == {"city": "Thun", "custom.instrument": "Horn"}   # unset fields stay out


def test_member_bodies_keep_their_rules(client_for, demo):
    from test_member_fields import with_fields
    with_fields(demo)
    anna, dario = client_for("anna"), client_for("dario")
    r = anna.put("/api/members/M0004", {"city": "Thun", "custom.instrument": "Posaune", "custom.schuhe": "42"})
    assert r.status_code == 200, r.text
    m = anna.get("/api/members/M0004").json()["member"]
    assert m["city"] == "Thun" and m["custom"]["instrument"] == "Posaune" and m["first_name"]   # the rest unchanged
    # a wrong type: 422 with the field, in the user's language
    r = anna.put("/api/members/M0004?lang=fr", {"city": ["Thun"]})
    assert r.status_code == 422 and r.json()["fields"] == ["city"]
    assert "invalides" in r.json()["message"]
    # the core's own checks still answer with their message
    r = anna.post("/api/members?lang=de", {"first_name": "Ida", "last_name": "Neu", "custom.schuhe": "viele"})
    assert r.status_code == 422 and "Schuhgrösse" in r.json()["message"]
    r = anna.post("/api/members", {"first_name": "Ida", "last_name": "Neu", "no_reminders": True})
    assert r.status_code == 201 and r.json()["member"]["no_reminders"] is True
    # a member changes their own fields only: the board's are ignored, as before
    r = dario.put("/api/me", {"city": "Zug", "notes": "selbst", "category": "ehren", "no_group_mail": "1"})
    assert r.status_code == 200
    own = anna.get(f"/api/members/{r.json()['member']['id']}").json()["member"]
    assert own["city"] == "Zug" and own.get("notes", "") != "selbst" and own["category"] != "ehren" and own["no_group_mail"]
    # permission and CSRF as before
    assert dario.post("/api/members", {"first_name": "X", "last_name": "Y"}).status_code == 403
    assert anna.put("/api/members/M0004", {"city": "Bern"}, csrf=False).status_code == 403


def test_provisioning_checks_the_token_before_the_body(tmp_path):
    from conftest import Client
    c = Client(make_app(tmp_path / "p", provision_token="tok"))
    assert c.c.post("/api/instance/provision", json={"name": 5}).status_code == 401
    r = c.c.post("/api/instance/provision", json={"name": "Verein"}, headers={"Authorization": "Bearer tok"})
    assert r.status_code == 422 and set(r.json()["fields"]) == {"first_name", "last_name"}
    req = schema()["paths"]["/api/instance/provision"]["post"]["requestBody"]
    assert req["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/Provision"}
