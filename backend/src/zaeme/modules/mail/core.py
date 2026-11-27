"""Optional e-mail sending: invoices, reminders, invitations.

The API never talks to the mail server. It composes the text (in the recipient's language) and
queues a ``mail`` job; the worker renders the PDF attachment, sends the message over SMTP and
retries with backoff when the server is down. Without SMTP configuration nothing is queued and the
board prints letters instead.

Delivery log: after each message the worker notes recipient (member ID), subject and the invoice in
``.zaeme/mail-sent.jsonl``; a ``mail-log`` job moves these notes into the event log (``log/``) in
one commit, so a batch of 200 invoices gives one commit, not 200. Message bodies are not logged.

``smtp.dry_run`` writes each message as ``.eml`` into ``.zaeme/outbox/`` instead of sending it
(for testing and demos).
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from ...core import events, pdf
from ...core.i18n import _, using
from ...core.ledger import Ledger
from ...core.members import Members, full_name
from ...core.repo import DataRepo
from ...core.util import fmt_date, fmt_money
from ..groups import core as groups
from ..groups import ical
from ..reminders import core as reminders

log = logging.getLogger("zaeme.mail")

SENT_FILE = "mail-sent.jsonl"
UNREADABLE_FILE = "mail-sent.unreadable"   # damaged notes, kept aside (local only)


def enabled(smtp) -> bool:
    """``smtp`` is the instance configuration's ``SmtpConfig``."""
    return bool(smtp and (smtp.host or smtp.dry_run))


def _greeting(member: dict) -> str:
    return _("Hallo %(name)s", name=member.get("first_name") or full_name(member))


def _signature(cfg: dict) -> str:
    return _("Herzliche Grüsse") + "\n" + cfg.get("name", "")


def queue(repo: DataRepo, member: dict, subject: str, body: str, attach: dict | None = None,
          ref: dict | None = None, reply_to: str | None = None) -> str | None:
    """Queue one message to a member. Returns the job id, or None when the member has no e-mail address.

    ``attach``: ``{"type": "invoice"|"reminder"|"ics"|"assembly-ics"|"event-ics", ...}``, rendered by the worker. ``reply_to``
    replaces the association's address as ``Reply-To`` (group messages: the author)."""
    if not member.get("email"):
        return None
    return repo.jobs.enqueue("mail", {"member": member["id"], "to": member["email"], "name": full_name(member),
                                      "subject": subject, "body": body, "attach": attach, "ref": ref or {},
                                      "reply_to": reply_to or None})


def queue_invoice(repo: DataRepo, inv, member: dict) -> str | None:
    cfg = repo.settings
    with using(pdf.letter_language(cfg, member)):
        subject = _("%(text)s – Rechnung %(number)s", text=inv.text, number=inv.number)
        lines = [_greeting(member), "",
                 _("im Anhang findest du die Rechnung %(number)s über %(amount)s %(currency)s.",
                   number=inv.number, amount=fmt_money(inv.open_amount), currency=cfg.get("currency", "CHF"))]
        if inv.due:
            lines.append(_("Zahlbar bis %(date)s.", date=fmt_date(inv.due)))
        lines += [_("Am einfachsten bezahlst du mit dem QR-Zahlteil in deiner Banking-App."), "", _signature(cfg)]
    return queue(repo, member, subject, "\n".join(lines), {"type": "invoice", "number": inv.number},
                 {"invoice": inv.number})


def queue_reminder(repo: DataRepo, ledger: Ledger, event: dict, member: dict) -> str | None:
    cfg = repo.settings
    letter = reminders.letters(repo, ledger, {member["id"]: member}, [event])
    if not letter:
        return None
    lt = letter[0]
    with using(lt.language):
        subject = _("%(title)s – Rechnung %(number)s", title=lt.title, number=lt.invoice.number)
        body = "\n".join([_greeting(member), "", lt.intro, "",
                          _("Den Brief mit dem QR-Zahlteil findest du im Anhang."), "", _signature(cfg)])
    return queue(repo, member, subject, body, {"type": "reminder", "event": event["id"]},
                 {"invoice": lt.invoice.number, "reminder": event["level"]})


