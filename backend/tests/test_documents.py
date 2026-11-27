"""Module "documents": statutes, regulations, minutes with versions, for the board or all members."""

import datetime as dt

import pytest

from conftest import PW
from zaeme.core import modules as M
from zaeme.core.auth import Users, has_perm
from zaeme.core.settings import STATUTES_DOCUMENT
from zaeme.core.setup import create_association
from zaeme.modules.documents import core as D

YEAR = dt.date.today().year
DAY = dt.date.today().isoformat()
PDF = b"%PDF-1.4\n% test\n"


def _create(repo, title="Statuten", kind="statutes", visibility="members", date="2020-03-15", name="s.pdf", data=PDF):
    with repo.write("Dokument"):
        return D.create(repo, {"title": title, "kind": kind, "visibility": visibility, "date": date}, name, data,
                        by="M0001", user="anna")


# ---------------------------------------------------------------- core

def test_create_and_new_version_keep_the_old_one(repo):
    doc = _create(repo, title="  Statuten  des   Vereins ", name="Statuten 2020.pdf")
    assert doc["id"] == "DOK0001" and doc["title"] == "Statuten des Vereins" and doc["date"] == "2020-03-15"
    assert [(v["n"], v["file"], v["name"], v["size"], v["by"], v["user"]) for v in doc["versions"]] == [
        (1, "v1.pdf", "Statuten 2020.pdf", len(PDF), "M0001", "anna")]
    with repo.write("neue Fassung"):
        doc = D.add_version(repo, D.get(repo, "DOK0001"), "neu.odt", b"odt-data", date="20.03.2025", note=" GV 2025 ",
                            by="M0002", user="beat")
    assert doc["date"] == "2025-03-20" and [v["file"] for v in doc["versions"]] == ["v1.pdf", "v2.odt"]
    assert D.current(doc)["note"] == "GV 2025" and D.current(doc)["date"] == "2025-03-20"
    folder = repo.path / "documents" / "association" / "DOK0001"
    assert (folder / "v1.pdf").read_bytes() == PDF and (folder / "v2.odt").read_bytes() == b"odt-data"
    assert D.path(repo, doc, D.version(doc, 1)) == folder / "v1.pdf" and D.version(doc, 3) is None
    assert D.path(repo, doc, {"file": "../../../settings.yaml"}) is None
    assert D.download_name(doc, D.version(doc, 2)) == "neu.odt" and D.inline(D.version(doc, 1))
    assert not D.inline(D.version(doc, 2))
    with repo.write("ohne Datum"):
        doc = D.add_version(repo, doc, "c.pdf", PDF)
    assert doc["date"] == "2025-03-20" and len(doc["versions"]) == 3   # no date: the document's stays
    assert repo.history()[0]["subject"] == "ohne Datum"


def test_order_visibility_and_current_statutes(repo):
    old = _create(repo, title="Alte Statuten", date="2010-01-01")
    _create(repo, title="Protokoll", kind="minutes", visibility="board", date="2026-01-15")
    new = _create(repo, title="Statuten", date="2024-03-15")
    _create(repo, title="Entwurf Statuten", visibility="board", date="2026-05-01")   # not for the members yet
    _create(repo, title="Reglement", kind="regulation", date="2025-01-01")
    assert [d["title"] for d in D.records(repo)] == ["Entwurf Statuten", "Statuten", "Alte Statuten", "Reglement",
                                                     "Protokoll"]
    assert D.current_statutes(repo)["id"] == new["id"]
    with repo.write("archiviert"):
        D.update(repo, new, {}, archived=True)
    assert D.current_statutes(repo)["id"] == old["id"]
    assert not D.visible(D.get(repo, "DOK0002"), False) and D.visible(D.get(repo, "DOK0002"), True)
    assert D.visible(old, False)
    assert D.get(repo, "../settings") is None and D.get(repo, "DOK0099") is None


