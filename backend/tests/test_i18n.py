import datetime as dt

import pytest

from zaeme.cli import main as cli_main
from zaeme.core import i18n
from zaeme.core.ledger import Ledger, LedgerError
from zaeme.core.repo import DataRepo

from conftest import Client, make_app

YEAR = dt.date.today().year
GET_ENDPOINTS = ["/api/session", "/api/meta", "/api/dashboard", "/api/me", "/api/me/resign", "/api/members",
                 "/api/members/M0004", "/api/finance", "/api/finance/journal",
                 "/api/finance/journal?account=Assets:1020-Bank", "/api/finance/reports",
                 "/api/invoices?status=all", "/api/finance/accounts", "/api/finance/close",
                 f"/api/finance/transactions/{YEAR}-0001", f"/api/invoices/R{YEAR}-0001", "/api/bank/imports",
                 "/api/admin/users", "/api/admin/settings", "/api/admin/data", "/api/instance"]


def test_catalogs_are_complete():
    for lang, report in i18n.check_catalogs().items():
        assert report["missing"] == [], (lang, report["missing"][:5])
        assert report["placeholders"] == [], (lang, report["placeholders"][:5])


def test_pick_language_order():
    assert i18n.pick_language("fr", "en", "de", "de") == "fr"
    assert i18n.pick_language(None, "en", "fr-CH,fr;q=0.9", "de") == "en"
    assert i18n.pick_language("xx", None, "fr-CH,fr;q=0.9,de;q=0.8", "de") == "fr"
    assert i18n.pick_language(None, None, "it-CH, ja", "en") == "it"
    assert i18n.pick_language(None, None, "ja, rm-CH", "en") == "en"
    assert i18n.pick_language(None, None, None, None) == "de"


def test_python_messages_are_translated(ledger):
    with i18n.using("fr"), pytest.raises(LedgerError, match="Le libellé manque"):
        ledger.book(dt.date.today(), " ", [])
    with i18n.using("en"), pytest.raises(LedgerError, match="The booking text is missing"):
        ledger.book(dt.date.today(), " ", [])
    with i18n.using("it"), pytest.raises(LedgerError, match="Manca il testo della registrazione"):
        ledger.book(dt.date.today(), " ", [])
    assert i18n.get_lang() == "de"


def test_language_choice_is_remembered_in_a_cookie(client_for):
    c = client_for()
    r = c.get("/api/session?lang=fr")
    assert r.json()["language"] == "fr" and "zaeme_lang=fr" in r.headers["set-cookie"]
    assert c.get("/api/session").json()["language"] == "fr"  # the cookie keeps the choice
    assert c.get("/api/session?lang=en").json()["language"] == "en"


def test_browser_language_is_used(client_for):
    c = client_for()
    assert c.get("/api/session", headers={"Accept-Language": "en-GB,en;q=0.9"}).json()["language"] == "en"
    assert c.get("/api/session", headers={"Accept-Language": "fr-CH"}).json()["language"] == "fr"
    assert c.get("/api/session", headers={"Accept-Language": "it-CH,it;q=0.9"}).json()["language"] == "it"


def test_error_messages_follow_the_language(client_for):
    c = client_for()
    c.get("/api/session?lang=en")
    r = c.login("anna", "wrong-password-1")
    assert r.json()["message"] == "Wrong username or password."
    assert c.get("/api/me").json()["message"] == "Please sign in."


@pytest.mark.parametrize("lang", ["de", "fr", "it", "en"])
def test_every_endpoint_answers_in_every_language(client_for, lang):
    c, admin = client_for("beat"), client_for("anna")
    for cl in (c, admin):
        cl.get(f"/api/session?lang={lang}")
    for url in GET_ENDPOINTS:
        cl = admin if url.startswith("/api/admin") else c
        r = cl.get(url)
        assert r.status_code == 200, (url, r.status_code, r.text[:200])
    meta = c.get("/api/meta").json()
    assert meta["roles"]["treasurer"] == {"de": "Kassier/in", "fr": "Caissier·ère", "it": "Cassiere/a",
                                          "en": "Treasurer"}[lang]


