"""Module "addressbooks": vCard 4.0 output, each member's visibility, downloads and permissions, the
provider interface (none, files; dav in test_dav.py) and the desired state it gets."""

import json
import time

import pytest
from pydantic import ValidationError

from conftest import make_app
from zaeme.config import Config
from zaeme.core import provider as P
from zaeme.modules.addressbooks import core as A
from zaeme.modules.addressbooks import vcard as V
from zaeme.modules.groups import core as G


def switch(client, **on):
    return client.put("/api/admin/modules", {"modules": on})


def cards(text):
    """{FN: [content lines]} of a vCard file."""
    out, cur = {}, []
    for line in V.unfold(text):
        if line == "BEGIN:VCARD":
            cur = []
        elif line == "END:VCARD":
            out[next(x[3:] for x in cur if x.startswith("FN:"))] = cur
        elif line:
            cur.append(line)
    return out


def share(client, visibility, fields=("email", "phone")):
    r = client.put("/api/address-books/me", {"visibility": visibility, "fields": list(fields)})
    assert r.status_code == 200, r.text
    return r.json()


def make_group(anna, name="Chor", members=("M0002", "M0004", "M0005")):
    key = anna.post("/api/groups", {"name": name}).json()["group"]["key"]
    assert anna.put(f"/api/groups/{key}", {"members": list(members)}).status_code == 200
    return key


# ---------------------------------------------------------------- vCard

@pytest.mark.parametrize("raw, escaped", [
    ("Muster, Anna", "Muster\\, Anna"),
    ("a;b", "a\\;b"),
    ("C:\\Temp", "C:\\\\Temp"),
    ("Zeile 1\r\nZeile 2\nZeile 3", "Zeile 1\\nZeile 2\\nZeile 3"),
    ("bell\x07 and nul\x00", "bell and nul"),
    ("", ""),
    (None, ""),
])
def test_escape_text_values(raw, escaped):
    assert V.escape(raw) == escaped


def test_compound_values_keep_their_separators():
    assert V.compound("Müller; Söhne", "Anna, Maria", "", "", "") == "Müller\\; Söhne;Anna\\, Maria;;;"


def test_long_lines_are_folded_at_75_octets_never_inside_a_character():
    line = "NOTE:" + "ä" * 100 + "x" * 50
    folded = V.fold(line)
    parts = folded.split("\r\n")
    assert len(parts) > 1 and all(len(p.encode()) <= 75 for p in parts)
    assert all(p.startswith(" ") for p in parts[1:])
    assert "".join([parts[0]] + [p[1:] for p in parts[1:]]) == line     # unfolding gives it back
    assert V.fold("FN:kurz") == "FN:kurz"


def test_a_card_has_version_uid_and_only_what_is_given():
    text = V.card("urn:uuid:1", "Anna", "Muster", email="anna@example.ch", org="Chor; Bern")
    lines = V.unfold(text)
    assert lines[:2] == ["BEGIN:VCARD", "VERSION:4.0"] and lines[-2:] == ["END:VCARD", ""]
    assert text.endswith("\r\n") and "\n" not in text.replace("\r\n", "")
    assert "UID:urn:uuid:1" in lines and "FN:Anna Muster" in lines and "N:Muster;Anna;;;" in lines
    assert "EMAIL;TYPE=home:anna@example.ch" in lines and "ORG:Chor\\; Bern" in lines
    assert not [x for x in lines if x.startswith(("TEL", "ADR", "BDAY", "NOTE"))]
    full = V.unfold(V.card("u", "", "", phone="079 123 45 67", street="Weg 1", postcode="3000", city="Bern",
                           country="CH"))
    assert "FN:u" in full and "TEL;VALUE=text:079 123 45 67" in full
    assert "ADR;TYPE=home:;;Weg 1;Bern;;3000;CH" in full


# ---------------------------------------------------------------- visibility (core)

