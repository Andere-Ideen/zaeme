import datetime as dt
import json
import shutil
import subprocess
import time

import pytest

from zaeme.cli import main as cli_main
from zaeme.config import Config
from zaeme.core.jobs import MAX_ATTEMPTS, JobQueue
from zaeme.core.members import Members
from zaeme.core.repo import DataRepo
from zaeme_worker.main import main as worker_main
from zaeme_worker.main import run_once


@pytest.fixture(scope="session")
def demo_template(tmp_path_factory):
    """The demo association, built once per test process (``zaeme demo`` takes about a second);
    every test gets its own copy of it, git repository included."""
    base = tmp_path_factory.mktemp("template")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("ZAEME_CONFIG", str(base / "none.yaml"))
        mp.setenv("ZAEME_ENV_FILE", str(base / "none.env"))
        assert cli_main(["demo", str(base / "demo")]) == 0
    return base / "demo"


@pytest.fixture
def demo(tmp_path, monkeypatch, demo_template):
    monkeypatch.setenv("ZAEME_CONFIG", str(tmp_path / "none.yaml"))
    monkeypatch.setenv("ZAEME_ENV_FILE", str(tmp_path / "none.env"))
    path = tmp_path / "demo"
    shutil.copytree(demo_template, path, symlinks=True)
    return DataRepo(path)


def cfg_for(repo):
    return Config(data_dir=repo.path)


def test_queue_claims_once_and_retries_with_backoff(tmp_path):
    q = JobQueue(tmp_path / "jobs")
    jid = q.enqueue("push")
    assert q.enqueue("push", unique=True) is None
    job = q.claim()
    assert job.id == jid and q.claim() is None  # claimed jobs are invisible to other workers
    assert q.fail(job, "network down")
    assert q.claim() is None  # backoff: not yet
    job = q.claim(now=time.time() + 31)
    assert job.attempts == 1 and job.error == "network down"
    for __ in range(MAX_ATTEMPTS - 1):
        q.fail(job, "still down")
        job = q.claim(now=time.time() + 10_000) or job
    assert q.failed()[0].id == jid and not q.pending()


def test_recover_returns_interrupted_jobs(tmp_path):
    q = JobQueue(tmp_path / "jobs")
    q.enqueue("housekeeping")
    assert q.claim() is not None
    assert q.recover() == 1 and q.claim() is not None


def test_housekeeping_finalises_resignations_and_cleans_uploads(demo):
    members = Members(demo)
    m = members.get("M0004")
    m.update(status="resigning", left=(dt.date.today() - dt.timedelta(days=1)).isoformat())
    with demo.write("Austritt"):
        demo.write_data("members/M0004.yaml", m)
    imports = demo.local / "imports"
    imports.mkdir(exist_ok=True)
    old = imports / "old.xml"
    old.write_text("<x/>")
    past = time.time() - 8 * 24 * 3600
    import os
    os.utime(old, (past, past))
    results = run_once(demo, cfg_for(demo))
    assert any("Austritte vollzogen" in r for __, r in results)
    assert members.get("M0004")["status"] == "resigned" and not old.exists()
    assert demo.history(1)[0]["subject"] == "Austritte vollzogen [system]"
    assert run_once(demo, cfg_for(demo)) == []  # nothing due again within the hour


def test_push_job_pushes_to_the_backup_remote(demo, tmp_path):
    remote = tmp_path / "backup.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    cfg = demo.settings
    cfg.update(git_remote=str(remote), git_auto_push=True)
    with demo.write("Remote"):
        demo.save_settings(cfg)
    demo.set_remote(str(remote))
    assert [j.kind for j in demo.jobs.pending()] == ["push"]
    run_once(demo, cfg_for(demo))
    head = subprocess.run(["git", "--git-dir", str(remote), "rev-parse", "main"], capture_output=True, text=True).stdout.strip()
    assert head == demo.git("rev-parse", "HEAD").strip()
    assert demo.last_push_error is None and not demo.jobs.pending()


def test_failed_push_is_retried(demo, tmp_path):
    cfg = demo.settings
    cfg.update(git_remote=str(tmp_path / "missing.git"), git_auto_push=True)
    with demo.write("Remote"):
        demo.save_settings(cfg)
    demo.set_remote(str(tmp_path / "missing.git"))
    results = run_once(demo, cfg_for(demo))
    assert any(r.startswith("error") for __, r in results)
    assert demo.last_push_error and demo.jobs.pending()[0].attempts == 1


def test_cli_once_waits_quietly_for_an_empty_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("ZAEME_CONFIG", str(tmp_path / "none.yaml"))
    assert worker_main([str(tmp_path / "empty"), "--once"]) == 0


def test_cli_once_runs_jobs(demo):
    assert worker_main([str(demo.path), "--once"]) == 0
    state = json.loads((demo.local / "worker.json").read_text())
    assert {"housekeeping", "push-retry"} <= set(state)


def test_mail_job_writes_an_italian_invoice_mail(demo):
    from zaeme.modules.mail import core as mail
    from zaeme.core.ledger import Ledger
    import email
    from email import policy

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    inv = [i for i in Ledger(demo).invoices() if i.open_amount > 0][0]
    member = Members(demo).get(inv.member_id)
    member["email"] = member.get("email") or "x@example.ch"
    member["language"] = "it"
    assert mail.queue_invoice(demo, inv, member)
    run_once(demo, cfg)
    msg = email.message_from_bytes(next((demo.local / "outbox").glob("*.eml")).read_bytes(), policy=policy.default)
    body = msg.get_body().get_content()
    assert f"Fattura {inv.number}" in msg["Subject"] and "Gentile" in body and "Cordiali saluti" in body