def test_default_labels_are_translated_for_display(client_for):
    c = client_for("beat")
    c.get("/api/session?lang=fr")
    rows = c.get("/api/finance").json()["rows"]
    assert any(r["account"]["display"] == "1020 Banque" for r in rows)
    assert c.get("/api/meta").json()["roots"]["Assets"] == "Actifs"
    c.get("/api/session?lang=en")
    statuses = {i["status_label"] for i in c.get("/api/invoices?status=all").json()["rows"]}
    assert {"overdue", "paid"} & statuses
    dario = client_for("dario")
    dario.get("/api/session?lang=en")
    assert dario.get("/api/me").json()["member"]["category_label"] == "Active member"
    assert dario.get("/api/meta").json()["self_fields"][0]["label"] == "First name"


@pytest.mark.parametrize("lang,word", [("fr", "Récépissé"), ("it", "Ricevuta"), ("en", "Receipt"),
                                       ("de", "Empfangsschein")])
def test_qr_bill_uses_the_language(client_for, lang, word):
    c = client_for("dario")
    c.get(f"/api/session?lang={lang}")
    assert word in c.get(f"/api/invoices/R{YEAR}-0001/qr.svg").text


def test_french_demo_association(tmp_path):
    path = tmp_path / "demo-fr"
    assert cli_main(["demo", str(path), "--lang", "fr"]) == 0
    repo = DataRepo(path)
    assert repo.settings["language"] == "fr"
    assert repo.settings["categories"]["aktiv"]["label"] == "Membre actif"
    ledger = Ledger(repo)
    assert ledger.by_number(1020) == "Assets:1020-Banque"
    assert any(t.narration.startswith("Paiement R") for t in ledger.transactions())
    s = Client(make_app(path)).session().json()  # association default: no cookie or browser language
    assert s["language"] == "fr" and s["association"]["name"] == "Fanfare Zäme"


def test_settings_language_changes_the_default(client_for):
    c = client_for("anna")
    cfg = c.get("/api/admin/settings").json()
    cfg["language"] = "en"
    assert c.put("/api/admin/settings", cfg).status_code == 200
    assert client_for().session().json()["language"] == "en"


def test_group_messages_are_translated(client_for):
    anna = client_for("anna")
    anna.get("/api/session?lang=fr")
    r = anna.post("/api/groups", {"name": " "})
    assert r.status_code == 422 and r.json()["message"] == "Veuillez indiquer un nom."
    r = anna.post("/api/groups/auto-members/meetings", {"title": "X", "start": "2030-01-02T10:00",
                                                        "end": "2030-01-02T09:00"})
    assert r.json()["message"] == "La fin est antérieure au début."
    groups = {g["key"]: g["name"] for g in anna.get("/api/groups").json()["groups"]}
    assert groups["auto-members"] == "Tous les membres" and groups["auto-board"] == "Comité"


def test_italian_is_a_language():
    assert i18n.LANGUAGES["it"] == "Italiano" and i18n.normalize("it-CH") == "it"
    assert set(i18n.catalog("it")) == set(i18n.catalog("fr"))   # same texts as French, none left out
    with i18n.using("it"):
        assert i18n._("Vorstand") == "Comitato" and i18n._("Kassier/in") == "Cassiere/a"
        assert i18n._("Rechnung %(number)s", number="R-1") == "Fattura R-1"