def queue_invitation(repo: DataRepo, member: dict, link: str, days: int) -> str | None:
    cfg = repo.settings
    with using(pdf.letter_language(cfg, member)):
        subject = _("Dein Zugang zu %(association)s", association=cfg.get("name", ""))
        body = "\n".join([
            _greeting(member), "",
            _("für dich wurde ein Zugang zur Mitgliederverwaltung von %(association)s eingerichtet. "
              "Mit diesem Link legst du dein Passwort fest (gültig %(days)s Tage):", association=cfg.get("name", ""),
              days=days),
            "", link, "", _signature(cfg)])
    return queue(repo, member, subject, body, None, {"invitation": True})


def queue_password_reset(repo: DataRepo, member: dict, username: str, link: str, hours: int) -> str | None:
    cfg = repo.settings
    with using(pdf.letter_language(cfg, member)):
        subject = _("Neues Passwort für %(association)s", association=cfg.get("name", ""))
        body = "\n".join([
            _greeting(member), "",
            _("jemand (hoffentlich du) hat für dein Login %(username)s ein neues Passwort angefordert. "
              "Mit diesem Link legst du es fest (gültig %(hours)s Stunden):", username=username, hours=hours),
            "", link, "",
            _("Hast du nichts angefordert? Dann ignoriere diese E-Mail; dein bisheriges Passwort bleibt gültig."),
            "", _signature(cfg)])
    return queue(repo, member, subject, body, None, {"password_reset": True})


def queue_application_received(repo: DataRepo, member: dict) -> None:
    """Confirmation to the applicant, and a short notice to the association's address."""
    cfg = repo.settings
    with using(pdf.letter_language(cfg, member)):
        body = "\n".join([_greeting(member), "",
                          _("danke für deinen Antrag auf Mitgliedschaft bei %(association)s. "
                            "Der Vorstand prüft ihn und meldet sich bei dir.", association=cfg.get("name", "")),
                          "", _signature(cfg)])
        queue(repo, member, _("Dein Antrag bei %(association)s", association=cfg.get("name", "")), body, None,
              {"application": True})
    if cfg.get("email"):
        with using(cfg.get("language")):
            repo.jobs.enqueue("mail", {
                "member": "", "to": cfg["email"], "name": cfg.get("name", ""),
                "subject": _("Neuer Mitgliedschaftsantrag: %(name)s", name=full_name(member)),
                "body": _("Ein neuer Antrag ist eingegangen (%(id)s). Annehmen oder ablehnen kannst du ihn "
                          "auf der Seite des Mitglieds.", id=member["id"]),
                "attach": None, "ref": {"notice": True}})


def queue_claim_submitted(repo: DataRepo, recipients: list[dict] | None, claim: dict, member: dict, link: str) -> int:
    """A short notice of a new expense claim to the treasurers (``recipients``: their member records),
    or, with ``None`` (no treasurer has an e-mail address), to the association's address. Returns the
    number of messages queued."""
    cfg = repo.settings
    currency = cfg.get("currency", "CHF")

    def text() -> tuple[str, str]:
        if claim.get("kind") == "work":
            subject = _("Neue Abrechnung für Arbeit %(id)s von %(name)s", id=claim["id"], name=full_name(member))
            body = _("%(name)s hat die Abrechnung für Arbeit %(id)s über %(amount)s %(currency)s eingereicht: %(text)s",
                     name=full_name(member), id=claim["id"], amount=fmt_money(claim["amount"]), currency=currency,
                     text=claim["text"])
        else:
            subject = _("Neue Spesenabrechnung %(id)s von %(name)s", id=claim["id"], name=full_name(member))
            body = _("%(name)s hat die Spesenabrechnung %(id)s über %(amount)s %(currency)s eingereicht: %(text)s",
                     name=full_name(member), id=claim["id"], amount=fmt_money(claim["amount"]), currency=currency,
                     text=claim["text"])
        return subject, "\n".join([body, "", _("Prüfen und genehmigen kannst du sie hier:"), link])

    n = 0
    for r in recipients or []:
        with using(pdf.letter_language(cfg, r)):
            subject, body = text()
            body = "\n".join([_greeting(r), "", body, "", _signature(cfg)])
        if queue(repo, r, subject, body, None, {"claim": claim["id"], "notice": True}):
            n += 1
    if recipients is None and cfg.get("email"):
        with using(cfg.get("language")):
            subject, body = text()
        repo.jobs.enqueue("mail", {"member": "", "to": cfg["email"], "name": cfg.get("name", ""), "subject": subject,
                                   "body": body, "attach": None, "ref": {"claim": claim["id"], "notice": True}})
        n = 1
    return n


