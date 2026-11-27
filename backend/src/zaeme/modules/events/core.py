"""Events (Anlässe) with sign-up: concerts, open rehearsals, courses, the summer party.

Committed files::

    events/<id>/event.yaml      the event (title, date, place, description, places, waiting list …)
    events/<id>/signups.yaml    signups: [...]: who signed up, in the order they did

``<id>``: ``YYYYMMDD-<6 hex>`` like the meetings of groups. A sign-up is
``{"id", "at", "name", "email", "people", "member", "status", "note", "lang"}``; ``member`` is the
member ID of a member who signed up while logged in ("" for everyone else), ``status`` is
``confirmed`` or ``waiting``. Places count people (a sign-up for three takes three places);
``places: 0`` means no limit. The waiting list is first come, first served: when places become
free (a sign-up is removed, the event gets more places), the oldest waiting sign-ups move up as
long as they fit, and nobody overtakes them.

Privacy (DSG): sign-ups of non-members are deleted ``event_signup_retention_days`` (settings,
default 30) after the event by the worker job ``events-cleanup``; the event keeps only how many
there were (``purged``), and the event log records the deletion (``event-signups-deleted``, no
names). Members' sign-ups stay with the event, like their replies to meetings, and are part of
their data export. As for every change, the git history keeps the earlier versions of the files.

Writes must happen inside ``repo.write(...)``.
"""

from __future__ import annotations

import datetime as dt
import secrets
import shutil

from ...core import events as log
from ...core.errors import UserError
from ...core.i18n import _
from ...core.members import valid_email
from ...core.repo import DataRepo
from ..groups import core as G
from ..groups import ical

DIR = "events"
JOB = "events-cleanup"
MAX_PEOPLE = 10
MAX_PLACES = 100_000
RETENTION_DAYS = 30
STATUSES = ("planned", "cancelled")
LIMITS = {"title": 200, "location": 200, "description": 5000, "name": 120, "email": 200, "note": 500}
SINGLE_LINE = {"title", "location", "name", "email"}


class EventError(UserError):
    pass


def _text(data: dict, key: str, required: str | None = None) -> str:
    value = data.get(key)
    value = value.strip() if isinstance(value, str) else ""
    if key in SINGLE_LINE:
        value = " ".join(value.split())
    if required is not None and not value:
        raise EventError(required)
    if len(value) > LIMITS[key]:
        raise EventError(_("Der Text im Feld %(field)s ist zu lang.", field=key))
    return value


def retention_days(settings: dict) -> int:
    return int(settings.get("event_signup_retention_days", RETENTION_DAYS))


# ---------------------------------------------------------------- events
def get(repo: DataRepo, event_id: str) -> dict | None:
    if not G.ID_RE.fullmatch(event_id or ""):
        return None
    return repo.read_data(DIR, event_id, "event.yaml")


def records(repo: DataRepo) -> list[dict]:
    """All events, the earliest first."""
    folder = repo.path / DIR
    if not folder.is_dir():
        return []
    out = [get(repo, p.name) for p in folder.iterdir() if p.is_dir()]
    return sorted((e for e in out if e), key=lambda e: (e.get("start", ""), e["id"]))


def end(ev: dict) -> dt.datetime:
    start = ical.parse_local(ev["start"])
    return ical.parse_local(ev["end"]) if ev.get("end") else start + dt.timedelta(hours=1)


def closes(ev: dict) -> dt.datetime:
    """Until when one can sign up: ``signup_until``, else the start."""
    return ical.parse_local(ev.get("signup_until") or ev["start"])


def is_open(ev: dict, now: dt.datetime | None = None) -> bool:
    return ev.get("status") == "planned" and (now or ical.now_local()) < closes(ev)


def split(evs: list[dict], now: dt.datetime | None = None, past_limit: int = 20) -> tuple[list[dict], list[dict]]:
    """(upcoming, past newest first)."""
    now = now or ical.now_local()
    upcoming = [e for e in evs if end(e) >= now]
    past = [e for e in evs if end(e) < now]
    return upcoming, list(reversed(past))[:past_limit]