def test_italian_defaults_are_translated_for_display(client_for):
    c = client_for("beat")
    c.get("/api/session?lang=it")
    rows = c.get("/api/finance").json()["rows"]
    assert any(r["account"]["display"] == "1020 Banca" for r in rows)
    assert c.get("/api/meta").json()["roots"]["Assets"] == "Attivi"
    statuses = {i["status_label"] for i in c.get("/api/invoices?status=all").json()["rows"]}
    assert {"scaduta", "pagata"} & statuses
    dario = client_for("dario")
    dario.get("/api/session?lang=it")
    assert dario.get("/api/me").json()["member"]["category_label"] == "Socio attivo"
    assert dario.get("/api/meta").json()["self_fields"][0]["label"] == "Nome"
    r = dario.post("/api/groups", {"name": " "})
    assert r.status_code == 403 and r.json()["message"] == "Non ha l'autorizzazione per farlo."


def test_italian_demo_association(tmp_path):
    path = tmp_path / "demo-it"
    assert cli_main(["demo", str(path), "--lang", "it"]) == 0
    repo = DataRepo(path)
    assert repo.settings["language"] == "it" and repo.settings["city"] == "Lugano"
    assert repo.settings["categories"]["aktiv"]["label"] == "Socio attivo"
    ledger = Ledger(repo)
    assert ledger.by_number(1020) == "Assets:1020-Banca"
    assert ledger.by_number(3000) == "Income:3000-Quote-Sociali"
    assert any(t.narration.startswith("Pagamento R") for t in ledger.transactions())
    s = Client(make_app(path)).session().json()  # association default: no cookie or browser language
    assert s["language"] == "it" and s["association"]["name"] == "Società filarmonica Zäme"
    assert "it" in s["languages"]


def test_italian_letters(client_for, tmp_path):
    import shutil
    import subprocess

    from zaeme.modules.assembly import core as assembly

    beat = client_for("beat")
    assert beat.put("/api/members/M0004", {"language": "it"}).status_code == 200
    r = beat.get(f"/api/invoices/R{YEAR}-0001/pdf")     # Dario's invoice: in his language, not the session's
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    if shutil.which("pdftotext"):
        (tmp_path / "it.pdf").write_bytes(r.content)
        text = subprocess.run(["pdftotext", str(tmp_path / "it.pdf"), "-"], capture_output=True, text=True).stdout
        assert "Fattura" in text and "Ricevuta" in text and "Sezione pagamento" in text
    assert assembly.template("it")[0]["title"] == "Apertura"
    with i18n.using("it"):
        assert i18n._("Hallo %(name)s", name="Dario") == "Gentile Dario,"
        assert i18n._("Herzliche Grüsse") == "Cordiali saluti"


def test_assembly_attendance_list_and_calendar_texts():
    from zaeme.modules.assembly import attendance

    a = {"title": "AG", "replies": {"M0001": {"answer": "yes"}, "M0002": {"answer": "no"}}}
    people = [{"id": "M0001", "first_name": "Anne"}, {"id": "M0002", "first_name": "Luc"}]
    for lang, yes, no in (("fr", "inscrit·e", "excusé·e"), ("it", "iscritto/a", "scusato/a"), ("en", "signed up", "apologies")):
        with i18n.using(lang):
            assert [r[3] for r in attendance.rows(a, people)] == [yes, no]
    with i18n.using("fr"):
        assert i18n._("Präsenzliste: %(title)s", title="AG") == "Liste de présence : AG"
        assert i18n._("Unterschrift") == "Signature" and i18n._("Traktanden:") == "Ordre du jour :"


@pytest.mark.parametrize("lang, word", [("fr", "AVS"), ("it", "AVS"), ("en", "AHV")])
def test_payroll_warnings_and_labels_are_translated(lang, word):
    from zaeme.modules.employment import core as C
    from zaeme.modules.employment import rates as R

    for key, (__, text) in C.WARNINGS.items():
        assert i18n.catalog(lang).get(text), (lang, key)
    for label, __ in R.FIELDS.values():
        assert i18n.catalog(lang).get(label), (lang, label)
    with i18n.using(lang):
        assert word in C.warning("small_wage")["text"] or word in i18n._("AHV/IV/EO")