def _group_footer(cfg: dict, group: "groups.Group", link: str) -> list[str]:
    lines = ["", "--", _("Du erhältst diese Nachricht als Mitglied der Gruppe «%(group)s» von %(association)s.",
                         group=group.label, association=cfg.get("name", ""))]
    if group.auto:
        lines.append(_("Rundschreiben an alle Mitglieder kannst du unter «Meine Daten» abbestellen."))
    if link:
        lines.append(_("Zur Gruppe: %(link)s", link=link))
    return lines


def queue_group_message(repo: DataRepo, group: "groups.Group", message: dict, recipients: list[dict],
                        reply_to: str | None = None, link: str = "") -> int:
    """One mail per recipient, in the recipient's language. Returns the number queued."""
    cfg = repo.settings
    n = 0
    for member in recipients:
        with using(pdf.letter_language(cfg, member)):
            subject = f"[{group.label}] {message['subject']}"
            body = "\n".join([message["body"].rstrip(), *_group_footer(cfg, group, link)])
        if queue(repo, member, subject, body, None, {"group": group.key, "message": message["id"]}, reply_to):
            n += 1
    return n


MEETING_MAILS = ("invite", "update", "cancel", "poll")


def _meeting_text(cfg: dict, group: "groups.Group", meeting: dict, kind: str, member: dict,
                  link: str) -> tuple[str, str]:
    title = meeting.get("title", "")
    when = groups.fmt_when(meeting["start"], meeting.get("end")) if meeting.get("start") else ""
    if kind == "poll":
        subject = _("Terminumfrage: %(title)s", title=title)
        intro = _("bitte gib an, welche Daten dir für den folgenden Termin passen:")
    elif kind == "cancel":
        subject = (_("Abgesagt: %(title)s, %(date)s", title=title, date=when) if when
                   else _("Abgesagt: %(title)s", title=title))
        intro = _("der folgende Termin wurde abgesagt:")
    elif kind == "update":
        subject = _("Geänderter Termin: %(title)s, %(date)s", title=title, date=when)
        intro = _("der folgende Termin wurde geändert:")
    else:
        subject = _("Einladung: %(title)s, %(date)s", title=title, date=when)
        intro = _("du bist zu folgendem Termin eingeladen:")
    lines = [_greeting(member), "", intro, "", title]
    if kind == "poll":
        lines += ["– " + groups.fmt_when(o["start"], o.get("end")) for o in meeting.get("options") or []]
    elif when:
        lines.append(_("Wann: %(date)s", date=when))
        if groups.fmt_repeat(meeting):
            lines.append(_("Wiederholung: %(rule)s", rule=groups.fmt_repeat(meeting)))
    if meeting.get("location"):
        lines.append(_("Wo: %(place)s", place=meeting["location"]))
    if meeting.get("agenda"):
        lines += ["", meeting["agenda"].rstrip()]
    if link:
        lines += ["", (_("Hier stimmst du ab: %(link)s", link=link) if kind == "poll" else
                       _("Hier sagst du zu oder ab: %(link)s", link=link) if kind != "cancel" else link)]
    if kind in ("invite", "update"):
        lines += ["", _("Den Termin für deinen Kalender findest du im Anhang.")]
    lines += ["", _signature(cfg), *_group_footer(cfg, group, "")]
    return f"[{group.label}] {subject}", "\n".join(lines)


def queue_meeting(repo: DataRepo, group: "groups.Group", meeting: dict, kind: str, recipients: list[dict],
                  base_url: str = "", link: str = "", reply_to: str | None = None) -> int:
    """Invitation, update, cancellation (with the ``.ics`` attached) or poll invitation; one mail per
    recipient in the recipient's language. Returns the number queued."""
    if kind not in MEETING_MAILS:
        raise ValueError(kind)
    cfg = repo.settings
    attach = None
    if kind != "poll" and meeting.get("start"):
        attach = {"type": "ics", "group": group.key, "meeting": meeting["id"], "base_url": base_url, "link": link}
    n = 0
    for member in recipients:
        with using(pdf.letter_language(cfg, member)):
            subject, body = _meeting_text(cfg, group, meeting, kind, member, link)
            if attach:
                attach = dict(attach, name=group.label)
        if queue(repo, member, subject, body, attach, {"group": group.key, "meeting": meeting["id"], "mail": kind},
                 reply_to):
            n += 1
    return n