def test_mail_job_dry_run_writes_eml_and_logs_in_one_commit(demo):
    from zaeme.modules.mail import core as mail
    from zaeme.core.ledger import Ledger

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    inv = [i for i in Ledger(demo).invoices() if i.open_amount > 0][0]
    member = Members(demo).get(inv.member_id)
    member["email"] = member.get("email") or "x@example.ch"
    member["language"] = "fr"
    assert mail.queue_invoice(demo, inv, member)
    results = run_once(demo, cfg)
    assert any(r.startswith("dry-run") for __, r in results), results
    import email
    from email import policy

    msg = email.message_from_bytes(next((demo.local / "outbox").glob("*.eml")).read_bytes(), policy=policy.default)
    assert f"Facture {inv.number}" in msg["Subject"] and "Bonjour" in msg.get_body().get_content()
    pdf = next(msg.iter_attachments())
    assert pdf.get_content_type() == "application/pdf" and pdf.get_content().startswith(b"%PDF")
    commits_before = demo.git("rev-list", "--count", "HEAD").strip()
    results = run_once(demo, cfg, now=time.time() + 60)           # the delayed mail-log job
    assert any("protokolliert" in r for __, r in results), results
    assert int(demo.git("rev-list", "--count", "HEAD")) == int(commits_before) + 1
    log = mail.sent_log(demo, inv.number)
    assert log[0]["member"] == inv.member_id and "body" not in log[0]


def test_mail_job_over_smtp_and_retry_without_config(demo, monkeypatch):
    import smtplib

    from zaeme.modules.mail import core as mail

    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            sent.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context):
            sent.append(("starttls",))

        def login(self, user, password):
            sent.append(("login", user, password))

        def send_message(self, msg):
            sent.append(("send", msg["To"], msg["Subject"]))

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    mail.queue_test(demo, "kassier@example.ch", "Beat")
    assert "error" in run_once(demo, Config(data_dir=demo.path))[0][1]      # no SMTP configured: retried later
    cfg = Config(data_dir=demo.path, smtp={"host": "mail.example.ch", "user": "u", "password": "p"})
    results = run_once(demo, cfg, now=time.time() + 120)
    assert any(r.startswith("sent") for __, r in results), results
    assert [s[0] for s in sent] == ["connect", "starttls", "login", "send"]
    assert "kassier@example.ch" in sent[-1][1]
    assert not (demo.local / mail.SENT_FILE).exists()                         # test mails are not logged


def test_archive_job_stores_invoice_pdfs_in_one_commit(demo):
    from zaeme.modules.invoices import archive
    from zaeme.core.ledger import Ledger

    numbers = [i.number for i in Ledger(demo).invoices()][:2]
    archive.queue(demo, numbers)
    archive.queue(demo, ["R1900-9999"])                       # unknown: nothing to do, no commit
    before = int(demo.git("rev-list", "--count", "HEAD"))
    results = run_once(demo, cfg_for(demo))
    assert any("2 Rechnungs-PDFs, 0 Mahnungs-PDFs archiviert" in r for __, r in results), results
    assert int(demo.git("rev-list", "--count", "HEAD")) == before + 1
    assert all(archive.original(demo, n) for n in numbers)
    archive.queue(demo, numbers)                               # running again keeps the files
    assert any(r == "nothing to do" for __, r in run_once(demo, cfg_for(demo)))


def test_archive_job_waits_for_complete_qr_settings(demo):
    from zaeme.modules.invoices import archive
    from zaeme.core.ledger import Ledger

    with demo.write("IBAN fehlt"):
        demo.save_settings({**demo.settings, "iban": ""})
    number = Ledger(demo).invoices()[0].number
    archive.queue(demo, [number])
    results = run_once(demo, cfg_for(demo))
    assert any("später erneut" in r for __, r in results), results
    assert not archive.original(demo, number)
    waiting = [j for j in demo.jobs.pending() if j.kind == archive.JOB]
    assert len(waiting) == 1 and waiting[0].payload == {"numbers": [number]}
    with demo.write("IBAN erfasst"):
        demo.save_settings({**demo.settings, "iban": "CH4431999123000889012"})
    results = run_once(demo, cfg_for(demo), now=time.time() + 7 * 3600)
    assert any("1 Rechnungs-PDFs" in r for __, r in results), results


def test_cli_archives_missing_invoice_pdfs(demo, capsys):
    from zaeme.modules.invoices import archive
    from zaeme.core.ledger import Ledger

    from zaeme.modules.reminders import core as reminders

    L, members = Ledger(demo), {m["id"]: m for m in Members(demo).all()}
    with demo.write("Mahnungen"):
        __, sent = reminders.send(demo, L, members, [c.invoice.number for c in reminders.due(demo, L, members)])
    assert cli_main(["archive-invoices", str(demo.path), "--dry-run"]) == 0
    assert f"{len(sent)} Mahnungen" in capsys.readouterr().out
    assert not any(archive.original(demo, i.number) for i in Ledger(demo).invoices())
    assert cli_main(["archive-invoices", str(demo.path)]) == 0
    assert all(archive.original(demo, i.number) for i in Ledger(demo).invoices())
    assert all(archive.reminder_original(demo, e) for e in sent)
    assert "nachträglich archiviert" in demo.git("log", "-1", "--format=%s")
    assert cli_main(["archive-invoices", str(demo.path)]) == 0
    assert "Alle Rechnungen und Mahnungen sind archiviert" in capsys.readouterr().out


