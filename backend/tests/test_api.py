"""The JSON API: logins, permissions per role, and the main write flows."""

import datetime as dt
import json
import subprocess

from zaeme.cli import main as cli_main
from zaeme.core.auth import Users
from zaeme.modules.groups.core import Groups
from zaeme.core.ledger import Ledger
from zaeme.core.members import Members
from zaeme.core.repo import DataRepo

from conftest import Client, make_app
from test_core import pdf_pages

YEAR = dt.date.today().year
# demo: anna M0001 admin+board, beat M0002 treasurer+board, carla M0003 auditor, dario M0004 member

PRIVATE = ["/api/members", "/api/members/M0001", "/api/members/export.csv", "/api/finance",
           "/api/finance/journal", "/api/finance/reports", "/api/invoices", "/api/finance/accounts",
           "/api/finance/close", "/api/admin/users", "/api/admin/settings", "/api/admin/data",
           "/api/admin/data/backup.bundle", f"/api/finance/transactions/{YEAR}-0001", "/api/bank/imports"]


def test_anonymous_gets_401_and_a_session(client_for):
    c = client_for()
    for url in ["/api/dashboard", "/api/me", "/api/meta"] + PRIVATE:
        r = c.get(url)
        assert r.status_code == 401, url
        assert r.json()["message"] == "Bitte anmelden."
    s = c.session().json()
    assert s["user"] is None and s["csrf"] and s["association"]["name"] == "Musikverein Zäme"


def test_unknown_api_path_is_json_404(client_for):
    r = client_for("anna").get("/api/nope")
    assert r.status_code == 404 and r.json() == {"message": "Nicht gefunden."}


def test_login_returns_user_and_permissions(client_for):
    c = client_for()
    r = c.login("beat")
    body = r.json()
    assert body["user"]["username"] == "beat" and "finance.write" in body["user"]["permissions"]
    assert "users.manage" not in body["user"]["permissions"]
    assert "httponly" in r.headers["set-cookie"].lower() and "samesite=strict" in r.headers["set-cookie"].lower()


def test_wrong_password_and_rate_limit(client_for):
    c = client_for()
    for __ in range(8):
        r = c.login("dario", "falsch")
        assert r.status_code == 401 and r.json()["message"] == "Benutzername oder Passwort ist falsch."
    assert c.login("dario").status_code == 429


def test_login_by_email_and_logout(client_for):
    c = client_for()
    assert c.login("dario@example.ch").status_code == 200
    assert c.get("/api/me").status_code == 200
    assert c.post("/api/auth/logout").json()["user"] is None
    assert c.get("/api/me").status_code == 401


def test_plain_member_sees_only_own_data(client_for, demo):
    c = client_for("dario")
    assert c.get("/api/dashboard").status_code == 200
    assert c.get("/api/me").json()["member"]["id"] == "M0004"
    for url in PRIVATE:
        assert c.get(url).status_code == 403, url
    ledger = Ledger(demo)
    own = [i for i in ledger.invoices() if i.member_id == "M0004"][0]
    other = [i for i in ledger.invoices() if i.member_id != "M0004"][0]
    assert c.get(f"/api/invoices/{own.number}").status_code == 200
    assert c.get(f"/api/invoices/{own.number}/qr.svg").status_code == 200
    assert c.get(f"/api/invoices/{other.number}").status_code == 403
    assert c.get(f"/api/invoices/{other.number}/qr.svg").status_code == 403
    assert c.get(f"/api/invoices/{own.number}/pdf").content.startswith(b"%PDF")
    assert c.get(f"/api/invoices/{other.number}/pdf").status_code == 403
    assert c.get("/api/invoices/print.pdf").status_code == 403
    dash = c.get("/api/dashboard").json()
    assert "members" not in dash and "finance" not in dash
    assert dash["me"]["id"] == "M0004" and dash["me"]["status_label"]


def test_member_list_filters(client_for, demo):
    c = client_for("anna")
    current = c.get("/api/members").json()["rows"]
    everyone = c.get("/api/members?status=all").json()["rows"]
    assert len(everyone) == len(Members(demo).all()) >= len(current) > 0
    assert all(m["status"] in ("active", "resigning") for m in current)


def test_member_cannot_write_other_members_or_bookings(client_for, demo):
    c = client_for("dario")
    assert c.put("/api/members/M0001", {"first_name": "Hacked", "last_name": "X"}).status_code == 403
    assert c.post("/api/members", {"first_name": "X", "last_name": "Y"}).status_code == 403
    assert c.post("/api/finance/bookings", data={"kind": "income", "amount": "1"}).status_code == 403
    assert c.put("/api/admin/users/dario", {"roles": ["admin"], "active": True}).status_code == 403
    assert c.post("/api/members/M0004/login", {}).status_code == 403
    assert Members(demo).get("M0001")["first_name"] == "Anna"
    assert Users(demo).get("dario")["roles"] == ["member"]


def test_member_edits_own_contact_data_but_not_membership(client_for, demo):
    c = client_for("dario")
    r = c.put("/api/me", {"first_name": "Dario", "last_name": "Beispiel", "city": "Thun",
                          "category": "ehren", "status": "excluded", "notes": "x"})
    assert r.status_code == 200 and r.json()["changed"] == ["city"]
    m = Members(demo).get("M0004")
    assert m["city"] == "Thun" and m["category"] == "aktiv" and m["status"] == "active"
    h = demo.history(1)[0]
    assert h["author"] == "Dario Beispiel" and "M0004" in h["subject"]