def test_default_is_board_only_and_choices_are_checked():
    assert A.setting({}) == {"visibility": "board", "fields": ["email", "phone"]}
    assert A.setting({"address_book": {"visibility": "nonsense"}})["visibility"] == "board"
    assert A.setting({"address_book": {"visibility": "groups", "fields": ["address", "iban"]}}) == \
        {"visibility": "groups", "fields": ["address"]}
    with pytest.raises(A.AddressBookError, match="Sichtbarkeit"):
        A.check("everyone", ["email"])
    with pytest.raises(A.AddressBookError, match="Feld"):
        A.check("groups", ["birthdate"])
    with pytest.raises(A.AddressBookError, match="mindestens ein Feld"):
        A.check("groups", [])
    assert A.check("board", []) == {"visibility": "board", "fields": []}


def test_shared_fields_per_kind_of_group():
    hand, board, everyone = G.Group("chor", "Chor"), G.Group(G.AUTO_BOARD, "Vorstand", auto=True), \
        G.Group(G.AUTO_MEMBERS, "Alle", auto=True)
    groups = {"address_book": {"visibility": "groups", "fields": ["email"]}}
    members = {"address_book": {"visibility": "members", "fields": ["phone"]}}
    assert [A.shared_fields({}, g) for g in (hand, board, everyone)] == [None, None, None]
    assert [A.shared_fields(groups, g) for g in (hand, board, everyone)] == [["email"], ["email"], None]
    assert [A.shared_fields(members, g) for g in (hand, board, everyone)] == [["phone"]] * 3


def test_former_members_leave_every_book_and_uids_survive_a_rename(demo):
    gs = G.Groups(demo)
    books = A.Books(demo, gs)
    everyone = gs.get(G.AUTO_MEMBERS)
    uid = books.uid("M0004")
    assert uid.startswith("urn:uuid:") and uid == A.Books(demo, G.Groups(demo)).uid("M0004")
    assert "M0004" in [m["id"] for m, __ in books.entries(everyone, full=True)]
    with demo.write("Umbenannt und Austritt"):
        demo.save_settings({**demo.settings, "name": "Neuer Name"})
        m = gs.members.get("M0004")
        m.update(status="resigned", left="2000-01-01")
        demo.write_data("members/M0004.yaml", m)
    gs = G.Groups(demo)
    books = A.Books(demo, gs)
    assert "M0004" not in [m["id"] for m, __ in books.entries(gs.get(G.AUTO_MEMBERS), full=True)]
    assert "Dario" not in books.directory_vcf() and books.uid("M0004") == uid


# ---------------------------------------------------------------- API: visibility and downloads

def test_peers_see_only_who_shares_and_only_those_fields(client_for):
    anna, dario, erika = client_for("anna"), client_for("dario"), client_for("erika")
    key = make_group(anna)
    # the demo's Dario shares with his groups, Erika with everyone: start from the default here
    share(dario, "board")
    share(erika, "board")
    r = dario.get(f"/api/address-books/groups/{key}.vcf")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/vcard")
    assert f"filename={key}.vcf" in r.headers["content-disposition"]
    assert r.text == ""                                    # nobody shares yet
    share(erika, "groups", ["email"])
    got = cards(dario.get(f"/api/address-books/groups/{key}.vcf").text)
    assert list(got) == ["Erika Jung"] and "EMAIL;TYPE=home:erika@example.ch" in got["Erika Jung"]
    assert not [x for x in got["Erika Jung"] if x.startswith(("ADR", "TEL"))]
    # "my groups" covers hand-made groups, not the automatic group of all members
    assert dario.get("/api/address-books/groups/auto-members.vcf").text == ""
    share(erika, "members", ["email", "address"])
    got = cards(dario.get("/api/address-books/groups/auto-members.vcf").text)
    assert list(got) == ["Erika Jung"] and any(x.startswith("ADR") for x in got["Erika Jung"])
    # the board gets everyone in the group, with all fields
    full = cards(anna.get(f"/api/address-books/groups/{key}.vcf").text)
    assert sorted(full) == ["Beat Kassier", "Dario Beispiel", "Erika Jung"]
    assert any(x.startswith("ADR") for x in full["Beat Kassier"])
    assert not any("IBAN" in x or "BDAY" in x or "NOTE" in x for c in full.values() for x in c)