def test_archive_job_stores_reminder_letters_as_sent(demo):
    from zaeme.modules.invoices import archive
    from zaeme.modules.reminders import core as reminders
    from zaeme.core.ledger import Ledger

    L, members = Ledger(demo), {m["id"]: m for m in Members(demo).all()}
    numbers = [c.invoice.number for c in reminders.due(demo, L, members)]
    with demo.write("Mahnungen"):
        __, sent = reminders.send(demo, L, members, numbers, "beat")
    with demo.write("Zahlung nach der Mahnung"):                  # paid before the worker runs
        L.record_payment(numbers[0], dt.date.today() + dt.timedelta(days=1), None, L.by_number(1020))
    archive.queue(demo, reminder_events=sent)
    results = run_once(demo, cfg_for(demo))
    assert any(f"0 Rechnungs-PDFs, {len(sent)} Mahnungs-PDFs archiviert" in r for __, r in results), results
    assert all(archive.reminder_original(demo, e) for e in sent)
    assert archive.missing_reminders(demo) == []


def test_meeting_mail_dry_run_has_ics_and_reply_to(demo):
    import email
    from email import policy

    from zaeme.modules.mail import core as mail
    from zaeme.modules.groups.core import Groups

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    gs = Groups(demo)
    with demo.write("Gruppe"):
        g = gs.update(gs.create("Chor"), members=["M0004"], leaders=["M0002"])
        m = gs.create_meeting(g, {"title": "Probe", "location": "Saal", "start": "2030-12-03T19:30"}, "M0002")
        msg = gs.add_message(g, "M0002", "Beat Kassier", "Noten", "Bitte mitbringen.", 1)
    dario = Members(demo).get("M0004")
    dario["language"] = "fr"
    assert mail.queue_meeting(demo, g, m, "invite", [dario], "https://verein.example.ch",
                              "https://verein.example.ch/groups/chor/meetings/" + m["id"], "beat@example.ch") == 1
    assert mail.queue_group_message(demo, g, msg, [dario], "beat@example.ch", "https://verein.example.ch/groups/chor") == 1
    results = run_once(demo, cfg)
    assert sum(r.startswith("dry-run") for __, r in results) == 2, results
    mails = [email.message_from_bytes(p.read_bytes(), policy=policy.default)
             for p in sorted((demo.local / "outbox").glob("*.eml"))]
    invite = next(x for x in mails if "Invitation" in x["Subject"])
    assert invite["Subject"] == "[Chor] Invitation : Probe, 03.12.2030, 19:30" and invite["Reply-To"] == "beat@example.ch"
    assert "Bonjour Dario" in invite.get_body().get_content()
    ics = next(invite.iter_attachments())
    assert ics.get_content_type() == "text/calendar" and ics.get_param("method") == "PUBLISH"
    text = ics.get_content()
    assert "BEGIN:VEVENT" in text and "UID:zaeme-chor-" + m["id"] + "@verein.example.ch" in text
    note = next(x for x in mails if x["Subject"] == "[Chor] Noten")
    assert note["Reply-To"] == "beat@example.ch" and "Bitte mitbringen." in note.get_body().get_content()
    assert not list(note.iter_attachments())
    run_once(demo, cfg, now=time.time() + 60)
    log = [e for e in mail.sent_log(demo) if e.get("group") == "chor"]
    assert {e.get("meeting") or e.get("message") for e in log} == {m["id"], msg["id"]}
    assert all("body" not in e for e in log)


def test_assembly_invitation_mail_has_the_agenda_and_ics(demo):
    import email
    from email import policy

    from zaeme.modules.assembly import core as assembly
    from zaeme.modules.mail import core as mail

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    a = next(x for x in assembly.records(demo) if x["status"] == "invited")
    dario = Members(demo).get("M0004")
    subject, body = assembly.invitation_text(demo.settings, a, dario, "https://verein.example.ch/assembly/" + a["id"])
    mail.queue(demo, dario, subject, body, {"type": "assembly-ics", "assembly": a["id"], "base_url": "https://verein.example.ch",
                                            "link": "https://verein.example.ch/assembly/" + a["id"]},
               {"assembly": a["id"], "mail": "invite"})
    results = run_once(demo, cfg)
    assert sum(r.startswith("dry-run") for __, r in results) == 1, results
    (path,) = (demo.local / "outbox").glob("*.eml")
    msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    assert msg["Subject"].startswith("Einladung: " + a["title"]) and "1. Begrüssung" in msg.get_body().get_content()
    ics = next(msg.iter_attachments())
    assert ics.get_filename() == "versammlung.ics"
    assert f"UID:zaeme-assembly-{a['id']}@verein.example.ch" in ics.get_content()
    run_once(demo, cfg, now=time.time() + 60)
    assert [e["member"] for e in mail.sent_log(demo) if e.get("assembly") == a["id"]] == ["M0004"]


def test_assembly_calendar_file_in_the_members_language(demo):
    import email
    from email import policy

    from zaeme.modules.assembly import core as assembly
    from zaeme.modules.mail import core as mail

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    a = next(x for x in assembly.records(demo) if x["status"] == "invited")
    dario = Members(demo).get("M0004")
    mail.queue(demo, dario, "Convocation", "Bonjour", {"type": "assembly-ics", "assembly": a["id"], "lang": "fr",
                                                        "base_url": "https://verein.example.ch", "link": ""},
               {"assembly": a["id"], "mail": "invite"})
    run_once(demo, cfg)
    (path,) = (demo.local / "outbox").glob("*.eml")
    ics = next(email.message_from_bytes(path.read_bytes(), policy=policy.default).iter_attachments()).get_content()
    assert "Ordre du jour" in ics and "Traktanden" not in ics