def test_csrf_header_required(client_for, demo):
    c = client_for("dario")
    r = c.put("/api/me", {"first_name": "Dario", "last_name": "Beispiel", "city": "Zug"}, csrf=False)
    assert r.status_code == 403
    r = c.put("/api/me", {"city": "Zug"}, csrf=False, headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 403
    assert Members(demo).get("M0004")["city"] == "Bern"
    assert client_for().post("/api/auth/login", {"username": "dario", "password": "x"}, csrf=False).status_code == 403


def test_user_errors_are_422_with_message(client_for, demo):
    c = client_for("dario")
    r = c.put("/api/me", {"email": "not-an-address"})
    assert r.status_code == 422 and r.json()["message"] == "Ungültige E-Mail-Adresse"
    assert not demo.is_dirty()


def test_export_contains_own_data_only(client_for):
    data = json.loads(client_for("dario").get("/api/me/export.json").content)
    assert data["member"]["id"] == "M0004"
    assert "password_hash" not in json.dumps(data)
    assert all(b["postings"] for b in data["bookings"])


def test_member_can_resign(client_for, demo):
    c = client_for("dario")
    assert c.get("/api/me/resign").json()["effective"].endswith("12-31")
    assert c.post("/api/me/resign", {"confirm": False}).status_code == 422
    assert c.post("/api/me/resign", {"confirm": True}).status_code == 200
    m = Members(demo).get("M0004")
    assert m["status"] == "resigning" and m["left"].endswith("12-31")


def test_password_change_invalidates_other_sessions(client_for):
    a, b = client_for("dario"), client_for("dario")
    r = a.post("/api/me/password", {"old": "demo-passwort-1", "new": "neues-Passwort-22", "new2": "neues-Passwort-22"})
    assert r.status_code == 200
    assert a.get("/api/me").status_code == 200
    assert b.get("/api/me").status_code == 401


def test_auditor_reads_but_cannot_book(client_for):
    c = client_for("carla")
    assert c.get("/api/finance").status_code == 200
    assert c.get("/api/finance/reports").status_code == 200
    assert c.get("/api/members").status_code == 403
    assert c.get("/api/finance/close").status_code == 403
    assert c.post("/api/finance/bookings", data={"kind": "income"}).status_code == 403


def test_receipt_photos_are_made_small_and_upright(client_for, demo):
    import io

    from PIL import Image

    # a noisy 3000 × 2250 phone photo, stored on its side with EXIF orientation 6 (turn 90° right)
    img = Image.merge("RGB", [Image.effect_noise((3000, 2250), 60)] * 3)
    exif = Image.Exif()
    exif[0x0112] = 6
    raw = io.BytesIO()
    img.save(raw, "JPEG", quality=95, exif=exif)
    c = client_for("beat")
    ledger = Ledger(demo)
    r = c.post("/api/finance/bookings", data={
        "kind": "expense", "date": f"{YEAR}-08-02", "amount": "12.00", "text": "Kaffee Probe",
        "money": ledger.by_number(1000), "category": ledger.by_number(6600)},
        files={"document": ("IMG_4711.JPG", raw.getvalue(), "image/jpeg")})
    assert r.status_code == 201, r.text
    t = Ledger(demo).txn(r.json()["id"])
    assert t.document.lower().endswith("_img_4711.jpg") and "document_name" not in t.meta
    stored = (demo.path / t.document).read_bytes()
    assert len(stored) < len(raw.getvalue()) / 2           # pure noise: real photos shrink far more
    with Image.open(io.BytesIO(stored)) as small:
        assert small.size == (1500, 2000)          # upright and at most 2 000 px
        assert not small.getexif().get(0x0112)


def test_pdf_receipts_are_kept_as_uploaded():
    import io

    from PIL import Image

    from zaeme.core import images

    # a transparent screenshot becomes a JPEG on white, with the new extension
    shot = io.BytesIO()
    Image.merge("RGBA", [Image.effect_noise((2500, 1200), 40)] * 4).save(shot, "PNG")
    data, ext = images.shrink(shot.getvalue(), "png")
    assert ext == "jpg" and data.startswith(b"\xff\xd8") and len(data) < len(shot.getvalue())

    assert images.shrink(b"%PDF-1.4 x", "pdf") == (b"%PDF-1.4 x", "pdf")
    assert images.shrink(b"not an image", "jpg") == (b"not an image", "jpg")


def test_treasurer_books_with_receipt(client_for, demo):
    c = client_for("beat")
    ledger = Ledger(demo)
    r = c.post("/api/finance/bookings", data={
        "kind": "expense", "date": f"{YEAR}-08-01", "amount": "42.50",
        "text": "Druck Programmheft", "money": ledger.by_number(1020), "category": ledger.by_number(6600)},
        files={"document": ("Quittung Druckerei.pdf", b"%PDF-1.4 test", "application/pdf")})
    assert r.status_code == 201, r.text
    txn_id = r.json()["id"]
    t = Ledger(demo).txn(txn_id)
    assert t.narration == "Druck Programmheft"
    assert t.document.startswith(f"documents/{YEAR}/") and (demo.path / t.document).exists()
    assert c.get(f"/api/finance/transactions/{txn_id}/document").content.startswith(b"%PDF")
    view = c.get(f"/api/finance/transactions/{txn_id}").json()["txn"]
    assert view["source"].startswith("ledger") or ".beancount:" in view["source"]
    assert view["amount"] == "42.50" and view["postings"][0]["label"].startswith("6600")
    assert not demo.is_dirty()
    assert c.get("/api/admin/users").status_code == 403


def test_bad_upload_type_rolls_back(client_for, demo):
    c = client_for("beat")
    ledger = Ledger(demo)
    n = len(ledger.transactions())
    r = c.post("/api/finance/bookings", data={
        "kind": "expense", "date": f"{YEAR}-08-01", "amount": "1",
        "text": "x", "money": ledger.by_number(1020), "category": ledger.by_number(6600)},
        files={"document": ("virus.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 422 and "nicht erlaubt" in r.json()["message"]
    assert len(Ledger(demo).transactions()) == n and not demo.is_dirty()


def test_reverse_booking(client_for, demo):
    c = client_for("beat")
    r = c.post(f"/api/finance/transactions/{YEAR}-0001/reverse", {"reason": "Fehler"})
    assert r.status_code == 201
    new = r.json()["id"]
    assert Ledger(demo).txn(f"{YEAR}-0001").reversed_by == new


def test_admin_creates_member_and_invite_flow(client_for, demo):
    admin = client_for("anna")
    r = admin.post("/api/members", {"first_name": "Gina", "last_name": "Neu", "email": "gina@example.ch",
                                    "category": "aktiv"})
    assert r.status_code == 201
    mid = r.json()["member"]["id"]
    r = admin.post(f"/api/members/{mid}/login", {"username": "gina"})
    link = r.json()["invite_link"]
    assert link.startswith("http://localhost/invite/")
    token = link.rsplit("/", 1)[-1]
    newbie = client_for()
    # without a provider: a password to choose, as always
    assert newbie.get(f"/api/auth/invite/{token}").json() == {"username": "gina", "linked": False, "provider": "",
                                                              "password_login": True}
    r = newbie.post(f"/api/auth/invite/{token}", {"password": "Gina-Passwort-1", "password2": "Gina-Passwort-2"})
    assert r.status_code == 422
    r = newbie.post(f"/api/auth/invite/{token}", {"password": "Gina-Passwort-1", "password2": "Gina-Passwort-1"})
    assert r.status_code == 200
    assert newbie.login("gina", "Gina-Passwort-1").status_code == 200
    assert newbie.get("/api/members").status_code == 403
    assert newbie.get(f"/api/auth/invite/{token}").status_code == 404  # used up
    view = admin.get(f"/api/members/{mid}").json()
    assert view["login"]["username"] == "gina" and view["history"]


def test_member_invoice_and_payment(client_for, demo):
    c = client_for("beat")
    r = c.post("/api/members/M0004/invoices", {"amount": "25", "text": "Lager"})
    assert r.status_code == 201
    number = r.json()["number"]
    inv = c.get(f"/api/invoices/{number}").json()
    assert inv["invoice"]["open"] == "25.00" and inv["money"]
    r = c.post(f"/api/invoices/{number}/payments", {"money": Ledger(demo).by_number(1020)})
    assert r.status_code == 201
    assert Ledger(demo).invoice(number).status == "bezahlt"


def test_fee_run_is_idempotent(client_for, demo):
    c = client_for("beat")
    data = {"period": "2099", "date": dt.date.today().isoformat(), "categories": ["aktiv", "passiv", "jugend"]}
    r = c.post("/api/invoices/fee-run", data)
    assert r.status_code == 201 and r.json()["created"] > 0
    first = len(Ledger(demo).invoices())
    assert c.post("/api/invoices/fee-run", data).json()["created"] == 0
    assert len(Ledger(demo).invoices()) == first


def test_invoice_pdfs(client_for, demo):
    c = client_for("beat")
    r = c.get("/api/invoices/print.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and r.headers["cache-control"] == "no-store"
    number = Ledger(demo).invoices()[0].number
    one = c.get(f"/api/invoices/print.pdf?numbers={number},R1900-9999")
    assert one.status_code == 200 and pdf_pages(one.content) == 2  # cover + the one invoice
    assert c.get("/api/invoices/R1900-9999/pdf").status_code == 404


def test_reminders_flow(client_for, demo):
    beat, dario = client_for("beat"), client_for("dario")
    assert dario.get("/api/reminders").status_code == 403
    assert dario.post("/api/reminders", {"numbers": ["x"]}).status_code == 403
    over = beat.get("/api/reminders").json()
    assert over["levels"][0]["title"] and over["pay_days"] == 20
    numbers = [d["invoice"]["number"] for d in over["due"]]
    assert numbers, "the demo has an overdue invoice"
    assert beat.post("/api/reminders", {"numbers": numbers}, csrf=False).status_code == 403
    r = beat.post("/api/reminders", {"numbers": numbers})
    assert r.status_code == 201 and r.json()["created"] == len(numbers)
    pdf = beat.get(r.json()["pdf"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert beat.post("/api/reminders", {"numbers": numbers}).status_code == 422   # not due again yet
    view = beat.get(f"/api/invoices/{numbers[0]}").json()
    assert view["reminders"][0]["level"] == 1 and view["reminders"][0]["original"] is False
    from zaeme.modules.invoices import archive
    job = [j for j in demo.jobs.pending() if j.kind == archive.JOB][-1]
    assert len(job.payload["reminders"]) == len(numbers) and "numbers" not in job.payload
    L = Ledger(demo)
    with demo.write("archiviert"):
        archive.archive_reminders(demo, L, archive.missing_reminders(demo, job.payload["reminders"]))
    assert beat.get(f"/api/invoices/{numbers[0]}").json()["reminders"][0]["original"] is True
    letter = beat.get(f"/api/invoices/{numbers[0]}/reminders/1.pdf")
    assert letter.status_code == 200 and letter.content.startswith(b"%PDF")
    assert beat.get(f"/api/invoices/{numbers[0]}/reminders/2.pdf").status_code == 404
    owner = L.invoice(numbers[0]).member_id
    others = [u for u, m in (("dario", "M0004"), ("erika", "M0005")) if m != owner]
    assert client_for(others[0]).get(f"/api/invoices/{numbers[0]}/reminders/1.pdf").status_code == 403
    assert beat.get("/api/reminders").json()["batches"][0]["count"] == len(numbers)
    assert beat.get("/api/reminders/nope.pdf").status_code == 404


def test_reminder_settings_and_member_flags(client_for, demo):
    anna = client_for("anna")
    cfg = anna.get("/api/admin/settings").json()
    body = {k: v for k, v in cfg.items() if k not in ("languages", "qr_problem")}
    body["reminders"] = {"pay_days": 15, "levels": [{"after_days": 5, "fee": "0"}, {"after_days": 10, "fee": "7.5"}]}
    body["envelope_window"] = "left"
    assert anna.put("/api/admin/settings", body).status_code == 200
    cfg = anna.get("/api/admin/settings").json()
    assert cfg["reminders"]["pay_days"] == 15 and cfg["reminders"]["levels"][1]["fee"] == "7.50"
    assert cfg["envelope_window"] == "left"
    body["reminders"]["levels"][0]["fee"] = "-1"
    assert anna.put("/api/admin/settings", body).status_code == 422
    beat = client_for("beat")
    assert beat.put("/api/members/M0004", {"no_reminders": "1", "language": "fr"}).status_code == 200
    m = Members(demo).get("M0004")
    assert m["no_reminders"] is True and m["language"] == "fr"
    assert "M0004" not in [d["invoice"]["member_id"] for d in beat.get("/api/reminders").json()["due"]]


def test_mail_needs_smtp_config(client_for):
    beat, anna = client_for("beat"), client_for("anna")
    assert beat.post("/api/invoices/send", {}).status_code == 422
    assert anna.get("/api/admin/mail").json()["enabled"] is False
    assert anna.post("/api/admin/mail/test", {"to": "a@example.ch"}).status_code == 422
    assert anna.get("/api/meta").json()["mail"] is False


def test_mail_is_queued_for_the_worker(demo):
    app = make_app(demo.path, smtp={"dry_run": True})
    beat, anna, dario = Client(app), Client(app), Client(app)
    for c, name in ((beat, "beat"), (anna, "anna"), (dario, "dario")):
        assert c.login(name).status_code == 200
    assert beat.get("/api/meta").json()["mail"] is True
    assert dario.post("/api/invoices/send", {}).status_code == 403
    assert beat.get("/api/admin/mail").status_code == 403
    open_invoices = [i for i in Ledger(demo).invoices() if i.open_amount > 0]
    r = beat.post("/api/invoices/send", {})
    assert r.status_code == 202
    assert r.json()["queued"] + len(r.json()["without_email"]) == len(open_invoices)
    jobs = [j for j in demo.jobs.pending() if j.kind == "mail"]
    assert len(jobs) == r.json()["queued"] and jobs[0].payload["attach"]["type"] == "invoice"
    assert anna.post("/api/admin/mail/test", {"to": "test@example.ch"}).status_code == 202
    r = anna.post("/api/members/M0004/login", {"send_mail": True})
    assert r.status_code == 200 and r.json()["mailed"] is True
    invite = [j for j in demo.jobs.pending() if j.payload.get("ref", {}).get("invitation")][0]
    assert r.json()["invite_link"] in invite.payload["body"]
    shown = anna.get("/api/admin/data").json()["jobs"]["pending"]
    assert all("body" not in j["payload"] for j in shown if j["kind"] == "mail")
    assert anna.get("/api/admin/mail").json()["queued"] == len(jobs) + 2


def _open_applications(demo):
    cfg = demo.settings
    cfg.update(privacy_url="https://example.ch/datenschutz")
    cfg["modules"] = {**cfg["modules"], "applications": True}
    with demo.write("open"):
        demo.save_settings(cfg)


def _apply(client, token, **extra):
    data = {"first_name": "Nina", "last_name": "Neu", "street": "Weg", "house_no": "1", "postcode": "3000",
            "city": "Bern", "email": "nina@example.ch", "category": "aktiv", "consent_privacy": True,
            "consent_statutes": True, "token": token, "message": "Ich spiele Posaune."}
    data.update(extra)
    return client.post("/api/apply", data)


def test_application_form_closed_by_default(client_for):
    anon = client_for()
    form = anon.get("/api/apply").json()
    assert form["open"] is False and form["categories"]
    assert _apply(anon, form["token"]).status_code == 422


def test_application_spam_protection(client_for, demo, monkeypatch):
    from zaeme.modules.applications import api as apply

    _open_applications(demo)
    anon = client_for()
    token = anon.get("/api/apply").json()["token"]
    count = len(Members(demo).all())
    assert _apply(anon, token).status_code == 201              # too fast: pretends success
    monkeypatch.setattr(apply, "MIN_SECONDS", 0)
    assert _apply(anon, token, website="http://spam").status_code == 201   # honeypot
    assert len(Members(demo).all()) == count
    assert _apply(anon, "forged.token").status_code == 422
    assert anon.post("/api/apply", {"token": token}, csrf=False).status_code == 403
    from zaeme.core.auth import RateLimiter

    anon.c.app.state.apply_limiter = RateLimiter(limit=2, window=3600)   # a lower limit for the test
    assert _apply(anon, token, email="a1@example.ch").status_code == 201
    assert _apply(anon, token, email="a2@example.ch").status_code == 201
    assert _apply(anon, token, email="a3@example.ch").status_code == 429


def test_application_accept_and_reject(client_for, demo, monkeypatch):
    from zaeme.modules.applications import api as apply

    monkeypatch.setattr(apply, "MIN_SECONDS", 0)
    _open_applications(demo)
    anon = client_for()
    token = anon.get("/api/apply").json()["token"]
    assert _apply(anon, token, consent_privacy=False).status_code == 422
    existing = Members(demo).get("M0004")["email"]
    assert _apply(anon, token).status_code == 201
    assert _apply(anon, token, email=existing, first_name="Doppelt").status_code == 201   # no disclosure
    applicants = [m for m in Members(demo).all() if m["status"] == "applicant"]
    nina = next(m for m in applicants if m["first_name"] == "Nina")
    dup = next(m for m in applicants if m["first_name"] == "Doppelt")
    assert nina["application"]["consents"]["privacy"] and nina["joined"] == ""
    assert dup["application"]["duplicate_email"] is True
    assert "Online-Mitgliedschaftsantrag" in demo.git("log", "-1", "--format=%s")
    dario, beat = client_for("dario"), client_for("beat")
    assert dario.post(f"/api/members/{nina['id']}/application/accept", {}).status_code == 403
    assert beat.post(f"/api/members/{dup['id']}/application/accept", {"invoice": False}).status_code == 422
    r = beat.post(f"/api/members/{nina['id']}/application/accept", {"joined": dt.date.today().isoformat()})
    assert r.status_code == 200 and r.json()["invoice"]
    assert Members(demo).get(nina["id"])["status"] == "active"
    assert Ledger(demo).invoice(r.json()["invoice"]).member_id == nina["id"]
    assert {"numbers": [r.json()["invoice"]]} in [j.payload for j in demo.jobs.pending() if j.kind == "archive-invoices"]
    assert beat.post(f"/api/members/{nina['id']}/application/accept", {}).status_code == 422   # no longer applicant
    assert beat.post(f"/api/members/{dup['id']}/application/reject", {}).status_code == 200
    assert Members(demo).get(dup["id"]) is None


def test_year_close_requires_confirmation_and_locks(client_for, demo):
    c = client_for("beat")
    ledger = Ledger(demo)
    with demo.write("Buchung Vorjahr"):
        ledger.book(f"{YEAR - 1}-12-01", "Altes Jahr", [(ledger.by_number(1000), 10), (ledger.by_number(3800), -10)])
    info = c.get("/api/finance/close").json()
    assert info["label"] == str(YEAR - 1) and not info["blocked"]
    assert c.post("/api/finance/close", {"confirm": "falsch"}).status_code == 422
    assert not demo.settings.get("closed_through")
    assert c.post("/api/finance/close", {"confirm": str(YEAR - 1)}).status_code == 200
    assert demo.settings["closed_through"] == f"{YEAR - 1}-12-31"
    assert f"abschluss-{YEAR - 1}" in demo.tags()


def test_reports_and_journal(client_for):
    c = client_for("carla")
    rep = c.get("/api/finance/reports").json()
    assert rep["balance"]["balanced"] and rep["income"]["income"]
    j = c.get("/api/finance/journal?account=Assets:1020-Bank").json()
    assert j["opening"] == "0.00" and j["rows"][-1]["balance"]
    assert c.get("/api/finance/journal?format=csv").text.startswith("﻿Beleg;Datum")


def test_admin_users_and_settings(client_for, demo):
    c = client_for("anna")
    users = c.get("/api/admin/users").json()["users"]
    assert {u["username"] for u in users} >= {"anna", "beat", "dario"}
    assert c.put("/api/admin/users/dario", {"roles": ["auditor"], "active": True}).status_code == 200
    assert Users(demo).get("dario")["roles"] == ["auditor", "member"]
    assert c.put("/api/admin/users/anna", {"roles": [], "active": True}).status_code == 422  # last admin
    cfg = c.get("/api/admin/settings").json()
    cfg["name"] = "Neuer Name"
    cfg["categories"] = [{"key": "aktiv", "label": "Aktiv", "fee": "60"}]
    assert c.put("/api/admin/settings", cfg).status_code == 200
    assert demo.settings["name"] == "Neuer Name" and demo.settings["categories"]["aktiv"]["fee"] == "60.00"
    assert (demo.path / "settings.yaml").exists()
    cfg["iban"] = "CH00 1234"
    assert c.put("/api/admin/settings", cfg).status_code == 422


def test_backup_bundle(client_for, tmp_path):
    r = client_for("anna").get("/api/admin/data/backup.bundle")
    assert r.status_code == 200
    bundle = tmp_path / "b.bundle"
    bundle.write_bytes(r.content)
    out = tmp_path / "restored"
    subprocess.run(["git", "clone", "-q", str(bundle), str(out)], check=True)
    assert (out / "ledger" / "main.beancount").exists()
    assert not (out / ".zaeme").exists()  # secret key is never in the repository


def test_auto_push_goes_through_the_job_queue(client_for, demo, tmp_path):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    c = client_for("anna")
    assert c.put("/api/admin/data/remote", {"remote": str(remote), "auto_push": True}).status_code == 200
    assert [j.kind for j in demo.jobs.pending()] == ["push"]
    c.put("/api/me", {"city": "Zug"})
    assert [j.kind for j in demo.jobs.pending()] == ["push"]  # one waiting push is enough
    data = c.get("/api/admin/data").json()
    assert data["jobs"]["pending"][0]["kind"] == "push" and data["remote"] == str(remote)


def test_invoices_are_archived_as_issued(client_for, demo):
    from zaeme.modules.invoices import archive

    beat, dario, erika = client_for("beat"), client_for("dario"), client_for("erika")
    r = beat.post("/api/members/M0004/invoices", {"amount": "25.00", "text": "Notenmaterial"})
    assert r.status_code == 201
    number = r.json()["number"]
    jobs = [j for j in demo.jobs.pending() if j.kind == archive.JOB]
    assert jobs and jobs[-1].payload == {"numbers": [number]}
    assert beat.get(f"/api/invoices/{number}").json()["original"] is False
    assert beat.get(f"/api/invoices/{number}/original.pdf").status_code == 404
    L = Ledger(demo)
    with demo.write("archiviert"):
        archive.archive(demo, L, archive.missing(demo, L, [number]))
    assert beat.get(f"/api/invoices/{number}").json()["original"] is True
    pdf = dario.get(f"/api/invoices/{number}/original.pdf")      # the member's own invoice
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    assert erika.get(f"/api/invoices/{number}/original.pdf").status_code == 403
    txn = L.invoice(number).txn_id
    view = beat.get(f"/api/finance/transactions/{txn}").json()["txn"]
    assert view["document"] == archive.path(number)               # the voucher of the invoice booking
    journal = beat.get("/api/finance/journal").json()["rows"]
    assert next(r for r in journal if r["txn"]["id"] == txn)["txn"]["document"] == archive.path(number)
    doc = beat.get(f"/api/finance/transactions/{txn}/document")
    assert doc.status_code == 200 and doc.content == pdf.content
    assert dario.get(f"/api/finance/transactions/{txn}/document").status_code == 403


def test_fee_run_queues_one_archive_job(client_for, demo):
    from zaeme.modules.invoices import archive

    beat = client_for("beat")
    r = beat.post("/api/invoices/fee-run", {"period": "2099", "categories": ["aktiv", "passiv", "jugend"]})
    assert r.status_code == 201 and r.json()["created"] > 1
    jobs = [j for j in demo.jobs.pending() if j.kind == archive.JOB]
    assert len(jobs) == 1 and len(jobs[0].payload["numbers"]) == r.json()["created"]


def test_reminder_fee_booking_shows_the_archived_letter(client_for, demo):
    from zaeme.modules.invoices import archive

    with demo.write("Mahngebühr ab Stufe 1"):
        demo.save_settings({**demo.settings, "reminders": {"levels": [{"after_days": 0, "fee": "5.00"}]}})
    beat = client_for("beat")
    numbers = [d["invoice"]["number"] for d in beat.get("/api/reminders").json()["due"]]
    assert beat.post("/api/reminders", {"numbers": numbers[:1]}).status_code == 201
    L = Ledger(demo)
    with demo.write("archiviert"):
        archive.archive_reminders(demo, L, archive.missing_reminders(demo))
    charge = L.invoice(numbers[0]).charges[0]
    view = beat.get(f"/api/finance/transactions/{charge.txn_id}").json()["txn"]
    assert view["document"] == archive.reminder_path(numbers[0], 1, charge.date.isoformat())
    doc = beat.get(f"/api/finance/transactions/{charge.txn_id}/document")
    assert doc.status_code == 200 and doc.content.startswith(b"%PDF")


# ---------------------------------------------------------------- groups, messages, meetings
def _chor(anna, members=("M0004", "M0005"), leaders=("M0003",)):
    r = anna.post("/api/groups", {"name": "Chor", "description": "Wir singen"})
    assert r.status_code == 201, r.text
    key = r.json()["group"]["key"]
    r = anna.put(f"/api/groups/{key}", {"members": list(members), "leaders": list(leaders)})
    assert r.status_code == 200, r.text
    return key


def test_groups_permissions_for_managers_leaders_members_and_others(client_for, demo):
    anna, beat, carla, dario, erika = (client_for(n) for n in ("anna", "beat", "carla", "dario", "erika"))
    assert dario.post("/api/groups", {"name": "Eigene"}).status_code == 403
    assert carla.post("/api/groups", {"name": "Eigene"}).status_code == 403
    key = _chor(anna, members=("M0004",))
    assert key == "chor" and demo.history(1)[0]["subject"] == "Gruppe geändert (chor) [anna]"
    assert demo.read_data("groups/chor/group.yaml")["leaders"] == ["M0003"]
    listing = anna.get("/api/groups").json()
    assert listing["can_manage"] is True and {"auto-members", "auto-board", "chor"} <= {g["key"] for g in listing["groups"]}
    mine = {g["key"]: g for g in dario.get("/api/groups").json()["groups"]}
    assert set(mine) == {"auto-members", "auto-cat-aktiv", "chor"} and mine["chor"]["member"] is True
    assert mine["chor"]["member_count"] == 2 and mine["chor"]["leader"] is False
    # erika is not in the group: 403 for its content, also for auto-board
    assert erika.get("/api/groups/chor").status_code == 403
    assert erika.post("/api/groups/chor/meetings/20260101-abcdef/reply", {"answer": "yes"}).status_code == 403
    assert dario.get("/api/groups/auto-board").status_code == 403
    assert anna.get("/api/groups/nope").status_code == 404
    # a member sees names only, no contact data and no candidates
    detail = dario.get("/api/groups/chor").json()
    assert detail["can_lead"] is False and "candidates" not in detail
    assert {p["id"] for p in detail["group"]["members"]} == {"M0003", "M0004"}
    assert "email" not in json.dumps(detail["group"])
    assert dario.post("/api/groups/chor/messages", {"subject": "x", "body": "y"}).status_code == 403
    assert dario.put("/api/groups/chor", {"members": ["M0004", "M0005"]}).status_code == 403
    # the leader changes members, but not the name or the leaders
    lead = carla.get("/api/groups/chor").json()
    assert lead["can_lead"] is True and lead["can_manage"] is False and len(lead["candidates"]) >= 5
    r = carla.put("/api/groups/chor", {"members": ["M0004", "M0005"]})
    assert r.status_code == 200 and {p["id"] for p in r.json()["group"]["members"]} == {"M0003", "M0004", "M0005"}
    assert carla.put("/api/groups/chor", {"name": "Neu"}).status_code == 403
    assert carla.put("/api/groups/chor", {"leaders": ["M0004"]}).status_code == 403
    assert carla.put("/api/groups/chor", {"members": ["M0099"]}).status_code == 422
    assert carla.delete("/api/groups/chor").status_code == 403
    assert erika.get("/api/groups/chor").status_code == 200
    # automatic groups: only managers write, nothing can be renamed or deleted
    assert carla.post("/api/groups/auto-members/messages", {"subject": "x", "body": "y"}).status_code == 403
    assert beat.post("/api/groups/auto-members/messages", {"subject": "Info", "body": "Hallo"}).status_code == 201
    assert dario.get("/api/groups/auto-members").json()["messages"][0]["subject"] == "Info"
    assert anna.put("/api/groups/auto-members", {"name": "X"}).status_code == 422
    assert anna.delete("/api/groups/auto-members").status_code == 422
    r = anna.delete("/api/groups/chor")
    assert r.status_code == 200 and not (demo.path / "groups/chor").exists()
    assert dario.get("/api/groups/chor").status_code == 404


def test_group_writes_need_csrf(client_for):
    anna, dario = client_for("anna"), client_for("dario")
    assert anna.post("/api/groups", {"name": "Chor"}, csrf=False).status_code == 403
    _chor(anna)
    assert dario.get("/api/groups/chor").status_code == 200
    r = anna.post("/api/groups/chor/meetings", {"title": "Probe", "start": "2030-12-03T19:30"})
    mid = r.json()["meeting"]["id"]
    assert dario.post(f"/api/groups/chor/meetings/{mid}/reply", {"answer": "yes"}, csrf=False).status_code == 403
    assert anna.delete("/api/groups/chor", csrf=False).status_code == 403


def test_messages_author_and_delete(client_for, demo):
    anna, carla, dario = client_for("anna"), client_for("carla"), client_for("dario")
    _chor(anna)
    assert carla.post("/api/groups/chor/messages", {"subject": "", "body": "y"}).status_code == 422
    r = carla.post("/api/groups/chor/messages", {"subject": "Probe", "body": "Bitte Noten mitbringen."})
    assert r.status_code == 201 and r.json()["mailed"] == 0
    item = r.json()["item"]
    assert item["author"] == "M0003" and item["author_name"] == "Carla Revisorin"
    assert demo.history(1)[0]["author"] == "Carla Revisorin"
    msgs = dario.get("/api/groups/chor").json()["messages"]
    assert msgs[0]["id"] == item["id"] and msgs[0]["can_delete"] is False
    assert dario.delete(f"/api/groups/chor/messages/{item['id']}").status_code == 403
    assert carla.delete(f"/api/groups/chor/messages/{item['id']}").status_code == 200
    r = anna.post("/api/groups/chor/messages", {"subject": "B", "body": "x"})
    assert anna.delete(f"/api/groups/chor/messages/{r.json()['item']['id']}").status_code == 200
    assert dario.get("/api/groups/chor").json()["messages"] == []


def test_meeting_reply_poll_and_decide(client_for, demo):
    anna, carla, dario, erika = (client_for(n) for n in ("anna", "carla", "dario", "erika"))
    _chor(anna)
    assert dario.post("/api/groups/chor/meetings", {"title": "X", "start": "2030-12-03T19:30"}).status_code == 403
    bad = carla.post("/api/groups/chor/meetings", {"title": "X", "start": "2030-12-03T19:30", "end": "2030-12-03T18:00"})
    assert bad.status_code == 422 and bad.json()["message"] == "Das Ende liegt vor dem Beginn."
    r = carla.post("/api/groups/chor/meetings", {"title": "Probe", "location": "Saal", "agenda": "Lieder",
                                                 "start": "2030-12-03T19:30", "end": "2030-12-03T21:30"})
    assert r.status_code == 201 and r.json()["meeting"]["status"] == "planned"
    mid = r.json()["meeting"]["id"]
    assert dario.post(f"/api/groups/chor/meetings/{mid}/reply", {"answer": "yes", "note": "später"}).status_code == 200
    assert erika.post(f"/api/groups/chor/meetings/{mid}/reply", {"answer": "nein"}).status_code == 422
    assert erika.post(f"/api/groups/chor/meetings/{mid}/reply", {"answer": "no"}).status_code == 200
    d = dario.get(f"/api/groups/chor/meetings/{mid}").json()
    assert d["counts"] == {"yes": 1, "no": 1, "maybe": 0, "open": 1} and d["my_reply"]["answer"] == "yes"
    assert d["group"] == {"key": "chor", "name": "Chor"} and d["can_lead"] is False
    assert {r["member_id"]: r["answer"] for r in d["replies"]} == {"M0003": None, "M0004": "yes", "M0005": "no"}
    ics = dario.get(f"/api/groups/chor/meetings/{mid}.ics")
    assert ics.status_code == 200 and ics.headers["content-type"].startswith("text/calendar")
    assert b"SUMMARY:Chor: Probe" in ics.content and b"STATUS:CONFIRMED" in ics.content
    assert erika.get(f"/api/groups/chor/meetings/{mid}.ics").status_code == 200
    assert client_for("beat").get(f"/api/groups/chor/meetings/{mid}.ics").status_code == 200   # manager
    r = carla.put(f"/api/groups/chor/meetings/{mid}", {"title": "Probe", "start": "2030-12-04T19:30",
                                                     "end": "2030-12-04T21:30", "options": []})
    assert r.status_code == 200 and r.json()["meeting"]["sequence"] == 1
    assert dario.post(f"/api/groups/chor/meetings/{mid}/cancel", {}).status_code == 403
    r = carla.post(f"/api/groups/chor/meetings/{mid}/cancel", {})
    assert r.json()["meeting"]["status"] == "cancelled" and r.json()["meeting"]["sequence"] == 2
    assert dario.post(f"/api/groups/chor/meetings/{mid}/reply", {"answer": "yes"}).status_code == 422
    assert b"STATUS:CANCELLED" in dario.get(f"/api/groups/chor/meetings/{mid}.ics").content

    r = carla.post("/api/groups/chor/meetings", {"title": "GV", "options": [
        {"start": "2030-03-01T19:00"}, {"start": "2030-03-08T19:00", "end": "2030-03-08T21:00"}]})
    poll = r.json()["meeting"]
    assert r.status_code == 201 and poll["status"] == "poll" and [o["id"] for o in poll["options"]] == ["o1", "o2"]
    pid = poll["id"]
    assert dario.post(f"/api/groups/chor/meetings/{pid}/reply", {"answer": "yes"}).status_code == 422
    assert dario.post(f"/api/groups/chor/meetings/{pid}/vote", {"options": ["o2"]}).status_code == 200
    assert erika.post(f"/api/groups/chor/meetings/{pid}/vote", {"options": ["o1", "o2"]}).status_code == 200
    assert erika.post(f"/api/groups/chor/meetings/{pid}/vote", {"options": ["o7"]}).status_code == 422
    d = dario.get(f"/api/groups/chor/meetings/{pid}").json()
    assert d["my_votes"] == ["o2"] and {v["member_id"]: v["options"] for v in d["votes"]}["M0005"] == ["o1", "o2"]
    assert dario.get(f"/api/groups/chor/meetings/{pid}.ics").status_code == 422
    mine = dario.get("/api/meetings").json()
    assert [p["id"] for p in mine["polls"]] == [pid] and mine["polls"][0]["my_votes"] == ["o2"]
    assert mine["feed"] is False and all(m["group"]["key"] for m in mine["upcoming"])
    assert dario.post(f"/api/groups/chor/meetings/{pid}/decide", {"option": "o2"}).status_code == 403
    r = carla.post(f"/api/groups/chor/meetings/{pid}/decide", {"option": "o2"})
    assert r.status_code == 200 and r.json()["meeting"]["status"] == "planned"
    assert r.json()["meeting"]["start"] == "2030-03-08T19:00"
    upcoming = dario.get("/api/groups/chor").json()["meetings"]["upcoming"]
    assert [m["id"] for m in upcoming] == [pid, mid]
    assert dario.get("/api/groups").json()["groups"][-1]["next_meeting"]["id"] == pid
    assert demo.history(1)[0]["subject"] == f"Termin festgelegt (chor/{pid}) [carla]"


def test_logins_without_member_record_manage_but_do_not_answer(client_for, demo):
    with demo.write("Login"):
        Users(demo).create("root", "", ["admin"], password="demo-passwort-1")
    root, anna = client_for("root"), client_for("anna")
    key = _chor(anna)
    r = root.post(f"/api/groups/{key}/meetings", {"title": "Probe", "start": "2030-12-03T19:30"})
    assert r.status_code == 201
    mid = r.json()["meeting"]["id"]
    assert root.post(f"/api/groups/{key}/meetings/{mid}/reply", {"answer": "yes"}).status_code == 422
    assert root.post("/api/meetings/feed").status_code == 422
    assert root.get("/api/meetings").json() == {"upcoming": [], "polls": [], "feed": False}


def test_member_opts_out_of_group_mail(client_for, demo):
    dario = client_for("dario")
    r = dario.put("/api/me", {"no_group_mail": True})
    assert r.status_code == 200 and r.json()["changed"] == ["no_group_mail"]
    assert Members(demo).get("M0004")["no_group_mail"] is True
    assert "no_group_mail" in [f["key"] for f in dario.get("/api/meta").json()["self_fields"]]
    assert any(p["key"] == "groups.manage" for p in dario.get("/api/meta").json()["permissions"])


def test_review_fixes_for_groups(client_for, demo):
    anna, carla, dario = client_for("anna"), client_for("carla"), client_for("dario")
    # a bool in a text field is a user error, not a crash (the request model names the field)
    r = dario.put("/api/me", {"first_name": True})
    assert r.status_code == 422 and r.json()["fields"] == ["first_name"] and r.json()["message"]
    _chor(anna)
    # single-line fields lose line breaks (no header injection in mail subjects)
    r = carla.post("/api/groups/chor/messages", {"subject": "Probe\r\nBcc: x@example.org", "body": "a\nb"})
    assert r.status_code == 201 and r.json()["item"]["subject"] == "Probe Bcc: x@example.org"
    assert r.json()["item"]["body"] == "a\nb"
    # an open date poll can be cancelled
    r = carla.post("/api/groups/chor/meetings", {"title": "GV", "options": [
        {"start": "2030-03-01T19:00"}, {"start": "2030-03-08T19:00"}]})
    pid = r.json()["meeting"]["id"]
    r = carla.post(f"/api/groups/chor/meetings/{pid}/cancel", {})
    assert r.status_code == 200 and r.json()["meeting"]["status"] == "cancelled"
    assert dario.post(f"/api/groups/chor/meetings/{pid}/vote", {"options": ["o1"]}).status_code == 422


def test_group_mails_are_queued(demo):
    app = make_app(demo.path, smtp={"dry_run": True})
    anna, carla = Client(app), Client(app)
    assert anna.login("anna").status_code == 200 and carla.login("carla").status_code == 200
    _chor(anna, members=("M0004", "M0005", "M0006"))
    r = carla.post("/api/groups/chor/messages", {"subject": "Probe", "body": "Noten mitbringen", "email": True})
    assert r.status_code == 201 and r.json()["mailed"] == 2          # Fritz has no address, Carla wrote it
    msg_id = r.json()["item"]["id"]
    assert demo.read_data(f"groups/chor/messages/{msg_id}.yaml")["mailed"] == 2
    jobs = [j for j in demo.jobs.pending() if j.kind == "mail"]
    assert {j.payload["member"] for j in jobs} == {"M0004", "M0005"}
    assert all(j.payload["reply_to"] == "carla@example.ch" and j.payload["subject"] == "[Chor] Probe" for j in jobs)
    assert jobs[0].payload["ref"] == {"group": "chor", "message": msg_id}
    r = carla.post("/api/groups/chor/meetings", {"title": "Probe", "start": "2030-12-03T19:30", "email": True})
    assert r.json()["mailed"] == 2
    invites = [j for j in demo.jobs.pending() if j.payload.get("ref", {}).get("meeting")]
    assert invites[0].payload["attach"]["type"] == "ics" and invites[0].payload["ref"]["mail"] == "invite"
    r = carla.post("/api/groups/chor/meetings", {"title": "GV", "email": True, "options": [
        {"start": "2030-03-01T19:00"}, {"start": "2030-03-08T19:00"}]})
    polls = [j for j in demo.jobs.pending() if j.payload.get("ref", {}).get("mail") == "poll"]
    assert len(polls) == 2 and polls[0].payload["attach"] is None
    # automatic groups respect the opt-out
    erika = Members(demo).get("M0005")
    erika["no_group_mail"] = True
    with demo.write("Flag"):
        demo.write_data("members/M0005.yaml", erika)
    r = anna.post("/api/groups/auto-cat-jugend/messages", {"subject": "Info", "body": "x", "email": True})
    assert r.status_code == 201 and r.json()["mailed"] == 0


def test_personal_calendar_feed(client_for, app):
    anna, dario = client_for("anna"), client_for("dario")
    _chor(anna)
    anna.post("/api/groups/chor/meetings", {"title": "Probe", "start": "2030-12-03T19:30"})
    m2 = anna.post("/api/groups/chor/meetings", {"title": "Alt", "start": "2030-12-10T19:30"}).json()["meeting"]
    anna.post(f"/api/groups/chor/meetings/{m2['id']}/cancel", {})
    anna.post("/api/groups/chor/meetings", {"title": "Umfrage", "options": [
        {"start": "2030-03-01T19:00"}, {"start": "2030-03-08T19:00"}]})
    anna.post("/api/groups/auto-members/meetings", {"title": "GV", "start": "2030-05-01T19:00"})
    url = dario.post("/api/meetings/feed").json()["url"]
    assert url.startswith("/api/calendar/") and url.endswith(".ics")
    assert dario.get("/api/meetings").json()["feed"] is True
    feed = Client(app).get(url)                                     # no session
    assert feed.status_code == 200 and feed.headers["content-type"].startswith("text/calendar")
    text = feed.content.decode().replace("\r\n ", "")
    # three group meetings, and the demo's two general assemblies (module "assembly")
    assert text.count("BEGIN:VEVENT") == 5 and "Umfrage" not in text and "STATUS:CANCELLED" in text
    assert text.count("UID:zaeme-assembly-") == 2
    assert "SUMMARY:Alle Mitglieder: GV" in text
    assert Client(app).get("/api/calendar/nope.ics").status_code == 404
    url2 = dario.post("/api/meetings/feed").json()["url"]
    assert Client(app).get(url).status_code == 404 and Client(app).get(url2).status_code == 200
    assert dario.delete("/api/meetings/feed").status_code == 200
    assert Client(app).get(url2).status_code == 404


def test_feed_url_uses_base_url(demo):
    app = make_app(demo.path, base_url="http://verein.example.ch")
    dario = Client(app)
    assert dario.login("dario").status_code == 200
    assert dario.post("/api/meetings/feed").json()["url"].startswith("http://verein.example.ch/api/calendar/")


def test_demo_has_a_working_group(tmp_path):
    path = tmp_path / "d"
    assert cli_main(["demo", str(path), "--lang", "fr"]) == 0
    repo = DataRepo(path)
    groups = Groups(repo)
    group = groups.get("fest")
    assert group.name == "Comité de la fête" and group.leaders == ["M0003"]
    assert len(groups.messages(group)) == 1
    statuses = sorted(m["status"] for m in groups.meetings(group))
    assert statuses == ["planned", "planned", "poll"]
    assert [m["repeat"]["freq"] for m in groups.meetings(group) if m.get("repeat")] == ["monthly-day"]   # a series