def test_overview_lists_what_this_login_may_download(client_for):
    anna, dario, carla = client_for("anna"), client_for("dario"), client_for("carla")
    key = make_group(anna)
    me = dario.get("/api/address-books").json()
    assert me["setting"] == {"visibility": "groups", "fields": ["email", "phone"]}     # demo choice
    keys = [b["key"] for b in me["books"]]
    assert key in keys and "auto-members" in keys and A.DIRECTORY not in keys and me["provider"] is None
    assert not any(b["full"] for b in me["books"])
    assert [b["key"] for b in carla.get("/api/address-books").json()["books"]] == \
        ["auto-members", "auto-cat-passiv"]
    board = anna.get("/api/address-books").json()
    assert board["books"][0] == {"key": A.DIRECTORY, "name": "Alle Mitglieder (Vorstand)", "auto": True, "count": 6,
                                 "full": True, "url": "/api/address-books/all.vcf"}
    assert board["provider"]["kind"] == "none" and not board["provider"]["pending"]
    assert {v["key"] for v in board["visibilities"]} == {"board", "groups", "members"}


def test_download_names_are_ascii_whatever_the_category_key():
    from zaeme.modules.addressbooks import api as addressbooks_api
    r = addressbooks_api._vcf("", "auto-cat-członek")
    assert r.headers["content-disposition"] == "attachment; filename=auto-cat-cz_onek.vcf"


def test_permissions_and_csrf(client_for):
    anna, dario, carla, beat = client_for("anna"), client_for("dario"), client_for("carla"), client_for("beat")
    key = make_group(anna)
    assert carla.get(f"/api/address-books/groups/{key}.vcf").status_code == 403      # not in the group
    assert dario.get("/api/address-books/groups/nonexistent.vcf").status_code == 404
    for c in (dario, carla):                                                         # no members.read
        assert c.get("/api/address-books/all.vcf").status_code == 403
    assert cards(beat.get("/api/address-books/all.vcf").text).keys() >= {"Fritz Ehrenmann", "Anna Muster"}
    assert client_for().get("/api/address-books").status_code == 401
    assert client_for().get(f"/api/address-books/groups/{key}.vcf").status_code == 401
    r = dario.put("/api/address-books/me", {"visibility": "members", "fields": ["email"]}, csrf=False)
    assert r.status_code == 403
    r = dario.put("/api/address-books/me", {"visibility": "everyone", "fields": ["email"]})
    assert r.status_code == 422 and "Sichtbarkeit" in r.json()["message"]
    assert dario.post("/api/address-books/sync").status_code == 403
    assert beat.post("/api/address-books/sync").status_code == 403                    # not settings.manage
    r = anna.post("/api/address-books/sync")
    assert r.status_code == 422 and "kein Kalender- und Adressbuch-Server" in r.json()["message"]


def test_only_the_member_changes_the_choice_and_it_is_a_commit(client_for, demo):
    dario = client_for("dario")
    res = share(dario, "members", ["phone"])
    assert res["setting"] == {"visibility": "members", "fields": ["phone"]} and "alle Mitglieder" in res["message"]
    assert demo.history(1)[0]["subject"].startswith("Sichtbarkeit im Adressbuch geändert (M0004) [dario]")
    assert share(dario, "members", ["phone"])["message"] == "Keine Änderung."
    assert demo.read_data("members/M0004.yaml")["address_book"]["visibility"] == "members"
    # the board's member form cannot change it, and the export has it
    anna = client_for("anna")
    anna.put("/api/members/M0004", {"first_name": "Dario", "address_book": {"visibility": "board"}})
    assert demo.read_data("members/M0004.yaml")["address_book"]["visibility"] == "members"
    export = dario.get("/api/me/export.json").json()
    assert export["member"]["address_book"] == {"visibility": "members", "fields": ["phone"]}


def test_a_login_without_member_record_has_no_choice(client_for, demo):
    from zaeme.core.auth import Users
    with demo.write("Login ohne Mitglied"):
        Users(demo).create("extern", None, ["board"], password="demo-passwort-1")
    c = client_for("extern")
    assert c.get("/api/address-books").json()["setting"] is None
    r = c.put("/api/address-books/me", {"visibility": "members", "fields": ["email"]})
    assert r.status_code == 422 and "Mitgliederdatensatz" in r.json()["message"]