def test_circular_dry_run_and_delivery_log(demo):
    import email
    from email import policy

    from zaeme.modules.mail import circulars as C
    from zaeme.modules.mail import core as mail

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    members = Members(demo)
    flt = C.make_filter(["active"], ["jugend", "ehren"], "", demo.settings)
    sel = C.select(members, flt)
    assert [m["id"] for m in sel.recipients] == ["M0005"] and [m["id"] for m in sel.without_email] == ["M0006"]
    with demo.write("Rundschreiben"):
        event = C.record(demo, "anna", "Lager", flt, sel)
    assert C.queue(demo, event["id"], "Lager", "Anmeldung bis Ende Mai.", sel.recipients,
                   "https://verein.example.ch/me") == 1
    results = run_once(demo, cfg)
    assert sum(r.startswith("dry-run") for __, r in results) == 1, results
    (path,) = (demo.local / "outbox").glob("*.eml")
    msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    body = msg.get_body().get_content()
    assert msg["Subject"] == "Lager" and msg["To"] == "Erika Jung <erika@example.ch>"
    assert body.startswith("Anmeldung bis Ende Mai.") and "https://verein.example.ch/me" in body
    run_once(demo, cfg, now=time.time() + 60)
    (logged,) = [e for e in mail.sent_log(demo) if e.get("circular") == event["id"]]
    assert logged["member"] == "M0005" and "body" not in logged
    assert C.history(demo)[0]["delivered"] == 1


def test_second_worker_loop_refuses_to_start(demo):
    """Recovery at startup would take running jobs away from a worker that is still working."""
    import fcntl

    demo.jobs.enqueue("housekeeping")
    job = demo.jobs.claim()
    with open(demo.local / "worker.lock", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert worker_main([str(demo.path)]) == 1
    assert job.path.exists() and job.path.suffix == ".running"     # not put back into the queue


def test_mail_is_not_sent_twice_when_the_delivery_note_fails(demo, monkeypatch):
    from email.utils import parsedate_to_datetime

    from zaeme.modules.mail import core as mail
    from zaeme.modules.mail import tasks

    delivered = []
    monkeypatch.setattr(mail, "deliver", lambda repo, smtp, msg: delivered.append(msg) or "sent")
    monkeypatch.setattr(mail, "note_sent", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    cfg = Config(data_dir=demo.path, smtp={"host": "mail.example.ch"})
    result = tasks.send_mail(demo, {"to": "a@example.ch", "subject": "Test", "body": "Hallo"}, cfg)
    assert result.startswith("sent") and len(delivered) == 1
    assert parsedate_to_datetime(delivered[0]["Date"]).tzinfo is not None   # RFC 5322, not localised


def _switch(repo, **on):
    cfg = repo.settings
    cfg["modules"] = {**(cfg.get("modules") or {}), **on}
    with repo.write("Module"):
        repo.save_settings(cfg)


def test_jobs_of_a_switched_off_module_are_dropped_not_retried(demo):
    from zaeme.modules.mail import core as mail
    from zaeme.core.ledger import Ledger

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    inv = [i for i in Ledger(demo).invoices() if i.open_amount > 0][0]
    member = Members(demo).get(inv.member_id)
    member["email"] = member.get("email") or "x@example.ch"
    assert mail.queue_invoice(demo, inv, member)
    _switch(demo, mail=False)
    results = run_once(demo, cfg)
    assert any(r == "dropped: module mail is off" for __, r in results), results
    assert not list((demo.local / "outbox").glob("*.eml"))
    assert not [j for j in demo.jobs.pending() if j.kind == "mail"] and not demo.jobs.failed()


def test_schedules_leave_out_jobs_of_modules_that_are_off(monkeypatch):
    from zaeme.core import modules
    from zaeme_worker import main

    monkeypatch.setitem(modules.JOB_MODULE, "housekeeping", "groups")
    cfg = Config(data_dir="/nonexistent")
    assert "housekeeping" in main.schedules(cfg, {"groups"})
    assert "housekeeping" not in main.schedules(cfg, set())
    assert "push-retry" in main.schedules(cfg, set())


@pytest.fixture
def one_pass(monkeypatch):
    """Run the worker loop once: it stops (SIGTERM to itself) as soon as it sleeps. The signal
    handlers the loop installs are put back afterwards."""
    import signal

    from zaeme_worker import main

    saved = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGINT)}
    monkeypatch.setattr(main.time, "sleep", lambda s: signal.raise_signal(signal.SIGTERM))
    yield
    for sig, handler in saved.items():
        signal.signal(sig, handler)


def test_health_follows_the_heartbeat_of_the_loop(demo, monkeypatch, capsys, one_pass):
    import tempfile

    from zaeme_worker import main

    monkeypatch.setattr(tempfile, "tempdir", str(demo.path.parent))
    cfg = cfg_for(demo)
    assert "kein Lebenszeichen" in main.health(cfg)
    assert worker_main([str(demo.path), "--health"]) == 1
    assert "ungesund" in capsys.readouterr().err
    demo.jobs.enqueue("housekeeping")
    beats = []
    real_beat = main.beat
    monkeypatch.setattr(main, "beat", lambda c: (beats.append(1), real_beat(c)))
    assert worker_main([str(demo.path)]) == 0
    assert len(beats) >= 3       # before the pass, after the job, after the pass
    assert main.health(cfg) is None
    assert worker_main([str(demo.path), "--health"]) == 0
    # a hanging loop: the heartbeat gets old
    assert "Grenze 300 s" in main.health(cfg, now=time.time() + 301)
    assert main.health(Config(data_dir=demo.path, worker={"interval": 60}), now=time.time() + 301) is None