def _apply(ev: dict, data: dict, creating: bool) -> dict:
    for key in ("title", "location", "description"):
        if creating or data.get(key) is not None:
            ev[key] = _text(data, key, _("Bitte einen Titel angeben.") if key == "title" else None)
    if creating or data.get("start") is not None:
        start, stop = G._span(data.get("start"), data.get("end"))
        ev.update(start=start, end=stop)
    if creating or data.get("signup_until") is not None:
        until = G.parse_when(data.get("signup_until"))
        if until and until > (ev.get("end") or ev["start"]):
            raise EventError(_("Der Anmeldeschluss liegt nach dem Ende des Anlasses."))
        ev["signup_until"] = until
    if creating or data.get("places") is not None:
        try:
            places = int(data.get("places") or 0)
        except (TypeError, ValueError):
            raise EventError(_("Ungültige Anzahl Plätze.")) from None
        if not 0 <= places <= MAX_PLACES:
            raise EventError(_("Ungültige Anzahl Plätze."))
        ev["places"] = places
    for key in ("waitlist", "public"):
        if creating or data.get(key) is not None:
            ev[key] = bool(data.get(key))
    if creating or data.get("group") is not None:
        ev["group"] = str(data.get("group") or "").strip()
    return ev


def create(repo: DataRepo, data: dict, created_by: str) -> dict:
    ev = {"id": G.new_id(), "status": "planned", "created_by": created_by or "", "created": ical.now_iso(),
          "sequence": 0}
    ev = _apply(ev, data, creating=True)
    _save(repo, ev)
    _save_signups(repo, ev["id"], [])
    return ev


def update(repo: DataRepo, ev: dict, data: dict) -> tuple[dict, list[dict]]:
    """Change the event; with more places the waiting list moves up: (event, sign-ups moved up)."""
    if ev.get("status") == "cancelled":
        raise EventError(_("Ein abgesagter Anlass kann nicht mehr geändert werden."))
    ev = _apply(ev, data, creating=False)
    ev["sequence"] = int(ev.get("sequence") or 0) + 1
    _save(repo, ev)
    rows = signups(repo, ev["id"])
    moved = promote(ev, rows)
    if moved:
        _save_signups(repo, ev["id"], rows)
    return ev, moved


def cancel(repo: DataRepo, ev: dict) -> dict:
    if ev.get("status") == "cancelled":
        raise EventError(_("Der Anlass ist bereits abgesagt."))
    ev["status"] = "cancelled"
    ev["sequence"] = int(ev.get("sequence") or 0) + 1
    _save(repo, ev)
    return ev


def delete(repo: DataRepo, ev: dict) -> None:
    shutil.rmtree(repo.file(DIR, ev["id"]))


def _save(repo: DataRepo, ev: dict) -> None:
    repo.write_data(f"{DIR}/{ev['id']}/event.yaml", ev)


# ---------------------------------------------------------------- sign-ups
def signups(repo: DataRepo, event_id: str) -> list[dict]:
    return list((repo.read_data(DIR, event_id, "signups.yaml") or {}).get("signups") or [])


def _save_signups(repo: DataRepo, event_id: str, rows: list[dict]) -> None:
    repo.write_data(f"{DIR}/{event_id}/signups.yaml", {"signups": rows})


def taken(rows: list[dict]) -> int:
    return sum(int(r.get("people") or 0) for r in rows if r.get("status") == "confirmed")


def free(ev: dict, rows: list[dict]) -> int | None:
    """Free places, None without a limit."""
    places = int(ev.get("places") or 0)
    return max(0, places - taken(rows)) if places else None


def counts(ev: dict, rows: list[dict]) -> dict:
    waiting = [r for r in rows if r.get("status") == "waiting"]
    return {"confirmed": taken(rows), "waiting": sum(int(r.get("people") or 0) for r in waiting),
            "signups": len(rows), "free": free(ev, rows)}


def _fits(ev: dict, rows: list[dict], people: int) -> bool:
    room = free(ev, rows)
    return room is None or people <= room


def promote(ev: dict, rows: list[dict]) -> list[dict]:
    """Move waiting sign-ups up, oldest first, while they fit (changes ``rows``)."""
    moved = []
    for r in rows:
        if r.get("status") != "waiting":
            continue
        if not _fits(ev, rows, int(r.get("people") or 0)):
            break                                   # first come, first served: nobody overtakes
        r["status"] = "confirmed"
        moved.append(r)
    return moved


def find(rows: list[dict], signup_id: str) -> dict | None:
    return next((r for r in rows if r.get("id") == signup_id), None)


def of_member(rows: list[dict], member_id: str | None) -> dict | None:
    if not member_id:
        return None
    return next((r for r in rows if r.get("member") == member_id), None)


def _people(value) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise EventError(_("Ungültige Anzahl Personen.")) from None
    if not 1 <= n <= MAX_PEOPLE:
        raise EventError(_("Bitte 1 bis %(n)s Personen angeben.", n=MAX_PEOPLE))
    return n