def test_update_keeps_missing_fields_and_archives(repo):
    doc = _create(repo)
    with repo.write("x"):
        doc = D.update(repo, doc, {"title": "Statuten 2024", "visibility": "board"})
    assert (doc["title"], doc["kind"], doc["date"], doc["visibility"]) == ("Statuten 2024", "statutes", "2020-03-15", "board")
    with repo.write("x"):
        doc = D.update(repo, doc, {}, archived=True)
    assert doc["archived"] == DAY
    with pytest.raises(ValueError, match="archiviert"):
        with repo.write("x"):
            D.add_version(repo, doc, "a.pdf", PDF)
    with repo.write("x"):
        doc = D.update(repo, doc, {}, archived=False)
    assert "archived" not in doc and len(doc["versions"]) == 1


@pytest.mark.parametrize("data, name, content, message", [
    ({"title": ""}, "a.pdf", PDF, "Titel"),
    ({"title": "x" * 151}, "a.pdf", PDF, "zu lang"),
    ({"title": "A", "kind": "secret"}, "a.pdf", PDF, "Unbekannte Art"),
    ({"title": "A", "visibility": "public"}, "a.pdf", PDF, "Unbekannte Sichtbarkeit"),
    ({"title": "A", "date": "gestern"}, "a.pdf", PDF, "Ungültiges Datum"),
    ({"title": "A", "note": "x" * 301}, "a.pdf", PDF, "zu lang"),
    ({"title": "A"}, "a.html", b"<script>", "als PDF"),
    ({"title": "A"}, "ohne-endung", PDF, "als PDF"),
    ({"title": "A"}, "a.pdf", b"", "leer"),
    ({"title": "A"}, "a.pdf", b"x" * (D.MAX_FILE + 1), "zu gross"),
])
def test_create_checks_its_input(repo, data, name, content, message):
    with pytest.raises(ValueError, match=message):
        with repo.write("x"):
            D.create(repo, data, name, content)
    assert not D.records(repo) and not (repo.path / "documents" / "association").exists()


def test_off_for_new_associations_with_its_permission(tmp_path):
    repo, *__ = create_association(tmp_path / "neu", name="Neu", first_name="A", last_name="B")
    assert "documents" not in M.enabled(repo.settings)
    assert "*.pdf binary" in (repo.path / ".gitattributes").read_text()   # git never diffs a PDF as text
    assert tuple(M.MODULES["documents"].permissions) == ("documents.manage",)
    assert "documents.manage" in M.hidden_permissions(repo.settings)
    assert has_perm(["board"], "documents.manage") and has_perm(["admin"], "documents.manage")
    assert not has_perm(["treasurer", "auditor", "member"], "documents.manage")


# ---------------------------------------------------------------- API

def test_demo_documents_members_see_theirs(client_for):
    anna, dario = client_for("anna"), client_for("dario")
    board = anna.get("/api/documents").json()
    assert [(d["id"], d["kind"], d["visibility"], d["version"]) for d in board["rows"]] == [
        ("DOK0001", "statutes", "members", 2), ("DOK0002", "regulation", "members", 1),
        ("DOK0003", "minutes", "board", 1)]
    assert board["statutes"] == "DOK0001" and board["rows"][0]["statutes"] is True
    assert board["kinds"]["statutes"] == "Statuten" and board["visibilities"]["board"] == "nur Vorstand"
    assert board["rows"][0]["kind_label"] == "Statuten" and board["rows"][0]["date"] == f"{YEAR - 1}-03-20"
    mine = dario.get("/api/documents").json()
    assert [d["id"] for d in mine["rows"]] == ["DOK0001", "DOK0002"]
    for url in ("/api/documents/DOK0003", "/api/documents/DOK0003/file", "/api/documents/DOK0003/versions/1"):
        assert dario.get(url).status_code == 404       # as if it did not exist
        assert anna.get(url).status_code == 200
    view = dario.get("/api/documents/DOK0001").json()
    assert [(v["n"], v["by"], v["date"]) for v in view["versions"]] == [
        (2, "Anna Muster", f"{YEAR - 1}-03-20"), (1, "Anna Muster", f"{YEAR - 6}-03-15")]
    assert view["history"] == [] and view["kinds"]["minutes"] == "Protokoll"   # commits carry e-mail addresses
    assert anna.get("/api/documents/DOK0001").json()["history"][0]["subject"] == "Demo-Daten angelegt"
    r = dario.get("/api/documents/DOK0001/file")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith("inline") and f"{YEAR - 1}" in r.headers["content-disposition"]
    old = dario.get("/api/documents/DOK0001/versions/1?download=1")
    assert old.status_code == 200 and old.content != r.content and old.headers["content-disposition"].startswith("attachment")
    assert dario.get("/api/documents/DOK0001/versions/9").status_code == 404
    assert dario.get("/api/documents/..%2Fsettings").status_code == 404
    assert anna.get("/api/documents/DOK0099").status_code == 404