def queue_test(repo: DataRepo, to: str, name: str) -> str:
    return repo.jobs.enqueue("mail", {"member": "", "to": to, "name": name,
                                      "subject": _("Test-E-Mail von Zäme"),
                                      "body": _("Diese Nachricht bestätigt, dass Zäme E-Mails versenden kann."),
                                      "attach": None, "ref": {"test": True}})


# ------------------------------------------------------------------ worker side
def build(repo: DataRepo, smtp, payload: dict) -> EmailMessage:
    cfg = repo.settings
    msg = EmailMessage()
    sender = smtp.sender or cfg.get("email") or ""
    if not sender:
        raise RuntimeError("kein Absender: smtp.sender oder E-Mail des Vereins fehlt")
    msg["From"] = formataddr((cfg.get("name", ""), sender))
    if payload.get("reply_to"):
        msg["Reply-To"] = payload["reply_to"]
    elif cfg.get("email") and cfg["email"] != sender:
        msg["Reply-To"] = cfg["email"]
    msg["To"] = formataddr((payload.get("name", ""), payload["to"]))
    msg["Subject"] = " ".join(str(payload["subject"]).split())
    msg["Date"] = formatdate(localtime=True)  # RFC 5322, independent of the system locale
    msg["Message-ID"] = make_msgid(domain=sender.rpartition("@")[2] or "zaeme.local")
    msg.set_content(payload["body"])
    attach = payload.get("attach") or {}
    if attach:
        data, filename, mime = _attachment(repo, attach)
        ctype, *params = [p.strip() for p in mime.split(";")]
        maintype, subtype = ctype.split("/")
        extra = dict(p.split("=", 1) for p in params)
        if maintype == "text":
            msg.add_attachment(data.decode("utf-8"), subtype=subtype, filename=filename, params=extra)
        else:
            msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename, params=extra)
    return msg


def _attachment(repo: DataRepo, attach: dict) -> tuple[bytes, str, str]:
    """(data, file name, MIME type) of an attachment."""
    if attach["type"] == "ics":
        group = groups.Groups(repo).get(attach["group"])
        meeting = groups.Groups(repo).meeting(group, attach["meeting"]) if group else None
        if not meeting or not meeting.get("start"):
            raise RuntimeError(f"Termin {attach['group']}/{attach['meeting']} nicht gefunden")
        name = attach.get("name") or (group.label if group else attach["group"])
        text = ical.calendar([ical.event(meeting, group.key, name, attach.get("base_url", ""),
                                         attach.get("link", ""))])
        return text.encode("utf-8"), "termin.ics", "text/calendar; method=PUBLISH"
    if attach["type"] == "assembly-ics":
        from ..assembly import core as assembly   # the assembly module sends through this one

        a = assembly.get(repo, attach["assembly"])
        with using(attach.get("lang") or repo.settings.get("language")):   # the member's language
            meeting = assembly.ical_meeting(a)
        text = ical.calendar([ical.event(meeting, "assembly", repo.settings.get("name", ""),
                                         attach.get("base_url", ""), attach.get("link", ""))])
        return text.encode("utf-8"), "versammlung.ics", "text/calendar; method=PUBLISH"
    if attach["type"] == "event-ics":
        from ..events import core as events_core   # the events module sends through this one

        ev = events_core.get(repo, attach["event"])
        if not ev:
            raise RuntimeError(f"Anlass {attach['event']} nicht gefunden")
        text = ical.calendar([ical.event(events_core.as_meeting(ev), "event", "", attach.get("base_url", ""),
                                         attach.get("link", ""))])
        return text.encode("utf-8"), "anlass.ics", "text/calendar; method=PUBLISH"
    ledger = Ledger.of(repo)   # the worker pass's Ledger: parsed once for a batch of mails
    if attach["type"] == "invoice":
        inv = ledger.invoice(attach["number"])
        if not inv:
            raise RuntimeError(f"Rechnung {attach['number']} nicht gefunden")
        return pdf.render(repo.settings, [pdf.Letter(invoice=inv, member=Members(repo).get(inv.member_id))]), \
            f"{inv.number}.pdf", "application/pdf"
    if attach["type"] == "reminder":
        event = events.find(repo, attach["event"], reminders.EVENT)
        if not event:
            raise RuntimeError(f"Mahnung {attach['event']} nicht gefunden")
        letters = reminders.letters(repo, ledger, reminders.members_of(repo, ledger, [event]), [event])
        return pdf.render(repo.settings, letters), f"{event['invoice']}-{event['level']}.pdf", "application/pdf"
    raise RuntimeError(f"unbekannter Anhang {attach['type']!r}")