def sign_up(repo: DataRepo, ev: dict, data: dict, member_id: str | None = None,
            now: dt.datetime | None = None) -> dict:
    """Add a sign-up (``data``: name, email, people, note, lang), or change the people of a
    member's own one. Returns the sign-up with its status (confirmed or waiting)."""
    if not is_open(ev, now):
        raise EventError(_("Für diesen Anlass ist keine Anmeldung mehr möglich."))
    people = _people(data.get("people", 1))
    note = _text(data, "note")
    rows = signups(repo, ev["id"])
    mine = of_member(rows, member_id)
    if mine:                                     # a member changes their sign-up
        return _change(repo, ev, rows, mine, people, note)[0]
    name = _text(data, "name", _("Bitte einen Namen angeben."))
    # a member's address comes from the member record (it may have none), anyone else must give one
    email = _text(data, "email", None if member_id else _("Bitte eine E-Mail-Adresse angeben."))
    if email and not valid_email(email):
        raise EventError(_("Ungültige E-Mail-Adresse"))
    waiting = any(r.get("status") == "waiting" for r in rows)
    if not waiting and _fits(ev, rows, people):
        status = "confirmed"
    elif ev.get("waitlist"):
        status = "waiting"
    elif free(ev, rows):
        raise EventError(_("Für %(n)s Personen hat es nicht genug Plätze (frei: %(free)s).",
                           n=people, free=free(ev, rows)))
    else:
        raise EventError(_("Der Anlass ist ausgebucht."))
    row = {"id": secrets.token_hex(4), "at": ical.now_iso(), "name": name, "email": email, "people": people,
           "member": member_id or "", "status": status, "note": note, "lang": str(data.get("lang") or "")}
    rows.append(row)
    _save_signups(repo, ev["id"], rows)
    return row


def change(repo: DataRepo, ev: dict, member_id: str, data: dict,
           now: dt.datetime | None = None) -> tuple[dict, list[dict]]:
    """Change the people and note of a member's own sign-up: (the sign-up, the sign-ups that moved
    up from the waiting list, the member's own one too when fewer people now fit)."""
    if not is_open(ev, now):
        raise EventError(_("Für diesen Anlass ist keine Anmeldung mehr möglich."))
    people = _people(data.get("people", 1))
    rows = signups(repo, ev["id"])
    mine = of_member(rows, member_id)
    if not mine:
        raise EventError(_("Anmeldung nicht gefunden."))
    return _change(repo, ev, rows, mine, people, _text(data, "note"))


def _change(repo: DataRepo, ev: dict, rows: list[dict], mine: dict, people: int,
            note: str) -> tuple[dict, list[dict]]:
    others = [r for r in rows if r is not mine]
    if mine["status"] == "confirmed" and not _fits(ev, others, people):
        raise EventError(_("Für %(n)s Personen hat es nicht genug Plätze (frei: %(free)s).",
                           n=people, free=free(ev, others)))
    if (mine["status"] == "confirmed" and people > int(mine.get("people") or 0)
            and any(r.get("status") == "waiting" for r in others)):   # nobody overtakes the waiting list
        raise EventError(_("Auf die freien Plätze warten schon andere Anmeldungen."))
    mine.update(people=people, note=note)
    moved = promote(ev, rows)
    _save_signups(repo, ev["id"], rows)
    return mine, moved


def remove(repo: DataRepo, ev: dict, signup_id: str) -> tuple[dict, list[dict]]:
    """Remove a sign-up: (the removed one, the sign-ups that moved up from the waiting list)."""
    rows = signups(repo, ev["id"])
    row = find(rows, signup_id)
    if not row:
        raise EventError(_("Anmeldung nicht gefunden."))
    rows.remove(row)
    moved = promote(ev, rows) if ev.get("status") == "planned" else []
    _save_signups(repo, ev["id"], rows)
    return row, moved


# ---------------------------------------------------------------- privacy
def due_for_cleanup(repo: DataRepo, today: dt.date | None = None) -> list[dict]:
    """Events whose non-member sign-ups are due for deletion."""
    today = today or ical.now_local().date()
    days = retention_days(repo.settings)
    return [ev for ev in records(repo)
            if end(ev).date() + dt.timedelta(days=days) < today
            and any(not r.get("member") for r in signups(repo, ev["id"]))]


def purge(repo: DataRepo, today: dt.date | None = None) -> list[tuple[str, int, int]]:
    """Delete the sign-ups of non-members of every event that is long enough over; record it.
    Returns (event, sign-ups, people) per event. Call inside ``repo.write``."""
    done = []
    for ev in due_for_cleanup(repo, today):
        rows = signups(repo, ev["id"])
        kept = [r for r in rows if r.get("member")]
        gone = [r for r in rows if not r.get("member")]
        people = sum(int(r.get("people") or 0) for r in gone)
        before = ev.get("purged") or {}
        ev["purged"] = {"date": (today or ical.now_local().date()).isoformat(),
                        "signups": int(before.get("signups") or 0) + len(gone),
                        "people": int(before.get("people") or 0) + people}
        _save(repo, ev)
        _save_signups(repo, ev["id"], kept)
        log.append(repo, "event-signups-deleted", user="system", event=ev["id"], signups=len(gone),
                   people=people, days=retention_days(repo.settings))
        done.append((ev["id"], len(gone), people))
    return done