def test_health_while_waiting_for_provisioning(tmp_path, monkeypatch, one_pass):
    import tempfile

    from zaeme_worker import main

    monkeypatch.setenv("ZAEME_CONFIG", str(tmp_path / "none.yaml"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    assert worker_main([str(tmp_path / "empty")]) == 0
    assert main.health(Config(data_dir=tmp_path / "empty")) is None
    path = main.heartbeat_path(Config(data_dir=tmp_path / "empty"))
    assert path.parent.parent == tmp_path
    assert path.parent.stat().st_mode & 0o777 == 0o700


def test_heartbeat_in_a_foreign_directory_does_not_stop_the_worker(tmp_path, monkeypatch, caplog):
    """On a shared host another user may have created the predictable heartbeat path in /tmp
    first; the worker keeps running (a warning, once) and --health reports it instead of trusting it."""
    import logging
    import os
    import tempfile

    from zaeme_worker import main

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(main, "_warned", set())
    cfg = Config(data_dir=tmp_path / "data")
    # someone else's directory stands in as one that others can write to (a test can't chown)
    d = main.heartbeat_dir()
    d.mkdir(mode=0o777)
    os.chmod(d, 0o777)
    with caplog.at_level(logging.WARNING, logger="zaeme.worker"):
        main.beat(cfg)
        main.beat(cfg)
    warnings = [r.message for r in caplog.records if "Lebenszeichen nicht geschrieben" in r.message]
    assert len(warnings) == 1 and "kein privates Verzeichnis" in warnings[0]
    assert not main.heartbeat_path(cfg).exists()
    main.heartbeat_path(cfg).touch()     # a fresh file planted by someone else
    assert "kein gültiges Lebenszeichen" in main.health(cfg)
    # a file (or symlink) in place of the directory: not trusted either
    main.heartbeat_path(cfg).unlink()
    d.rmdir()
    d.symlink_to(tmp_path)
    main.beat(cfg)
    assert "kein gültiges Lebenszeichen" in main.health(cfg)
    assert not (tmp_path / main.heartbeat_path(cfg).name).exists()
    # health never creates the directory
    d.unlink()
    assert "kein Lebenszeichen" in main.health(cfg)
    assert not d.exists()


def test_archive_job_stores_donation_receipts_once(demo):
    from zaeme.core import modules
    from zaeme.core.ledger import Ledger
    from zaeme.modules.donations import archive

    year = dt.date.today().year
    with demo.write("Spendenbestätigungen ausgestellt"):
        issued = archive.issue(demo, Ledger(demo), Members(demo), year)
    assert len(issued) == 3
    archive.queue(demo, [r.number for r in issued])
    before = int(demo.git("rev-list", "--count", "HEAD"))
    results = run_once(demo, cfg_for(demo))
    assert any(r == "3 Spendenbestätigungen archiviert" for __, r in results), results
    assert int(demo.git("rev-list", "--count", "HEAD")) == before + 1
    files = {r.number: archive.original(demo, r.number).read_bytes() for r in issued}
    archive.queue(demo, [issued[0].number])                    # running again keeps the files
    assert any(r == "nothing to do" for __, r in run_once(demo, cfg_for(demo)))
    assert {n: archive.original(demo, n).read_bytes() for n in files} == files
    # a job queued while the module is off is dropped; the next one makes up for it
    member = next(r for r in issued if r.donor.startswith("M"))
    with demo.write("Storno"):
        Ledger(demo).reverse(member.donations[0], reason="falsch")
    with demo.write("Neu"):
        again = archive.issue(demo, Ledger(demo), Members(demo), year)
    assert again == []   # no donation left for the member: nothing to reissue, the receipt stays outdated
    with demo.write("Aus"):
        demo.save_settings({**demo.settings, "modules": {k: k != "donations" for k in modules.MODULES}})
    with demo.write("Spende"):
        from zaeme.modules.donations import core as D
        L = Ledger(demo)
        D.book(L, demo.settings, member.donor, "x", date=dt.date.today(), amount="30", money_account=L.by_number("1020"))
        again = archive.issue(demo, L, Members(demo), year)
    assert [r.replaces for r in again] == [member.number]
    archive.queue(demo, [r.number for r in again])
    assert any("dropped" in r for __, r in run_once(demo, cfg_for(demo)))
    assert not archive.original(demo, again[0].number)
    with demo.write("Ein"):
        demo.save_settings({**demo.settings, "modules": {k: True for k in modules.MODULES}})
    archive.queue(demo, [])
    archive.queue(demo, ["anything"])
    assert any(r == "1 Spendenbestätigungen archiviert" for __, r in run_once(demo, cfg_for(demo)))
    assert archive.original(demo, again[0].number)


def test_password_reset_job_makes_the_link_and_sends_it(demo):
    """/api/auth/forgot queues this job for every request; the worker makes the link and mails it."""
    from zaeme.core.auth import Users

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    before = int(demo.git("rev-list", "--count", "HEAD"))
    demo.jobs.enqueue("password-reset", {"username": "dario", "link": "https://verein.example/invite/"})
    demo.jobs.enqueue("password-reset", {"username": "", "link": "https://verein.example/invite/"})
    results = [r for __, r in run_once(demo, cfg)]
    assert "Rücksetzlink für dario" in results and "nothing to do" in results
    assert any(r.startswith("dry-run") for r in results), results   # the mail went out in the same pass
    assert int(demo.git("rev-list", "--count", "HEAD")) == before + 1
    assert Users(demo).get("dario")["reset"]
    import email
    from email import policy

    (eml,) = (demo.local / "outbox").glob("*.eml")
    body = email.message_from_bytes(eml.read_bytes(), policy=policy.default).get_body().get_content()
    token = next(w for w in body.split() if w.startswith("https://verein.example/invite/")).rsplit("/", 1)[-1]
    assert Users(demo).find_invite(token) == "dario"


def test_password_reset_job_is_dropped_while_mail_is_off(demo):
    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    demo.jobs.enqueue("password-reset", {"username": "dario", "link": "https://verein.example/invite/"})
    _switch(demo, mail=False)
    assert any(r == "dropped: module mail is off" for __, r in run_once(demo, cfg))
    from zaeme.core.auth import Users
    assert not Users(demo).get("dario").get("reset")


# ---------------------------------------------------------------- provider-sync (module addressbooks)

def test_provider_sync_writes_the_desired_state_and_skips_when_unchanged(demo, tmp_path):
    out = tmp_path / "provider"
    cfg = Config(data_dir=demo.path, provider={"kind": "files", "path": str(out), "domain": "verein.example.ch"})
    from zaeme_worker import main
    assert main.schedules(cfg)["provider-sync"] == 3600
    assert "provider-sync" not in main.schedules(cfg_for(demo))          # no provider: no job
    assert "provider-sync" not in main.schedules(cfg, {"groups"})        # module off: no job
    results = [r for __, r in run_once(demo, cfg)]
    assert any("Kalender nach" in r for r in results), results
    state = json.loads((out / "state.json").read_text())
    assert state["format"] == 1 and state["association"]["domain"] == "verein.example.ch"
    fest = next(g for g in state["groups"] if g["key"] == "fest")
    assert fest["name"] == "Festkomitee" and fest["list_address"] is None
    book = next(b for b in state["address_books"] if b["key"] == "fest")
    vcf = (out / book["file"]).read_text()
    # Dario shares with his groups (demo); Carla and Beat share with nobody but the board
    assert "FN:Dario Beispiel" in vcf and "Carla" not in vcf and "vcf" not in book
    assert (out / "address-books" / "auto-directory.vcf").read_text().count("BEGIN:VCARD") == 6
    # nothing changed: the provider is not called again until the daily full sync
    demo.jobs.enqueue("provider-sync")
    assert "unverändert" in [r for __, r in run_once(demo, cfg)]
    demo.jobs.enqueue("provider-sync", {"full": True})
    assert any("Kalender nach" in r for __, r in run_once(demo, cfg))


def test_provider_sync_job_is_dropped_while_the_module_is_off(demo, tmp_path):
    cfg = Config(data_dir=demo.path, provider={"kind": "files", "path": str(tmp_path / "p")})
    _switch(demo, addressbooks=False)
    demo.jobs.enqueue("provider-sync")
    demo.jobs.enqueue("dav-check")
    assert [r for __, r in run_once(demo, cfg)].count("dropped: module addressbooks is off") == 2
    assert not (tmp_path / "p").exists()


def test_dav_jobs_test_the_connection_and_sync_to_the_server(demo):
    """Module "addressbooks" with a connected CalDAV/CardDAV server: the scheduled sync, the
    connection test and a sync that fails (and is retried) without a readable password."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend" / "tests"))
    from fakedav import BOOK_HOME, CAL_HOME, PASSWORD, USER, FakeDav
    from zaeme.core import dav, provider
    from zaeme_worker import main

    cfg = Config(data_dir=demo.path, secret_key="k", dav={"allow_private": True})
    assert "provider-sync" not in main.schedules(cfg, None, demo)
    with FakeDav() as srv:
        dav.save(demo, cfg, srv.url, "", USER, PASSWORD, auto_create=True)
        assert main.schedules(cfg, None, demo)["provider-sync"] == 3600
        demo.jobs.enqueue("dav-check")
        results = [r for __, r in run_once(demo, cfg)]
        assert any(r.startswith("Verbindung in Ordnung") for r in results), results
        assert any("Sammlungen" in r and "neu" in r for r in results), results     # the scheduled sync
        assert BOOK_HOME + "zaeme-auto-directory/" in srv.collections
        assert CAL_HOME + "zaeme-auto-members/" in srv.collections
        assert PASSWORD not in json.dumps(provider.last(demo))
        wrong = Config(data_dir=demo.path, secret_key="another", dav={"allow_private": True})
        provider.forget(demo)
        demo.jobs.enqueue("provider-sync")
        (result,) = [r for __, r in run_once(demo, wrong)]
        assert result.startswith("error:") and "neu eingeben" in result
        assert demo.jobs.pending()                       # retried later


def test_events_cleanup_job_deletes_non_members_signups_and_sends_signup_mails(demo):
    """Module "events": the scheduled job deletes the sign-ups of non-members after the retention
    period (one commit, an event in the log); the confirmation mail carries the event's .ics."""
    import email
    from email import policy

    from zaeme.core import events as log
    from zaeme.modules.events import core as E
    from zaeme.modules.groups import ical

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    past = (ical.now_local().date() - dt.timedelta(days=45)).isoformat()
    early = ical.parse_local(f"{past}T08:00") - dt.timedelta(days=10)
    with demo.write("Anlass"):
        old = E.create(demo, {"title": "Konzert", "start": f"{past}T19:00", "public": True}, "anna")
        E.sign_up(demo, old, {"name": "Gast", "email": "gast@example.org", "people": 2}, now=early)
        E.sign_up(demo, old, {"name": "Dario", "email": "dario@example.ch", "people": 1}, "M0004", now=early)
        soon = E.create(demo, {"title": "Probe offen", "start": "2030-05-04T10:00", "location": "Saal"}, "anna")
        row = E.sign_up(demo, soon, {"name": "Lea Gast", "email": "lea@example.org", "people": 1, "lang": "fr"})
    E.queue_mail(demo, soon, row, "confirmed", "https://verein.example.ch", "https://verein.example.ch/signup/" + soon["id"])
    results = dict(run_once(demo, cfg))
    assert any("1 Anmeldungen von Nichtmitgliedern gelöscht" in r for r in results.values()), results
    assert [r["member"] for r in E.signups(demo, old["id"])] == ["M0004"]
    assert log.query(demo, "event-signups-deleted")[-1]["event"] == old["id"]
    assert "Anmeldungen von Nichtmitgliedern gelöscht" in demo.git("log", "--format=%s", "-5")
    mail = next(email.message_from_bytes(p.read_bytes(), policy=policy.default) for p in (demo.local / "outbox").glob("*.eml"))
    assert mail["To"] == "Lea Gast <lea@example.org>" and mail["Subject"].startswith("Inscription confirmée : Probe offen")
    ics = next(mail.iter_attachments()).get_content()
    assert f"UID:zaeme-event-{soon['id']}@verein.example.ch" in ics and "LOCATION:Saal" in ics
    from zaeme.core import modules
    from zaeme_worker.main import schedules

    _switch(demo, events=False)
    assert "events-cleanup" not in schedules(cfg, modules.enabled(demo.settings))


# ---------------------------------------------------------------- work counted, not timed

@pytest.fixture
def counted(monkeypatch):
    """Counts ledger parses, member listings, member files read and job files opened."""
    from beancount import loader
    from zaeme.core.repo import DataRepo as Repo

    n = {"parses": 0, "listings": 0, "member files": 0, "job files": 0}

    def wrap(owner, name, key, when=None):
        original = getattr(owner, name)
        static = isinstance(owner.__dict__.get(name), staticmethod)

        def counting(*args, **kw):
            if when is None or when(*args, **kw):
                n[key] += 1
            return original(*args, **kw)
        monkeypatch.setattr(owner, name, staticmethod(counting) if static else counting)
    wrap(loader, "load_file", "parses")
    wrap(Members, "all", "listings")
    wrap(Repo, "read_data", "member files", lambda self, *parts, **kw: parts[:1] == ("members",))
    wrap(JobQueue, "_read", "job files", lambda path: path.parent.name == "queue")
    return n


def test_a_pass_of_invoice_mails_parses_the_ledger_once_and_reads_one_member_each(demo, counted):
    from zaeme.core.ledger import Ledger
    from zaeme.modules.mail import core as mail

    cfg = Config(data_dir=demo.path, smtp={"dry_run": True})
    run_once(demo, cfg)                      # the scheduled jobs first (housekeeping lists all members)
    invs = [i for i in Ledger(demo).invoices() if i.open_amount > 0][:3]
    for inv in invs:
        member = dict(Members(demo).get(inv.member_id), email="x@example.ch")
        assert mail.queue_invoice(demo, inv, member)
    for k in counted:
        counted[k] = 0
    results = run_once(demo, cfg)
    assert sum(1 for __, r in results if r.startswith("dry-run")) == len(invs) >= 2, results
    assert counted["parses"] == 1            # one Ledger for the pass, not one per mail
    assert counted["listings"] == 0          # the member of the invoice, not all members
    assert counted["member files"] == len(invs)


def test_the_pass_ledger_is_new_each_pass_and_sees_bookings_between_jobs(demo):
    from zaeme.core import ledger as L

    assert L.Ledger.of(demo) is not L.Ledger.of(demo)          # outside a pass: a new one each time
    with L.shared():
        first = L.Ledger.of(demo)
        assert L.Ledger.of(demo) is first
        count = len(first.transactions())
        with demo.write("Buchung"):
            first.book(dt.date.today(), "Material", [(first.by_number(4400), "10.00"), (first.by_number(1020), "-10.00")])
        assert len(L.Ledger.of(demo).transactions()) == count + 1
    with L.shared():
        assert L.Ledger.of(demo) is not first                  # nothing is held between passes


def test_unique_jobs_are_checked_by_file_name(tmp_path, counted):
    q = JobQueue(tmp_path / "jobs")
    for __ in range(5):
        q.enqueue("mail", {"to": "x@example.ch"})
    assert q.enqueue("mail-log", unique=True)                  # "mail" waiting is not "mail-log"
    assert q.enqueue("mail-log", unique=True) is None
    assert q.enqueue("mail", unique=True) is None
    assert q.enqueue("push", unique=True)
    assert counted["job files"] == 0                           # no job file opened for the check
    running = q.claim()
    assert running.kind == "mail"
    assert q.waiting("push") and not q.waiting("archive-invoices")
    while (job := q.claim()) and job.kind != "push":
        pass
    assert job.kind == "push" and not q.waiting("push")        # a running job is not waiting
    assert q.enqueue("push", unique=True)


def test_archive_job_renders_the_pdfs_before_taking_the_write_lock(demo, monkeypatch):
    from zaeme.core import pdf
    from zaeme.core.ledger import Ledger
    from zaeme.modules.invoices import archive

    under_lock = []
    original = pdf.render

    def render(*args, **kw):
        under_lock.append(demo._writer is not None)
        return original(*args, **kw)
    monkeypatch.setattr(pdf, "render", render)
    numbers = [i.number for i in Ledger(demo).invoices()][:2]
    archive.queue(demo, numbers)
    results = run_once(demo, cfg_for(demo))
    assert any("2 Rechnungs-PDFs" in r for __, r in results), results
    assert under_lock == [False, False]


def test_archive_job_renders_again_when_something_was_written_meanwhile(demo, monkeypatch):
    from zaeme.core import pdf
    from zaeme.core.ledger import Ledger
    from zaeme.modules.invoices import archive

    inv = Ledger(demo).invoices()[0]
    under_lock = []
    original = pdf.render

    def render(*args, **kw):
        under_lock.append(demo._writer is not None)
        if len(under_lock) == 1:              # while the first PDF renders, someone changes the address
            m = Members(demo).get(inv.member_id)
            with demo.write("Adresse"):
                demo.write_data(f"members/{m['id']}.yaml", dict(m, street="Neue Gasse"))
        return original(*args, **kw)
    monkeypatch.setattr(pdf, "render", render)
    archive.queue(demo, [inv.number])
    run_once(demo, cfg_for(demo))
    assert under_lock == [False, True]        # HEAD moved: rendered again under the lock, new address
    assert archive.original(demo, inv.number)


def test_worker_converts_json_records_at_start(demo):
    """An older data directory (JSON records): the worker converts them in one commit before its
    first job, like the API at its start (``DataRepo.migrate``)."""
    from zaeme.core import datafile
    from zaeme.core.repo import MIGRATION_MESSAGE

    with demo.write("alte Version"):
        for p in (demo.path / "members").glob("M*.yaml"):
            p.with_suffix(".json").write_text(json.dumps(datafile.loads(p.read_text(encoding="utf-8"))),
                                              encoding="utf-8")
            p.unlink()
    assert {m["id"] for m in Members(demo).all()} >= {"M0001", "M0005"}   # read from the .json files
    assert worker_main([str(demo.path), "--once"]) == 0
    assert MIGRATION_MESSAGE in [h["subject"] for h in demo.history(10)]
    assert not list((demo.path / "members").glob("*.json")) and (demo.path / "members" / "M0001.yaml").exists()


def test_archive_job_stores_payslips_once(demo):
    from zaeme.core.ledger import Ledger
    from zaeme.modules.employment import archive
    from zaeme.modules.employment import core as C

    year = dt.date.today().year
    with demo.write("Anstellung"):
        p = C.save_person(demo, {"first_name": "Paula", "last_name": "Probst", "birthdate": f"{year - 30}-01-01"})
        C.create(demo, Members(demo), {"person": p["id"], "function": "Dirigentin", "start": f"{year}-01-01",
                                       "pay": {"type": "monthly", "rate": "400"}}, user="beat")
        made, __ = C.run(demo, Ledger(demo), period=f"{year}-01", date=f"{year}-01-25", user="beat")
        numbers = C.book(demo, Ledger(demo), Members(demo), [d["id"] for d in made], user="beat")
    archive.queue(demo, numbers)
    todo = len(archive.missing(demo))   # also the demo's own payslip: every missing one is archived
    assert todo == 2
    before = int(demo.git("rev-list", "--count", "HEAD"))
    results = run_once(demo, cfg_for(demo))
    assert any(r == f"{todo} Lohnabrechnungen archiviert" for __, r in results), results
    assert int(demo.git("rev-list", "--count", "HEAD")) == before + 1
    pdf = archive.original(demo, numbers[0])
    assert pdf and pdf.read_bytes().startswith(b"%PDF") and pdf.parent.name == "employment"
    data = pdf.read_bytes()
    archive.queue(demo, numbers)                     # running again never overwrites
    assert any(r == "nothing to do" for __, r in run_once(demo, cfg_for(demo)))
    assert archive.original(demo, numbers[0]).read_bytes() == data


def test_a_damaged_schedule_file_does_not_stop_the_worker(demo, caplog):
    import logging

    state = demo.local / "worker.json"
    for damaged in ('{"housekeeping": 17', "[1, 2]", '{"housekeeping": "gestern"}'):
        state.write_text(damaged, encoding="utf-8")
        with caplog.at_level(logging.WARNING, logger="zaeme.worker"):
            run_once(demo, cfg_for(demo))
        data = json.loads(state.read_text(encoding="utf-8"))        # written again, whole
        assert isinstance(data["housekeeping"], float)
    assert any("unlesbar" in r.message for r in caplog.records)
    assert not list(demo.local.glob("worker.json*.tmp"))


def test_the_worker_loop_survives_a_failing_pass_and_puts_the_job_back(demo, monkeypatch, caplog):
    """A typo in settings.yaml (a DataFileError, a 422 in the API) must not end the worker process
    (the container would restart in a loop): the pass is logged and tried again, a job claimed when
    it failed goes back into the queue, and the heartbeat stops so --health reports it."""
    import logging
    import signal

    from zaeme.core import datafile
    from zaeme_worker import main

    saved = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGINT)}
    settings = demo.path / "settings.yaml"
    good = settings.read_text(encoding="utf-8")
    now = time.time()
    (demo.local / "worker.json").write_text(json.dumps({k: now for k in main.schedules(cfg_for(demo))}))
    jid = demo.jobs.enqueue("events-cleanup")   # a module's job: _run reads the settings before the handler
    passes, beats = [], []
    real_run = main._run

    def broken_run(repo, cfg, job):   # the settings break while a job is claimed
        settings.write_text(good + "\nkaputt: [\n", encoding="utf-8")
        datafile.forget()
        repo.forget()
        return real_run(repo, cfg, job)

    def sleep(s):
        if not passes:            # after the failed pass: the job waits again, the typo is fixed
            passes.append(1)
            assert [j.id for j in demo.jobs.pending()] == [jid]
            assert not list(demo.jobs.queue.glob("*.running"))
            assert len(beats) == 3     # waiting for the data, before the pass, before the job: none after it
            monkeypatch.setattr(main, "_run", real_run)
            settings.write_text(good, encoding="utf-8")
            datafile.forget()
        elif not demo.jobs.pending():             # the next pass ran it
            signal.raise_signal(signal.SIGTERM)

    monkeypatch.setattr(main, "_run", broken_run)
    monkeypatch.setattr(main, "beat", lambda c: beats.append(1))
    monkeypatch.setattr(main.time, "sleep", sleep)
    try:
        with caplog.at_level(logging.INFO, logger="zaeme.worker"):
            assert worker_main([str(demo.path)]) == 0
    finally:
        for sig, handler in saved.items():
            signal.signal(sig, handler)
    assert any("Durchlauf fehlgeschlagen" in r.message for r in caplog.records)
    assert any("wieder erfolgreich" in r.message for r in caplog.records)
    assert beats and not demo.jobs.pending() and demo.jobs.failed() == []