def test_module_off_means_404_and_back_on_the_choice_is_still_there(client_for):
    anna, dario = client_for("anna"), client_for("dario")
    share(dario, "members", ["email"])
    assert switch(anna, addressbooks=False).status_code == 200
    for url in ("/api/address-books", "/api/address-books/all.vcf", "/api/address-books/groups/auto-members.vcf"):
        assert anna.get(url).status_code == 404
    assert dario.put("/api/address-books/me", {"visibility": "board", "fields": []}).status_code == 404
    key = make_group(anna)                    # list addresses belong to the module: ignored while off
    assert anna.put(f"/api/groups/{key}", {"list_address": "chor"}).json()["group"]["list_address"] is None
    assert switch(anna, addressbooks=True).status_code == 200
    assert dario.get("/api/address-books").json()["setting"]["visibility"] == "members"
    # it needs groups: off with groups, refused alone
    r = switch(anna, groups=False)
    assert r.status_code == 422 and "Gruppen" in r.json()["message"]


@pytest.mark.parametrize("lang, text", [
    ("fr", "Visibilité inconnue"),
    ("it", "Visibilità sconosciuta"),
    ("en", "Unknown visibility"),
])
def test_messages_follow_the_language(client_for, lang, text):
    dario = client_for("dario")
    r = dario.put(f"/api/address-books/me?lang={lang}", {"visibility": "x", "fields": []})
    assert r.status_code == 422 and text in r.json()["message"]
    names = {b["key"]: b["name"] for b in client_for("anna").get(f"/api/address-books?lang={lang}").json()["books"]}
    assert names[A.DIRECTORY] != "Alle Mitglieder (Vorstand)"


# ---------------------------------------------------------------- list addresses (groups)

def test_list_address_is_set_by_managers_only_and_checked(client_for, demo):
    anna, carla = client_for("anna"), client_for("carla")
    key = make_group(anna, members=("M0003", "M0004"))
    assert anna.put(f"/api/groups/{key}", {"leaders": ["M0003"]}).status_code == 200
    r = anna.put(f"/api/groups/{key}", {"list_address": " Chor.Bern "})
    assert r.status_code == 200 and r.json()["group"]["list_address"] == "chor.bern"
    assert demo.read_data(f"groups/{key}/group.yaml")["list_address"] == "chor.bern"
    assert carla.put(f"/api/groups/{key}", {"list_address": "other"}).status_code == 403   # a leader
    assert carla.put(f"/api/groups/{key}", {"members": ["M0003", "M0004"], "list_address": "chor.bern"}).status_code == 200
    for bad in ("chor@verein.ch", "-chor", "a b", "x" * 70, "a..b"):   # "a..b": two dots in a row are not a valid address
        r = anna.put(f"/api/groups/{key}", {"list_address": bad})
        assert r.status_code == 422 and "Verteileradresse" in r.json()["message"], bad
    other = make_group(anna, "Theater")
    r = anna.put(f"/api/groups/{other}", {"list_address": "chor.bern"})
    assert r.status_code == 422 and "andere Gruppe" in r.json()["message"]
    assert anna.put(f"/api/groups/{key}", {"list_address": ""}).json()["group"]["list_address"] is None
    assert "list_address" not in demo.read_data(f"groups/{key}/group.yaml")


# ---------------------------------------------------------------- provider

def test_provider_configuration():
    assert P.kind(Config()) == "none" and not P.configured(Config())
    assert isinstance(P.get(Config()), P.NoProvider) and isinstance(P.get(None), P.NoProvider)
    with pytest.raises(ValidationError):
        Config(provider={"kind": "ldap"})
    files = P.get(Config(data_dir="/srv/data", provider={"kind": "files"}))
    assert isinstance(files, P.FilesProvider) and str(files.path) == "/srv/data/.zaeme/provider"
    with pytest.raises(ValidationError):
        Config(provider={"kind": "stalwart"})          # gone: any server speaks CalDAV/CardDAV (kind dav)
    assert P.safe_name("auto-cat-gönner") == "auto-cat-gönner" and P.safe_name("../x/y") == "x_y"