def test_board_uploads_versions_and_archives(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    r = anna.post("/api/documents", data={"title": "Jahresbericht", "kind": "report", "date": f"{YEAR}-03-01",
                                          "visibility": "board"},
                  files={"file": ("Bericht.pdf", PDF, "application/pdf")})
    assert r.status_code == 201, r.text
    assert r.json()["document"]["id"] == "DOK0004" and "DOK0004" in r.json()["message"]
    assert demo.history()[0]["subject"] == "Dokument hochgeladen [anna]"
    assert "DOK0004" not in [d["id"] for d in dario.get("/api/documents").json()["rows"]]
    r = anna.put("/api/documents/DOK0004", {"visibility": "members"})
    assert r.status_code == 200 and r.json()["document"]["visibility"] == "members"
    assert "DOK0004" in [d["id"] for d in dario.get("/api/documents").json()["rows"]]
    r = anna.post("/api/documents/DOK0004/versions", data={"note": "Korrektur Seite 2"},
                  files={"file": ("Bericht v2.docx", b"docx", "application/octet-stream")})
    assert r.status_code == 201 and r.json()["document"]["version"] == 2 and "Fassung 2" in r.json()["message"]
    assert r.json()["document"]["name"] == "Bericht v2.docx"
    assert demo.history()[0]["subject"] == "Dokument DOK0004: neue Fassung [anna]"
    assert anna.get("/api/documents/DOK0004/versions/1").content == PDF
    docx = anna.get("/api/documents/DOK0004/file")
    assert docx.content == b"docx" and docx.headers["content-disposition"].startswith("attachment")
    r = anna.put("/api/documents/DOK0004", {"archived": True})
    assert r.status_code == 200 and r.json()["document"]["archived"] == DAY and "archiviert" in r.json()["message"]
    assert anna.post("/api/documents/DOK0004/versions", files={"file": ("x.pdf", PDF)}).status_code == 422
    assert anna.put("/api/documents/DOK0004", {"archived": False}).json()["document"]["archived"] is None
    assert anna.post("/api/documents", data={"title": "X"}).status_code == 422                       # no file
    assert anna.post("/api/documents", data={"title": ""}, files={"file": ("x.pdf", PDF)}).status_code == 422
    assert anna.post("/api/documents", data={"title": "X"}, files={"file": ("x.exe", b"MZ")}).status_code == 422
    assert anna.put("/api/documents/DOK0004", {"kind": "secret"}).status_code == 422
    assert anna.put("/api/documents/DOK0099", {"title": "x"}).status_code == 404
    assert anna.post("/api/documents/DOK0099/versions", files={"file": ("x.pdf", PDF)}).status_code == 404


def test_permissions_and_csrf(client_for, demo):
    with demo.write("Kassierin ohne Vorstand"):
        Users(demo).create("tina", None, ["treasurer"], password=PW)
    tina, carla, dario = client_for("tina"), client_for("carla"), client_for("dario")
    for c in (tina, carla, dario):   # read what is for all members, change nothing
        assert [d["id"] for d in c.get("/api/documents").json()["rows"]] == ["DOK0001", "DOK0002"]
        assert c.post("/api/documents", data={"title": "X"}, files={"file": ("x.pdf", PDF)}).status_code == 403
        assert c.put("/api/documents/DOK0001", {"title": "X"}).status_code == 403
        assert c.post("/api/documents/DOK0001/versions", files={"file": ("x.pdf", PDF)}).status_code == 403
        assert "documents.manage" not in c.get("/api/session").json()["user"]["permissions"]
    beat = client_for("beat")   # treasurer and board
    assert "DOK0003" in [d["id"] for d in beat.get("/api/documents").json()["rows"]]
    anna = client_for("anna")
    assert anna.post("/api/documents", data={"title": "X"}, files={"file": ("x.pdf", PDF)}, csrf=False).status_code == 403
    assert anna.put("/api/documents/DOK0001", {"title": "X"}, csrf=False).status_code == 403
    assert anna.post("/api/documents/DOK0001/versions", files={"file": ("x.pdf", PDF)}, csrf=False).status_code == 403
    anon = client_for()
    for url in ("/api/documents", "/api/documents/DOK0001", "/api/documents/DOK0001/file"):
        assert anon.get(url).status_code == 401
    assert "documents.manage" in anna.get("/api/session").json()["user"]["permissions"]
    assert len(demo.history(50, "documents/association")) == 1   # nothing was written


def test_statutes_link_and_public_statutes(client_for, demo):
    anon, dario, anna = client_for(), client_for("dario"), client_for("anna")
    assert demo.settings["statutes_url"] == STATUTES_DOCUMENT
    r = anon.get("/api/documents/statutes")   # the settings link here: the public application form shows them
    assert r.status_code == 200 and r.content == dario.get("/api/documents/DOK0001/file").content
    cfg = anna.get("/api/admin/settings").json()
    body = {k: v for k, v in cfg.items() if k not in ("languages", "qr_problem", "majorities")}
    assert body["statutes_url"] == STATUTES_DOCUMENT
    body["statutes_url"] = "https://example.ch/statuten.pdf"
    assert anna.put("/api/admin/settings", body).status_code == 200
    assert anon.get("/api/documents/statutes").status_code == 404     # no longer public
    assert dario.get("/api/documents/statutes").status_code == 200    # still there for the members
    body["statutes_url"] = "/api/members"
    assert anna.put("/api/admin/settings", body).status_code == 422
    body["statutes_url"] = STATUTES_DOCUMENT
    assert anna.put("/api/admin/settings", body).status_code == 200
    with demo.write("Statuten nur für den Vorstand"):
        doc = D.get(demo, "DOK0001")
        D.update(demo, doc, {"visibility": "board"})
    assert anon.get("/api/documents/statutes").status_code == 404 and dario.get("/api/documents/statutes").status_code == 404
    modules = {k: True for k in M.MODULES} | {"documents": False}
    assert anna.put("/api/admin/modules", {"modules": modules}).status_code == 200
    assert anna.put("/api/admin/settings", body).status_code == 200   # the link stays while the module is off
    body["statutes_url"] = ""
    assert anna.put("/api/admin/settings", body).status_code == 200
    body["statutes_url"] = STATUTES_DOCUMENT
    assert anna.put("/api/admin/settings", body).status_code == 422   # but can't be set
    assert "Dokumente" in anna.put("/api/admin/settings", body).json()["message"]


def test_application_form_links_the_current_statutes(client_for, demo, monkeypatch):
    from zaeme.modules.applications import api as apply

    monkeypatch.setattr(apply, "MIN_SECONDS", 0)
    with demo.write("Anmeldung offen"):
        demo.save_settings({**demo.settings, "modules": {**demo.settings["modules"], "applications": True}})
    anon = client_for()
    form = anon.get("/api/apply").json()
    assert form["statutes_url"] == STATUTES_DOCUMENT
    data = {"first_name": "Nina", "last_name": "Neu", "street": "Weg", "postcode": "3000", "city": "Bern",
            "email": "nina@example.ch", "category": "aktiv", "consent_privacy": True, "token": form["token"]}
    assert anon.post("/api/apply", data).status_code == 422                            # statutes not confirmed
    assert anon.post("/api/apply", {**data, "consent_statutes": True}).status_code == 201
    nina = next(m for m in client_for("anna").get("/api/members?status=applicant").json()["rows"]
                if m["first_name"] == "Nina")
    record = client_for("anna").get(f"/api/members/{nina['id']}").json()["member"]["application"]
    assert record["statutes_url"] == "/api/documents/DOK0001/versions/2"   # the version the applicant saw
    with demo.write("Dokumente aus"):
        demo.save_settings({**demo.settings, "modules": {**demo.settings["modules"], "documents": False}})
    assert anon.get("/api/apply").json()["statutes_url"] == ""
    assert anon.post("/api/apply", {**data, "email": "o@example.ch"}).status_code == 201   # nothing to confirm


def test_switching_off_hides_routes_keeps_data(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    modules = {k: True for k in M.MODULES}
    assert anna.put("/api/admin/modules", {"modules": modules | {"documents": False}}).status_code == 200
    for url in ("/api/documents", "/api/documents/DOK0001", "/api/documents/DOK0001/file",
                "/api/documents/DOK0001/versions/1", "/api/documents/statutes"):
        assert anna.get(url).status_code == 404 and dario.get(url).status_code == 404
    assert client_for().get("/api/documents/statutes").status_code == 404
    assert anna.post("/api/documents", data={"title": "X"}, files={"file": ("x.pdf", PDF)}).status_code == 404
    assert anna.put("/api/documents/DOK0001", {"title": "X"}).status_code == 404
    assert "documents.manage" not in anna.get("/api/session").json()["user"]["permissions"]
    assert (demo.path / "documents" / "association" / "DOK0001" / "v1.pdf").exists()
    assert anna.put("/api/admin/modules", {"modules": modules}).status_code == 200
    assert len(anna.get("/api/documents").json()["rows"]) == 3


def test_assembly_invitations_and_minutes_listed_read_only(client_for, demo):
    from zaeme.modules.assembly import core as A
    anna, dario = client_for("anna"), client_for("dario")
    mine = dario.get("/api/documents").json()["assembly"]
    assert [(d["kind"], d["label"], d["draft"]) for d in mine] == [
        ("invitation", "Einladung", False), ("minutes", "Protokoll", False), ("invitation", "Einladung", False)]
    nxt, last = A.records(demo)[0], A.records(demo)[1]
    assert [d["assembly"] for d in mine] == [nxt["id"], last["id"], last["id"]]
    assert mine[0]["name"] == f"{nxt['id']}-einladung.md" and mine[0]["title"] == nxt["title"]
    r = dario.get(f"/api/assemblies/{last['id']}/documents/{last['id']}-protokoll.md")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert r.headers["content-disposition"].startswith("inline") and r.text == (demo.path / last["minutes"]["path"]).read_text()
    r = dario.get(f"/api/assemblies/{nxt['id']}/documents/{nxt['id']}-einladung.md?download=1")
    assert r.status_code == 200 and r.headers["content-disposition"].startswith("attachment")
    # minutes still a draft: the board sees them, members don't
    with demo.write("Protokollentwurf"):
        path = A.document_path(nxt, "protokoll")
        (demo.path / path).write_text("Entwurf\n", encoding="utf-8")
        nxt["minutes"] = {"path": path, "saved": f"{DAY}T10:00:00", "saved_by": "anna", "approved": None, "approved_by": None}
        demo.write_data(f"assembly/{nxt['id']}.yaml", nxt)
    board = anna.get("/api/documents").json()["assembly"]
    assert (board[0]["kind"], board[0]["draft"], board[0]["date"]) == ("minutes", True, DAY)
    assert len(dario.get("/api/documents").json()["assembly"]) == 3
    url = f"/api/assemblies/{nxt['id']}/documents/{nxt['id']}-protokoll.md"
    assert dario.get(url).status_code == 404 and anna.get(url).text == "Entwurf\n"
    for bad in ("x.md", "..%2F..%2Fsettings.yaml", f"{nxt['id']}.yaml"):
        assert anna.get(f"/api/assemblies/{nxt['id']}/documents/{bad}").status_code == 404
    assert client_for().get(url).status_code == 401
    # a plan nobody was invited to stays with the board
    a = anna.post("/api/assemblies", {"title": "GV Plan", "start": f"{YEAR + 1}-05-01T19:00"}).json()["assembly"]
    assert dario.get(f"/api/assemblies/{a['id']}/documents/{a['id']}-einladung.md").status_code == 404
    # switched off: no list, no files; the files stay
    modules = {k: True for k in M.MODULES}
    assert anna.put("/api/admin/modules", {"modules": modules | {"assembly": False}}).status_code == 200
    assert anna.get("/api/documents").json()["assembly"] == []
    assert anna.get(url).status_code == 404 and (demo.path / path).exists()


def test_documents_on_my_data_and_the_dashboard(client_for, demo):
    anna, dario = client_for("anna"), client_for("dario")
    assert [d["id"] for d in dario.get("/api/me").json()["documents"]] == ["DOK0001", "DOK0002"]
    assert [d["id"] for d in anna.get("/api/me").json()["documents"]] == ["DOK0001", "DOK0002"]   # all members' only
    assert {d["id"] for d in dario.get("/api/dashboard").json()["documents"]} == {"DOK0001", "DOK0002"}
    assert "DOK0003" in {d["id"] for d in anna.get("/api/dashboard").json()["documents"]}
    assert anna.put("/api/documents/DOK0002", {"archived": True}).status_code == 200
    assert [d["id"] for d in dario.get("/api/me").json()["documents"]] == ["DOK0001"]       # in force only
    assert "DOK0002" not in {d["id"] for d in dario.get("/api/dashboard").json()["documents"]}
    modules = {k: True for k in M.MODULES}
    assert anna.put("/api/admin/modules", {"modules": modules | {"documents": False}}).status_code == 200
    assert dario.get("/api/me").json()["documents"] == [] and dario.get("/api/dashboard").json().get("documents", []) == []


def test_french_and_italian(client_for):
    anna = client_for("anna")
    mods = {m["key"]: m for m in anna.get("/api/admin/modules?lang=fr").json()["modules"]}
    assert mods["documents"]["label"] == "Documents"
    listing = anna.get("/api/documents?lang=fr").json()
    assert listing["kinds"]["statutes"] == "Statuts" and listing["visibilities"]["members"] == "tous les membres"
    r = anna.post("/api/documents?lang=fr", data={"title": ""}, files={"file": ("x.pdf", PDF)})
    assert r.status_code == 422 and r.json()["message"] == "Le document a besoin d'un titre"
    mods = {m["key"]: m for m in anna.get("/api/admin/modules?lang=it").json()["modules"]}
    assert mods["documents"]["label"] == "Documenti"
    r = anna.post("/api/documents?lang=it", data={"title": "X"}, files={"file": ("x.exe", b"MZ")})
    assert r.status_code == 422 and r.json()["message"].startswith("Carichi il documento come PDF")


def test_only_the_statutes_link_may_point_to_the_documents():
    from pydantic import ValidationError

    from zaeme.core.settings import AssociationSettings
    assert AssociationSettings(statutes_url=STATUTES_DOCUMENT).statutes_url == STATUTES_DOCUMENT
    with pytest.raises(ValidationError, match="https://"):
        AssociationSettings(privacy_url=STATUTES_DOCUMENT)
