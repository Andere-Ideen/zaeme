"""Module "twint": TWINT codes per group or event (QR code, poster), payouts booked per code."""

import datetime as dt
import json
from decimal import Decimal

import pytest

from zaeme.core.ledger import Ledger
from zaeme.modules.events import core as EV
from zaeme.modules.twint import core as T

LINK = "https://pay.twint.example/abc123"
YESTERDAY = (dt.date.today() - dt.timedelta(days=1)).isoformat()
def _png() -> bytes:
    import io
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(out, "PNG")
    return out.getvalue()


PNG = _png()


def switch_on(repo, on=True):
    with repo.write("TWINT ein"):
        cfg = dict(repo.settings)
        cfg["modules"] = {**(cfg.get("modules") or {}), "twint": on}
        repo.save_settings(cfg)


@pytest.fixture
def twint(demo):
    """The demo with the module on, the working group "fest" (leader carla, members dario and
    erika) and a public event of it."""
    from zaeme.core.auth import Users
    from zaeme.core.members import Members
    from zaeme.modules.groups import core as G
    switch_on(demo)
    with demo.write("Gruppe und Anlass"):
        gs = G.Groups(demo, Members(demo), Users(demo))
        g = gs.get("fest") or gs.create("Fest", key="fest")
        gs.update(g, members=["M0003", "M0004", "M0005"], leaders=["M0003"])
        day = (dt.date.today() + dt.timedelta(days=20)).isoformat()
        EV.create(demo, {"title": "Sommerfest", "start": f"{day}T18:00", "places": 50, "public": True, "group": "fest"}, "anna")
    return demo


def event_id(repo):
    return EV.records(repo)[0]["id"]


def put(client, url, data):
    return client.c.put(url, data=data, headers=client._headers(True))


def add(client, **data):
    files = data.pop("files", None)
    return client.post("/api/twint", data={"name": "Spenden", "link": LINK, **data}, files=files)


# ---------------------------------------------------------------- core

def test_links_must_be_https(repo):
    assert T.check_link(f"  {LINK} ") == LINK
    for bad in ("http://pay.example/x", "javascript:alert(1)", "https://", "https://a b.ch/", "https://x.ch/" + "a" * 600):
        with pytest.raises(T.TwintError):
            T.check_link(bad)


def test_qr_svg_and_poster(repo):
    svg = T.qr_svg(LINK)
    assert svg.startswith("<?xml") and "<svg" in svg
    assert T.poster(repo.settings, {"name": "Kuchenverkauf", "link": LINK}).startswith(b"%PDF")


def test_payout_books_gross_fee_and_clearing_with_the_project(twint):
    ledger = Ledger(twint)
    with twint.write("Code"):
        code = T.create(twint, ledger, {"name": "Konzert", "link": LINK, "project": "konzert"}, user="beat")
    assert code["account"] == ledger.account_by_role("donations").name
    assert T.next_id(twint) == f"T{int(code['id'][1:]) + 1:04d}"
    with twint.write("Auszahlung"):
        lines = T.payout_lines(twint, [{"code": code["id"], "gross": "200.00", "fee": "2.60"}])
        ids = T.book_payout(ledger, twint.settings, lines, date=YESTERDAY, user="beat", reference="Woche 47")
    t = ledger.txn(ids[0])
    amounts = {p.account: p.amount for p in t.postings}
    clearing = T.clearing_account(ledger, create=False)
    assert clearing.endswith("1090-TWINT-(Durchlaufkonto)") or "1090" in clearing
    assert amounts[clearing] == Decimal("197.40") and amounts[code["account"]] == Decimal("-200.00")
    assert amounts[ledger.by_number("6900")] == Decimal("2.60")
    assert t.project == "konzert" and t.kind == "twint" and t.meta["twint"] == code["id"]
    assert T.clearing_balance(ledger) == Decimal("197.40")


@pytest.mark.parametrize("line, message", [
    ({"code": "T0999", "gross": "5"}, "nicht gefunden"),
    ({"code": "T0001", "gross": "0"}, "grösser als 0"),
    ({"code": "T0001", "gross": "5", "fee": "6"}, "Gebühr"),
])
def test_payout_lines_are_checked(twint, line, message):
    with twint.write("Code"):
        code = T.create(twint, Ledger(twint), {"name": "A", "link": LINK}, user="beat")
    if line["code"] == "T0001":
        line = {**line, "code": code["id"]}
    with pytest.raises(T.TwintError, match=message):
        T.payout_lines(twint, [line])


def test_a_code_needs_a_link_or_an_image(twint):
    with pytest.raises(T.TwintError, match="Zahlungslink"):
        with twint.write("Code"):
            T.create(twint, Ledger(twint), {"name": "A"}, user="beat")