def deliver(repo: DataRepo, smtp, msg: EmailMessage) -> str:
    """Send (or, in dry-run mode, write into .zaeme/outbox/). Raises on failure so the job is retried."""
    if smtp.dry_run:
        outbox = repo.local / "outbox"
        outbox.mkdir(parents=True, exist_ok=True)
        path = outbox / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{msg['Message-ID'].strip('<>').split('@')[0]}.eml"
        path.write_bytes(bytes(msg))
        return f"dry-run: {path.name}"
    context = ssl.create_default_context()
    if smtp.ssl:
        server = smtplib.SMTP_SSL(smtp.host, smtp.port, timeout=30, context=context)
    else:
        server = smtplib.SMTP(smtp.host, smtp.port, timeout=30)
    with server:
        if smtp.starttls and not smtp.ssl:
            server.starttls(context=context)
        if smtp.user:
            server.login(smtp.user, smtp.password)
        server.send_message(msg)
    return "sent"


def note_sent(repo: DataRepo, payload: dict, msg: EmailMessage) -> None:
    """Remember a delivery locally until the ``mail-log`` job commits it (no lock, no commit per mail)."""
    ref = payload.get("ref") or {}
    if ref.get("test") or ref.get("notice"):      # nothing to prove for these
        return
    note = {"ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "member": payload.get("member", ""),
            "subject": payload["subject"], "message_id": msg["Message-ID"], **(payload.get("ref") or {})}
    repo.local.mkdir(exist_ok=True)
    _append_lines(repo.local / SENT_FILE, (json.dumps(note, ensure_ascii=False) + "\n").encode("utf-8"))


def _append_lines(path, data: bytes) -> None:
    """Append ``data`` on a line of its own: a line cut short before (disk full, a kill while
    writing) is never glued to the next note."""
    with path.open("a+b") as f:
        if f.tell():
            f.seek(-1, 2)
            if f.read(1) != b"\n":
                data = b"\n" + data
        f.write(data)


def commit_sent(repo: DataRepo) -> int:
    """Move the local delivery notes into the event log, in one commit."""
    path = repo.local / SENT_FILE
    taking = path.with_suffix(".committing")    # left over if the last commit failed: retried now
    if path.exists():
        if taking.exists():
            _append_lines(taking, path.read_bytes())
            path.unlink()
        else:
            path.rename(taking)                 # new notes go into a fresh file meanwhile
    if not taking.exists():
        return 0
    notes, unreadable = [], []
    for line in taking.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip():
            try:
                note = json.loads(line)
            except ValueError:
                note = None
            if isinstance(note, dict):
                notes.append(note)
            else:
                unreadable.append(line)
    if unreadable:
        # a note cut short must not hold back all the others for good: kept aside, not committed
        with (repo.local / UNREADABLE_FILE).open("a", encoding="utf-8") as f:
            f.write("".join(line + "\n" for line in unreadable))
        tmp = taking.with_name(taking.name + ".tmp")     # only once, also if the commit below fails
        tmp.write_text("".join(json.dumps(n, ensure_ascii=False) + "\n" for n in notes), encoding="utf-8")
        os.replace(tmp, taking)
        log.warning("%s unlesbare Versandnotizen nach %s verschoben", len(unreadable), UNREADABLE_FILE)
    if notes:
        with repo.write(f"{len(notes)} E-Mails versandt [system]"):
            for n in notes:
                ts = n.pop("ts", "")
                events.append(repo, "mail", user="system", sent=ts, **n)
    taking.unlink()
    return len(notes)


def sent_log(repo: DataRepo, invoice: str | None = None) -> list[dict]:
    return events.query(repo, "mail", **({"invoice": invoice} if invoice else {}))