def test_files_provider_writes_state_and_removes_books_no_longer_wanted(tmp_path):
    p = P.FilesProvider(tmp_path / "out")
    state = {"format": 1, "groups": [{"key": "a"}], "accounts": [],
             "address_books": [{"key": "a", "vcf": "BEGIN:VCARD\r\n"}, {"key": "b", "vcf": ""}]}
    assert "2 Adressbücher" in p.sync(state)
    assert (tmp_path / "out/address-books/a.vcf").read_bytes() == b"BEGIN:VCARD\r\n"
    written = json.loads((tmp_path / "out/state.json").read_text())
    assert written["address_books"][0] == {"key": "a", "file": "address-books/a.vcf"}
    (tmp_path / "out/notes.txt").write_text("mine")
    p.sync({**state, "address_books": state["address_books"][:1]})
    assert not (tmp_path / "out/address-books/b.vcf").exists() and (tmp_path / "out/notes.txt").exists()
    assert p.status()["written"]


def test_run_skips_unchanged_states_until_the_daily_full_sync(demo, tmp_path):
    cfg = Config(data_dir=demo.path, provider={"kind": "files", "path": str(tmp_path / "out")})
    calls = []

    def build():
        calls.append(1)
        return {"format": 1, "groups": [], "accounts": [], "address_books": []}
    assert "geschrieben" in P.run(demo, cfg, build, now=1000.0)
    assert P.run(demo, cfg, build, now=2000.0) == "unverändert"
    assert "geschrieben" in P.run(demo, cfg, build, now=2000.0, force=True)
    assert "geschrieben" in P.run(demo, cfg, build, now=2000.0 + P.FULL_EVERY)
    P.forget(demo)
    assert "geschrieben" in P.run(demo, cfg, build, now=2000.0 + P.FULL_EVERY + 1)
    assert P.run(demo, Config(data_dir=demo.path), build) == "kein Provider eingerichtet"
    rec = P.last(demo)
    assert rec["kind"] == "files" and rec["error"] == "" and rec["result"]


def test_state_holds_only_the_addresses_accounts_and_lists_need(client_for, demo):
    anna = client_for("anna")
    key = make_group(anna, members=("M0004", "M0006"))
    assert anna.put(f"/api/groups/{key}", {"list_address": "chor"}).status_code == 200
    gs = G.Groups(demo)
    state = A.Books(demo, gs).state(Config(data_dir=demo.path, provider={"kind": "files", "domain": "Verein.CH"}))
    assert state["association"] == {"name": demo.settings["name"], "domain": "verein.ch"}
    chor = next(g for g in state["groups"] if g["key"] == key)
    # Fritz (M0006) has no e-mail address: in the group, not on the list
    assert chor["list_address"] == "chor" and chor["members"] == ["M0004", "M0006"] and chor["list_members"] == ["M0004"]
    assert {a["member_id"] for a in state["accounts"]} == {"M0001", "M0002", "M0003", "M0004", "M0005"}
    assert "M0006" not in {m["id"] for m in state["members"]}
    books = {b["key"]: b for b in state["address_books"]}
    assert books[A.DIRECTORY]["readers"] == ["M0002", "M0001"] and books[A.DIRECTORY]["count"] == 6
    assert books[key]["readers"] == ["M0004"] and books[key]["count"] == 1       # Dario shares (demo)
    assert "Erika" in books["auto-members"]["vcf"] and "Dario" not in books["auto-members"]["vcf"]


def test_writes_through_the_api_ask_for_a_sync_only_with_a_provider(demo, tmp_path):
    from conftest import Client
    pending = lambda: [j for j in demo.jobs.pending() if j.kind == P.JOB]   # noqa: E731
    plain = Client(make_app(demo.path))
    plain.login("dario")
    share(plain, "members", ["email"])
    assert pending() == []
    c = Client(make_app(demo.path, provider={"kind": "files", "path": str(tmp_path / "out")}))
    c.login("dario")
    share(c, "groups", ["email"])
    share(c, "members", ["email"])
    (job,) = pending()                                    # one waiting sync, however many changes
    assert job.not_before > time.time() + P.DEBOUNCE - 10   # debounced
    admin = Client(make_app(demo.path, provider={"kind": "files", "path": str(tmp_path / "out")}))
    admin.login("anna")
    assert admin.post("/api/address-books/sync").json()["message"].startswith("Der Abgleich")
    assert admin.get("/api/address-books").json()["provider"]["pending"]