def member_signups(repo: DataRepo, member_id: str | None) -> list[tuple[dict, dict]]:
    """(event, sign-up) of every event the member signed up for, the earliest first."""
    if not member_id:
        return []
    out = []
    for ev in records(repo):
        row = of_member(signups(repo, ev["id"]), member_id)
        if row:
            out.append((ev, row))
    return out


def personal_data(repo: DataRepo, member_id: str | None) -> list[dict]:
    """The member's sign-ups (right of access, Art. 25 DSG)."""
    return [{"event": ev["id"], "title": ev.get("title", ""), "start": ev.get("start"), **row}
            for ev, row in member_signups(repo, member_id)]


def as_meeting(ev: dict) -> dict:
    """The event in the shape ``ical.event()`` takes."""
    return {"id": ev["id"], "title": ev.get("title", ""), "start": ev["start"], "end": ev.get("end"),
            "location": ev.get("location", ""), "agenda": ev.get("description", ""),
            "status": ev.get("status"), "sequence": ev.get("sequence", 0)}


# ---------------------------------------------------------------- e-mail (module "mail")
MAILS = ("confirmed", "waiting", "promoted", "cancelled")


def mail_text(cfg: dict, ev: dict, row: dict, kind: str, link: str = "", cancel_link: str = "") -> tuple[str, str]:
    """Subject and text of a mail to someone who signed up, in the current language."""
    title = ev.get("title", "")
    when = G.fmt_when(ev["start"], ev.get("end"))
    if kind == "cancelled":
        subject = _("Abgesagt: %(title)s, %(date)s", title=title, date=when)
        intro = _("leider ist der folgende Anlass abgesagt:")
    elif kind == "waiting":
        subject = _("Warteliste: %(title)s, %(date)s", title=title, date=when)
        intro = _("der Anlass ist zurzeit ausgebucht. Du stehst auf der Warteliste; wird ein Platz frei, "
                  "rückst du automatisch nach und bekommst eine E-Mail.")
    elif kind == "promoted":
        subject = _("Du hast einen Platz: %(title)s, %(date)s", title=title, date=when)
        intro = _("es ist ein Platz frei geworden. Deine Anmeldung ist jetzt bestätigt:")
    else:
        subject = _("Anmeldung bestätigt: %(title)s, %(date)s", title=title, date=when)
        intro = _("danke für deine Anmeldung. Wir freuen uns auf dich:")
    lines = [_("Hallo %(name)s", name=row.get("name", "")), "", intro, "", title,
             _("Wann: %(date)s", date=when)]
    if ev.get("location"):
        lines.append(_("Wo: %(place)s", place=ev["location"]))
    lines.append(_("Anzahl Personen: %(n)s", n=row.get("people", 1)))
    if ev.get("description") and kind != "cancelled":
        lines += ["", ev["description"].rstrip()]
    if link and kind != "cancelled":
        lines += ["", link]
    if cancel_link and kind != "cancelled":
        lines += ["", _("Kannst du doch nicht kommen? Hier meldest du dich ab: %(link)s", link=cancel_link)]
    if kind in ("confirmed", "promoted"):
        lines += ["", _("Den Anlass für deinen Kalender findest du im Anhang.")]
    lines += ["", _("Herzliche Grüsse") + "\n" + cfg.get("name", "")]
    return subject, "\n".join(lines)


def queue_mail(repo: DataRepo, ev: dict, row: dict, kind: str, base_url: str = "", link: str = "",
               cancel_link: str = "") -> str | None:
    """Queue one mail to the person who signed up, in the language they used (worker job ``mail``).
    The delivery log notes only the event and the sign-up ID, no address."""
    if kind not in MAILS:
        raise ValueError(kind)
    if not row.get("email"):
        return None
    from ...core.i18n import using

    with using(row.get("lang") or repo.settings.get("language")):
        subject, body = mail_text(repo.settings, ev, row, kind, link, cancel_link)
    attach = ({"type": "event-ics", "event": ev["id"], "base_url": base_url, "link": link}
              if kind in ("confirmed", "promoted") else None)
    return repo.jobs.enqueue("mail", {"member": row.get("member") or "", "to": row["email"], "name": row.get("name", ""),
                                      "subject": subject, "body": body, "attach": attach,
                                      "ref": {"event": ev["id"], "signup": row["id"], "mail": f"event-{kind}"},
                                      "reply_to": None})