# ---------------------------------------------------------------- API

def test_switched_off_404_and_data_back(client_for, twint):
    beat = client_for("beat")
    code = add(beat).json()["code"]
    switch_on(twint, False)
    assert beat.get("/api/twint").status_code == 404
    assert beat.get(f"/api/twint/{code['id']}/qr.svg").status_code == 404
    switch_on(twint)
    assert code["id"] in [c["id"] for c in beat.get("/api/twint").json()["rows"]]


def test_off_for_data_without_modules_key(repo):
    from zaeme.core import modules as M
    assert "twint" not in M.chosen({})


def test_treasurer_adds_codes_and_books_a_payout(client_for, twint):
    beat = client_for("beat")
    r = add(beat, account=Ledger(twint).by_number("3400"), project="konzert")
    assert r.status_code == 201, r.text
    code = r.json()["code"]
    assert code["account_label"] and code["project"] == "konzert" and code["can_edit"]
    assert beat.get(f"/api/twint/{code['id']}/qr.svg").headers["content-type"].startswith("image/svg")
    assert beat.get(f"/api/twint/{code['id']}/poster.pdf").content.startswith(b"%PDF")
    r = beat.post("/api/twint/payouts", data={"date": YESTERDAY, "reference": "KW 47",
                                              "lines": json.dumps([{"code": code["id"], "gross": "50.00", "fee": "0.65"}])},
                  files={"statement": ("abrechnung.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 201, r.text
    txn = beat.get(f"/api/finance/transactions/{r.json()['ids'][0]}").json()["txn"]
    assert txn["document"].startswith("documents/") and txn["project"] == "konzert"
    view = beat.get("/api/twint/payouts").json()
    assert view["rows"][0]["gross"] == "50.00" and view["rows"][0]["net"] == "49.35"
    assert view["clearing_balance"] == "49.35" and view["total_fee"] == "0.65"
    assert beat.post("/api/twint/payouts", data={"date": YESTERDAY, "lines": "nonsense"}).status_code == 422


def test_group_leaders_add_codes_for_their_group_only(client_for, twint):
    carla, dario, erika = client_for("carla"), client_for("dario"), client_for("erika")
    assert add(dario, group="fest").status_code == 403                    # a member, no leader
    r = add(carla, group="fest", account=Ledger(twint).by_number("3800"), project="konzert")
    assert r.status_code == 201, r.text
    code = r.json()["code"]
    stored = T.get(twint, code["id"])
    assert stored["project"] == "" and stored["account"] == Ledger(twint).account_by_role("donations").name
    assert add(carla, group="").status_code == 403
    # the group's members see it on the group page, others not
    assert code["id"] in [c["id"] for c in erika.get("/api/twint/attached?group=fest").json()["rows"]]
    assert erika.get(f"/api/twint/{code['id']}/qr.svg").status_code == 200
    # a plain member cannot change it
    assert put(dario, f"/api/twint/{code['id']}", {"name": "x", "link": LINK, "group": "fest"}).status_code == 404


def test_event_codes_are_public_with_a_public_event(client_for, twint):
    beat, anon = client_for("beat"), client_for()
    ev = event_id(twint)
    code = add(beat, event=ev).json()["code"]
    assert T.get(twint, code["id"])["account"] == Ledger(twint).by_number("3400")
    pub = anon.get(f"/api/public/twint?event={ev}").json()["codes"]
    assert code["id"] in [c["id"] for c in pub]
    assert anon.get(f"/api/public/twint/{code['id']}/qr.svg").status_code == 200
    other = add(beat).json()["code"]                                        # not on an event: not public
    assert anon.get(f"/api/public/twint/{other['id']}/qr.svg").status_code == 404
    assert anon.get("/api/twint").status_code == 401


def test_image_code_and_archive(client_for, twint):
    beat = client_for("beat")
    r = add(beat, link="", files={"image": ("sticker.png", PNG, "image/png")})
    assert r.status_code == 201, r.text
    code = r.json()["code"]
    assert code["has_image"] and code["image_type"] == "png"
    assert beat.get(f"/api/twint/{code['id']}/image").content == PNG
    assert beat.get(f"/api/twint/{code['id']}/qr.svg").status_code == 404
    r = put(beat, f"/api/twint/{code['id']}", {"name": "Alt", "archived": "true"})
    assert r.status_code == 200 and r.json()["code"]["archived"]
    assert add(beat, link="", files={"image": ("x.exe", b"MZ", "application/octet-stream")}).status_code == 422


def test_permissions_and_csrf(client_for, twint):
    dario = client_for("dario")
    assert dario.get("/api/twint/payouts").status_code == 403
    assert dario.post("/api/twint/payouts", data={"date": YESTERDAY, "lines": "[]"}).status_code == 403
    assert client_for("carla").post("/api/twint/payouts", data={"date": YESTERDAY, "lines": "[]"}).status_code == 403
    beat = client_for("beat")
    r = beat.post("/api/twint", data={"name": "x", "link": LINK}, csrf=False)
    assert r.status_code == 403


def test_bank_import_suggests_the_clearing_account_for_twint_payouts(client_for, twint):
    from test_bank import camt053, entry, tx
    beat = client_for("beat")
    code = add(beat).json()["code"]
    beat.post("/api/twint/payouts", data={"date": YESTERDAY, "lines": json.dumps([{"code": code["id"], "gross": "10"}])})
    xml = camt053(entry("9.87", tx("9.87", name="TWINT Acquiring AG", ustrd="Auszahlung", svcr="T1"), svcr="TE1"),
                  entry("30.00", tx("30.00", name="Gertrud", ustrd="Geschenk", svcr="G1"), svcr="GE1"))
    r = beat.post("/api/bank/imports", files={"file": ("auszug.xml", xml, "application/xml")})
    lines = beat.get(f"/api/bank/imports/{r.json()['token']}").json()["lines"]
    clearing = T.clearing_account(Ledger(twint), create=False)
    assert [ln["account"] for ln in lines] == [clearing, None]


def test_leaders_attach_codes_only_where_they_lead(client_for, twint):
    carla, beat = client_for("carla"), client_for("beat")
    with twint.write("Anlass ohne Gruppe"):
        day = (dt.date.today() + dt.timedelta(days=30)).isoformat()
        foreign = EV.create(twint, {"title": "Vorstandsessen", "start": f"{day}T19:00", "public": True}, "anna")
    assert add(carla, group="fest", event=foreign["id"]).status_code == 403     # leads fest, not that event
    code = add(carla, group="fest").json()["code"]
    assert put(carla, f"/api/twint/{code['id']}", {"name": "x", "link": LINK, "group": "fest", "event": foreign["id"]}).status_code == 403
    # a save without the fields keeps where the code is
    r = put(carla, f"/api/twint/{code['id']}", {"name": "Neu", "link": LINK})
    assert r.status_code == 200 and T.get(twint, code["id"])["group"] == "fest"
    # the treasurer may put it anywhere
    assert put(beat, f"/api/twint/{code['id']}", {"name": "x", "link": LINK, "group": "fest", "event": foreign["id"]}).status_code == 200


def test_an_image_must_be_what_its_name_says(twint):
    for name, data in (("x.png", b"<html>hi</html>"), ("x.pdf", b"not a pdf"), ("x.jpg", PNG)):
        with pytest.raises(T.TwintError):
            T.check_image(name, data)
    assert T.check_image("x.PNG", PNG) == "png" and T.check_image("s.pdf", b"%PDF-1.4 x") == "pdf"


# ---------------------------------------------------------------- project and account of a code

def close_project(repo, key="konzert"):
    with repo.write("Projekt abgeschlossen"):
        cfg = dict(repo.settings)
        cfg["projects"] = [{**p, "active": False} if p.get("key") == key else p for p in cfg.get("projects") or []]
        repo.save_settings(cfg)


def test_group_page_gives_the_treasurer_accounts_and_projects(client_for, twint):
    beat, carla = client_for("beat"), client_for("carla")
    view = beat.get("/api/twint/attached?group=fest").json()
    assert view["can_manage"] and view["income_accounts"] and "konzert" in [p["key"] for p in view["projects"]]
    view = carla.get("/api/twint/attached?group=fest").json()           # a leader chooses neither
    assert not view["can_manage"] and view["income_accounts"] == [] and view["projects"] == []


def test_a_save_without_the_project_field_keeps_the_project(client_for, twint):
    beat = client_for("beat")
    code = add(beat, group="fest", project="konzert").json()["code"]
    r = put(beat, f"/api/twint/{code['id']}", {"name": "Neu", "link": LINK, "group": "fest"})
    assert r.status_code == 200, r.text
    assert T.get(twint, code["id"])["project"] == "konzert"
    # choosing "no project" still clears it
    assert put(beat, f"/api/twint/{code['id']}", {"name": "Neu", "link": LINK, "project": ""}).status_code == 200
    assert T.get(twint, code["id"])["project"] == ""


def test_a_project_closed_since_takes_the_payouts_and_stays_on_the_code(client_for, twint):
    beat = client_for("beat")
    code = add(beat, project="konzert").json()["code"]
    other = add(beat, name="Andere").json()["code"]
    close_project(twint)
    r = beat.post("/api/twint/payouts", data={"date": YESTERDAY,
                                              "lines": json.dumps([{"code": code["id"], "gross": "20.00"}])})
    assert r.status_code == 201, r.text
    txn = beat.get(f"/api/finance/transactions/{r.json()['ids'][0]}").json()["txn"]
    assert txn["project"] == "konzert"
    # an unchanged save and archiving keep it
    r = put(beat, f"/api/twint/{code['id']}", {"name": "Konzert", "link": LINK, "project": "konzert", "archived": "true"})
    assert r.status_code == 200, r.text
    assert T.get(twint, code["id"])["project"] == "konzert" and T.get(twint, code["id"])["archived"]
    # a new assignment still needs an active project
    assert put(beat, f"/api/twint/{other['id']}", {"name": "Andere", "link": LINK, "project": "konzert"}).status_code == 422
    assert add(beat, project="konzert").status_code == 422


# ---------------------------------------------------------------- images

def test_a_huge_image_is_refused_with_a_message(twint, monkeypatch):
    import io
    from PIL import Image
    from zaeme.core import images
    out = io.BytesIO()
    Image.new("1", (2000, 2000)).save(out, "PNG")
    monkeypatch.setattr(images, "MAX_PIXELS", 1_000_000)
    with pytest.raises(T.TwintError, match="Megapixel"):
        T.check_image("big.png", out.getvalue())
    monkeypatch.setattr(images, "MAX_PIXELS", 40_000_000)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1_000_000)     # above twice that, Pillow refuses to open it
    with pytest.raises(T.TwintError, match="Megapixel"):
        T.check_image("big.png", out.getvalue())


def test_the_poster_needs_the_codes_own_image_file(client_for, twint):
    beat = client_for("beat")
    code = add(beat, link="", files={"image": ("sticker.png", PNG, "image/png")}).json()["code"]
    assert beat.get(f"/api/twint/{code['id']}/poster.pdf").content.startswith(b"%PDF")
    twint.file(T.IMAGES, f"{code['id']}.png").unlink()
    assert beat.get(f"/api/twint/{code['id']}/poster.pdf").status_code == 404
    # a path outside the codes' images (edited by hand) is not drawn
    other = twint.file("documents", "foto.png")
    other.parent.mkdir(parents=True, exist_ok=True)
    other.write_bytes(PNG)
    with twint.write("Bild von Hand"):
        twint.write_data(f"twint/{code['id']}.yaml", {**T.get(twint, code["id"]), "image": "documents/foto.png"})
    assert beat.get(f"/api/twint/{code['id']}/poster.pdf").status_code == 404


# ---------------------------------------------------------------- who sees a code

def test_external_people_in_the_group_see_its_code(client_for, twint):
    from zaeme.core.auth import Users
    from zaeme.core.members import Members
    from zaeme.modules.groups import core as G
    beat = client_for("beat")
    code = add(beat, group="fest").json()["code"]
    with twint.write("Externe Person"):
        ext = Members(twint).create({"first_name": "Xena", "last_name": "Extern", "status": "external"})
        Users(twint).create("xena", ext["id"], password="demo-passwort-1")
    guest = client_for("xena")
    assert code["id"] not in [c["id"] for c in guest.get("/api/twint/attached?group=fest").json()["rows"]]
    with twint.write("Externe in der Gruppe"):
        gs = G.Groups(twint, Members(twint), Users(twint))
        g = gs.get("fest")
        gs.update(g, members=[*g.members, ext["id"]], leaders=g.leaders)
    assert code["id"] in [c["id"] for c in guest.get("/api/twint/attached?group=fest").json()["rows"]]
    assert guest.get(f"/api/twint/{code['id']}/qr.svg").status_code == 200


def test_a_members_event_code_follows_who_sees_the_event(client_for, twint):
    from zaeme.core.auth import Users
    from zaeme.core.members import Members
    beat = client_for("beat")
    day = (dt.date.today() + dt.timedelta(days=30)).isoformat()
    with twint.write("Anlass nur für Mitglieder"):
        ev = EV.create(twint, {"title": "Vereinsabend", "start": f"{day}T19:00", "places": 30, "public": False}, "anna")
        ext = Members(twint).create({"first_name": "Yves", "last_name": "Extern", "status": "external"})
        Users(twint).create("yves", ext["id"], password="demo-passwort-1")
    code = add(beat, event=ev["id"]).json()["code"]
    public = add(beat, name="Fest", event=event_id(twint)).json()["code"]
    assert client_for("dario").get(f"/api/twint/{code['id']}/qr.svg").status_code == 200    # a member sees it
    guest = client_for("yves")
    assert guest.get(f"/api/twint/{code['id']}/qr.svg").status_code == 404                   # an external person not
    assert code["id"] not in [c["id"] for c in guest.get(f"/api/twint/attached?event={ev['id']}").json()["rows"]]
    assert guest.get(f"/api/twint/{public['id']}/qr.svg").status_code == 200                  # the public event's code yes
