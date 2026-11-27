"""Groups (working groups, teams, committees), their messages and meetings.

Committed files::

    groups/<key>/group.yaml             a hand-made group (members, leaders, optional list address)
    groups/<key>/messages/<id>.yaml     messages (also for automatic groups)
    groups/<key>/meetings/<id>.yaml     meetings and date polls (also for automatic groups)

Automatic groups (``auto-members``, ``auto-board``, ``auto-cat-<category>``) are computed from the
member records and logins, never stored; only their messages and meetings are. A group shows and
mails only *current* members; unknown or former members' IDs in a file are ignored.

Local only (``.zaeme/calendar-tokens.json``): ``{sha256(token): member_id}`` for the personal
calendar feeds.

Writes must happen inside ``repo.write(...)``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import secrets
import shutil
from dataclasses import dataclass, field

from ...core.auth import Users
from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.members import EXTERNAL, Members, full_name
from ...core.repo import DataRepo
from ...core.util import ascii_slug
from . import ical

KEY_RE = re.compile(r"[a-z0-9][a-z0-9-]{1,39}")
# the part before the @ of a group's list address (vorstand@<domain>, module "addressbooks")
LIST_RE = re.compile(r"[a-z0-9](?:[a-z0-9._-]{0,62}[a-z0-9])?")
ID_RE = re.compile(r"\d{8}-[0-9a-f]{6}")
AUTO_PREFIX = "auto"
AUTO_MEMBERS, AUTO_BOARD, AUTO_CAT = "auto-members", "auto-board", "auto-cat-"
AUTO_NAMES = {AUTO_MEMBERS: N_("Alle Mitglieder"), AUTO_BOARD: N_("Vorstand")}
ANSWERS = ("yes", "no", "maybe")
STATUSES = ("planned", "poll", "cancelled")
TOKENS_FILE = "calendar-tokens.json"
FEED_DAYS = 90
MAX_OPTIONS = 20
SINGLE_LINE = {"name", "subject", "title", "location"}
LIMITS = {"name": 80, "description": 2000, "subject": 200, "body": 20000, "title": 200, "location": 200,
          "agenda": 5000, "note": 500}


class GroupError(UserError):
    pass


@dataclass
class Group:
    key: str
    name: str
    description: str = ""
    members: list[str] = field(default_factory=list)
    leaders: list[str] = field(default_factory=list)
    created: str = ""
    auto: bool = False
    list_address: str = ""

    @property
    def label(self) -> str:
        """The name in the current language (automatic groups have translated names)."""
        return _(self.name) if self.auto else self.name

    def to_json(self) -> dict:
        out = {"key": self.key, "name": self.name, "description": self.description, "members": self.members,
               "leaders": self.leaders, "created": self.created}
        if self.list_address:
            out["list_address"] = self.list_address
        return out


def _text(data: dict, key: str, required: str | None = None) -> str:
    value = data.get(key)
    value = value.strip() if isinstance(value, str) else ""
    if key in SINGLE_LINE:
        value = " ".join(value.split())             # no line breaks in names, subjects, titles
    if required is not None and not value:
        raise GroupError(required)
    if len(value) > LIMITS.get(key, 2000):
        raise GroupError(_("Der Text im Feld %(field)s ist zu lang.", field=key))
    return value


def new_id() -> str:
    return f"{ical.now_local():%Y%m%d}-{secrets.token_hex(3)}"


def parse_when(value, field_name: str = "start") -> str | None:
    """``YYYY-MM-DDTHH:MM`` (seconds are dropped) or None for an empty value."""
    if value in (None, ""):
        return None
    try:
        when = dt.datetime.fromisoformat(str(value).strip())
    except ValueError:
        raise GroupError(_("Ungültige Zeitangabe: %(value)s (erwartet JJJJ-MM-TTTHH:MM)", value=value)) from None
    if when.tzinfo is not None:
        raise GroupError(_("Ungültige Zeitangabe: %(value)s (erwartet JJJJ-MM-TTTHH:MM)", value=value))
    return when.strftime(ical.LOCAL_FORMAT)


def _span(start, end) -> tuple[str, str | None]:
    s = parse_when(start)
    if not s:
        raise GroupError(_("Bitte Datum und Beginn angeben."))
    e = end
    if isinstance(e, str) and re.fullmatch(r"\d{1,2}:\d{2}", e.strip()):    # only a time: same day
        e = f"{s[:10]}T{e.strip().zfill(5)}"
    e = parse_when(e)
    if e and e < s:
        raise GroupError(_("Das Ende liegt vor dem Beginn."))
    return s, e


def meeting_end(m: dict) -> dt.datetime | None:
    """When a meeting is over (polls: the last option, series: the last date), for upcoming / past."""
    if m.get("status") == "poll":
        ends = [ical.parse_local(o.get("end") or o["start"]) for o in m.get("options") or []]
        return max(ends) if ends else None
    dates = ical.occurrences(m)
    if dates:
        return dates[-1][1]
    if not m.get("start"):
        return None
    start = ical.parse_local(m["start"])        # a series whose dates are all skipped
    return ical.parse_local(m["end"]) if m.get("end") else start + dt.timedelta(hours=1)


def next_date(m: dict, now: dt.datetime | None = None) -> tuple[str, str] | None:
    """(start, end) of the next date of a series that is not over yet (else its last date); None
    for single meetings and polls."""
    if not (m.get("repeat") or {}).get("freq") or m.get("status") == "poll":
        return None
    now = now or ical.now_local()
    dates = ical.occurrences(m)
    if not dates:
        return None
    s, e = next(((s, e) for s, e in dates if e >= now), dates[-1])
    return s.strftime(ical.LOCAL_FORMAT), e.strftime(ical.LOCAL_FORMAT)


def sort_key(m: dict) -> str:
    if m.get("status") == "poll":
        return min((o["start"] for o in m.get("options") or []), default="")
    nxt = next_date(m)
    return nxt[0] if nxt else m.get("start") or ""


REPEATS = {"weekly": N_("wöchentlich"), "biweekly": N_("alle zwei Wochen"),
           "monthly": N_("monatlich am gleichen Datum"), "monthly-day": N_("monatlich am gleichen Wochentag")}


def fmt_repeat(m: dict) -> str:
    """``wöchentlich bis 30.06.2027`` for a series (in the current language), "" otherwise."""
    rep = m.get("repeat") or {}
    if not rep.get("freq"):
        return ""
    until = dt.date.fromisoformat(rep["until"])
    return _("%(freq)s bis %(date)s", freq=_(REPEATS[rep["freq"]]), date=f"{until:%d.%m.%Y}")


def _repeat(data, start: str, strict: bool = True) -> dict | None:
    """A series ``{"freq", "until", "skip"}`` from the form; None without a frequency. Not
    ``strict`` (the stored series after a new start): skipped dates that no longer belong to it
    are dropped instead of refused."""
    data = data or {}
    freq = str(data.get("freq") or "").strip()
    if not freq:
        return None
    if freq not in ical.FREQS:
        raise GroupError(_("Unbekannte Wiederholung."))
    try:
        until = dt.date.fromisoformat(str(data.get("until") or "").strip())
    except ValueError:
        raise GroupError(_("Bitte angeben, bis wann sich der Termin wiederholt.")) from None
    first = ical.parse_local(start).date()
    if until <= first:
        raise GroupError(_("Das Ende der Wiederholung liegt vor dem ersten Termin."))
    days = ical.series_dates(first, freq, until)
    if len(days) > ical.MAX_OCCURRENCES:
        raise GroupError(_("Höchstens %(n)s Termine in einer Serie.", n=ical.MAX_OCCURRENCES))
    skip = []
    for value in data.get("skip") or []:
        try:
            day = dt.date.fromisoformat(str(value).strip())
        except ValueError:
            raise GroupError(_("Ungültiges Datum: %(value)s", value=value)) from None
        if day not in days:
            if not strict:
                continue
            raise GroupError(_("Der %(date)s ist kein Datum dieser Serie.", date=f"{day:%d.%m.%Y}"))
        skip.append(day.isoformat())
    return {"freq": freq, "until": until.isoformat(), "skip": sorted(set(skip))}


def fmt_when(start: str, end: str | None = None) -> str:
    """``03.12.2026, 19:30–21:30`` (the same in every language)."""
    s = ical.parse_local(start)
    out = f"{s:%d.%m.%Y, %H:%M}"
    if end:
        e = ical.parse_local(end)
        out += f"–{e:%H:%M}" if e.date() == s.date() else f" – {e:%d.%m.%Y, %H:%M}"
    return out


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Groups:
    """Groups of one data directory. Cheap to create; create one per request."""

    def __init__(self, repo: DataRepo, members: Members | None = None, users: Users | None = None):
        self.repo = repo
        self.members = members or Members(repo)
        self.users = users or Users(repo)
        self.dir = repo.path / "groups"
        self._current: dict[str, dict] | None = None

    # ------------------------------------------------------------ members
    @property
    def current(self) -> dict[str, dict]:
        """The people groups can hold, by ID, sorted by name: current members and the external people
        whose work has not ended (e.g. a board member who is not a member of the association). The
        automatic groups of members and categories take only the members (``is_member``)."""
        if self._current is None:
            people = self.members.current() + self.members.externals()
            people.sort(key=lambda m: (m.get("last_name", "").lower(), m.get("first_name", "").lower()))
            self._current = {m["id"]: m for m in people}
        return self._current

    @staticmethod
    def is_member(m: dict) -> bool:
        return m.get("status") != EXTERNAL

    def name(self, member_id: str) -> str:
        return full_name(self.current.get(member_id) or self.members.get(member_id))

    def people(self, ids) -> list[dict]:
        wanted = set(ids)
        return [{"id": i, "name": full_name(self.current[i])} for i in self.current if i in wanted]

    # ------------------------------------------------------------ groups
    def auto_groups(self) -> list[Group]:
        out = [Group(AUTO_MEMBERS, AUTO_NAMES[AUTO_MEMBERS], auto=True),
               Group(AUTO_BOARD, AUTO_NAMES[AUTO_BOARD], auto=True)]
        for key, cat in (self.repo.settings.get("categories") or {}).items():
            out.append(Group(f"{AUTO_CAT}{key}", cat.get("label") or key, auto=True))
        return out

    def handmade(self) -> list[Group]:
        out = []
        if self.dir.is_dir():
            for p in sorted(self.dir.iterdir()):
                g = self._load(p.name)
                if g:
                    out.append(g)
        return sorted(out, key=lambda g: g.name.lower())

    def all(self) -> list[Group]:
        return self.auto_groups() + self.handmade()

    def _load(self, key: str) -> Group | None:
        if not KEY_RE.fullmatch(key) or key.startswith(AUTO_PREFIX):
            return None
        data = self.repo.read_data("groups", key, "group.yaml")
        if not data:
            return None
        return Group(key=key, name=data.get("name") or key, description=data.get("description", ""),
                     members=list(data.get("members") or []), leaders=list(data.get("leaders") or []),
                     created=data.get("created", ""), list_address=data.get("list_address") or "")

    def get(self, key: str) -> Group | None:
        if (key or "").startswith(AUTO_PREFIX):
            return next((g for g in self.auto_groups() if g.key == key), None)
        return self._load(key or "")

    def member_ids(self, group: Group) -> list[str]:
        """Current members of the group, sorted by name."""
        if group.key == AUTO_MEMBERS:
            return [i for i, m in self.current.items() if self.is_member(m)]
        if group.key == AUTO_BOARD:
            board = {u.get("member_id") for u in self.users.all().values()
                     if u.get("active") and "board" in (u.get("roles") or [])}
            return [i for i in self.current if i in board]
        if group.key.startswith(AUTO_CAT):
            cat = group.key[len(AUTO_CAT):]
            return [i for i, m in self.current.items() if m.get("category") == cat and self.is_member(m)]
        wanted = set(group.members)
        return [i for i in self.current if i in wanted]

    def leader_ids(self, group: Group) -> list[str]:
        if group.auto:
            return []
        wanted = set(group.leaders)
        return [i for i in self.current if i in wanted]

    def access(self, group: Group, member_id: str | None, can_manage: bool) -> tuple[bool, bool]:
        """(may view, may lead) for a login. Managers act as leaders everywhere."""
        if can_manage:
            return True, True
        if not member_id:
            return False, False
        return member_id in self.member_ids(group), member_id in self.leader_ids(group)

    def _check_ids(self, ids) -> list[str]:
        ids = list(dict.fromkeys(str(i) for i in ids or []))
        for i in ids:
            if i not in self.current:
                raise GroupError(_("Unbekanntes oder ehemaliges Mitglied: %(id)s", id=i))
        return ids

    def _key_for(self, name: str, key: str | None) -> str:
        if key:
            key = key.strip().lower()
            if not KEY_RE.fullmatch(key) or key.startswith(AUTO_PREFIX):
                raise GroupError(_("Ungültiger Schlüssel: 2–40 Zeichen, nur a-z, 0-9 und Bindestrich, "
                                   "nicht mit «auto» beginnend."))
            if (self.dir / key).exists():
                raise GroupError(_("Eine Gruppe mit diesem Schlüssel gibt es bereits."))
            return key
        base = ascii_slug(name).lower()[:36].strip("-") or "gruppe"
        if base.startswith(AUTO_PREFIX) or len(base) < 2:
            base = f"g-{base}"[:36]
        key, n = base, 2
        while (self.dir / key).exists():
            key, n = f"{base}-{n}", n + 1
        return key

    def create(self, name: str, key: str | None = None, description: str = "") -> Group:
        data = {"name": name, "description": description}
        name = _text(data, "name", _("Bitte einen Namen angeben."))
        group = Group(key=self._key_for(name, key), name=name, description=_text(data, "description"),
                      created=ical.now_local().date().isoformat())
        self._save(group)
        return group

    def _save(self, group: Group) -> None:
        self.repo.write_data(f"groups/{group.key}/group.yaml", group.to_json())

    def _check_list_address(self, group: Group, value: str) -> str:
        value = (value or "").strip().lower()
        if not value:
            return ""
        if "@" in value or ".." in value or not LIST_RE.fullmatch(value):   # no two dots in a row
            raise GroupError(_("Ungültige Verteileradresse: nur der Teil vor dem @, mit a-z, 0-9, Punkt, "
                               "Bindestrich und Unterstrich."))
        if any(g.list_address == value for g in self.handmade() if g.key != group.key):
            raise GroupError(_("Diese Verteileradresse hat bereits eine andere Gruppe."))
        return value

    def update(self, group: Group, name: str | None = None, description: str | None = None,
               members: list[str] | None = None, leaders: list[str] | None = None,
               list_address: str | None = None) -> Group:
        if group.auto:
            raise GroupError(_("Automatische Gruppen können nicht geändert werden."))
        if not self.repo.has_data("groups", group.key, "group.yaml"):
            raise GroupError(_("Diese Gruppe gibt es nicht mehr."))    # deleted meanwhile: never bring it back
        if name is not None:
            group.name = _text({"name": name}, "name", _("Bitte einen Namen angeben."))
        if description is not None:
            group.description = _text({"description": description}, "description")
        if members is not None:
            group.members = self._check_ids(members)
        if leaders is not None:
            group.leaders = self._check_ids(leaders)
        if list_address is not None:
            group.list_address = self._check_list_address(group, list_address)
        for lead in group.leaders:                     # leaders are always members
            if lead not in group.members:
                group.members.append(lead)
        self._save(group)
        return group

    def delete(self, group: Group) -> None:
        if group.auto:
            raise GroupError(_("Automatische Gruppen können nicht gelöscht werden."))
        shutil.rmtree(self.repo.file("groups", group.key))

    # ------------------------------------------------------------ messages
    def messages(self, group: Group, limit: int = 50) -> list[dict]:
        out = [self.repo.read_data("groups", group.key, "messages", p.name)
               for p in self.repo.data_files("groups", group.key, "messages") if ID_RE.fullmatch(p.stem)]
        out = [m for m in out if m]
        return sorted(out, key=lambda m: (m.get("date", ""), m.get("id", "")), reverse=True)[:limit]

    def message(self, group: Group, msg_id: str) -> dict | None:
        if not ID_RE.fullmatch(msg_id or ""):
            return None
        return self.repo.read_data("groups", group.key, "messages", f"{msg_id}.yaml")

    def add_message(self, group: Group, author: str, author_name: str, subject: str, body: str,
                    mailed: int = 0) -> dict:
        data = {"subject": subject, "body": body}
        msg = {"id": new_id(), "date": ical.now_iso(), "author": author or "", "author_name": author_name,
               "subject": _text(data, "subject", _("Bitte einen Betreff angeben.")),
               "body": _text(data, "body", _("Bitte einen Text eingeben.")), "mailed": int(mailed)}
        self.repo.write_data(f"groups/{group.key}/messages/{msg['id']}.yaml", msg)
        return msg

    def delete_message(self, group: Group, msg_id: str) -> None:
        if not self.message(group, msg_id):
            raise GroupError(_("Nachricht nicht gefunden."))
        self.repo.remove_data(f"groups/{group.key}/messages/{msg_id}.yaml")

    def mail_recipients(self, group: Group, exclude: str | None = None) -> list[dict]:
        """Current members with an address, without ``exclude`` (the author) and, for automatic
        groups, without those who opted out (``no_group_mail``)."""
        out = []
        for i in self.member_ids(group):
            m = self.current[i]
            if i == exclude or not m.get("email"):
                continue
            if group.auto and m.get("no_group_mail"):
                continue
            out.append(m)
        return out

    # ------------------------------------------------------------ meetings
    def meetings(self, group: Group) -> list[dict]:
        out = [self.repo.read_data("groups", group.key, "meetings", p.name)
               for p in self.repo.data_files("groups", group.key, "meetings") if ID_RE.fullmatch(p.stem)]
        return sorted((m for m in out if m), key=sort_key)

    def meeting(self, group: Group, meeting_id: str) -> dict | None:
        if not ID_RE.fullmatch(meeting_id or ""):
            return None
        return self.repo.read_data("groups", group.key, "meetings", f"{meeting_id}.yaml")

    def split(self, meetings: list[dict], now: dt.datetime | None = None,
              past_limit: int = 20) -> tuple[list[dict], list[dict]]:
        """(upcoming, past newest first)."""
        now = now or ical.now_local()
        upcoming, past = [], []
        for m in meetings:
            end = meeting_end(m)
            (upcoming if end is None or end >= now else past).append(m)
        return upcoming, list(reversed(past))[:past_limit]

    def next_meeting(self, group: Group, now: dt.datetime | None = None) -> dict | None:
        upcoming, __ = self.split(self.meetings(group), now)
        return next((m for m in upcoming if m.get("status") == "planned"), None)

    def _save_meeting(self, group: Group, m: dict) -> None:
        self.repo.write_data(f"groups/{group.key}/meetings/{m['id']}.yaml", m)

    def _apply(self, m: dict, data: dict, creating: bool) -> dict:
        for key in ("title", "location", "agenda"):
            if creating or data.get(key) is not None:
                m[key] = _text(data, key, _("Bitte einen Titel angeben.") if key == "title" else None)
        options = data.get("options")
        if options is not None and len(options) >= 2:
            if len(options) > MAX_OPTIONS:
                raise GroupError(_("Höchstens %(n)s Daten für eine Terminumfrage.", n=MAX_OPTIONS))
            old = {o["id"]: o for o in m.get("options") or []}
            used = [int(i[1:]) for i in old if i[1:].isdigit()]
            counter = max(used, default=0)
            new = []
            for o in options:
                s, e = _span(o.get("start"), o.get("end"))
                oid = o.get("id")
                if oid not in old or oid in {x["id"] for x in new}:
                    counter += 1
                    oid = f"o{counter}"
                new.append({"id": oid, "start": s, "end": e})
            ids = {o["id"] for o in new}
            m.update(status="poll", options=new, start=None, end=None)
            m["votes"] = {k: [o for o in v if o in ids] for k, v in (m.get("votes") or {}).items()}
            m.pop("repeat", None)                          # a poll has no series (yet)
            return m
        if options:                                        # exactly one date: a planned meeting
            start, end = options[0].get("start"), options[0].get("end")
        elif data.get("start") is not None or creating:
            start, end = data.get("start"), data.get("end")
        elif m.get("status") == "poll":                    # only texts changed
            return m
        else:
            start, end = m.get("start"), data.get("end") if data.get("end") is not None else m.get("end")
        s, e = _span(start, end)
        m.update(status="planned", start=s, end=e)
        m.pop("options", None)
        m.pop("votes", None)
        if "repeat" in data and data["repeat"] is not None:   # None on an update: the series stays
            m["repeat"] = _repeat(data["repeat"], s)
        elif m.get("repeat"):
            m["repeat"] = _repeat(m["repeat"], s, strict=False)   # check it again against the new start
        if not m.get("repeat"):
            m.pop("repeat", None)
        return m

    def create_meeting(self, group: Group, data: dict, created_by: str) -> dict:
        m = {"id": new_id(), "replies": {}, "created_by": created_by or "", "sequence": 0}
        m = self._apply(m, data, creating=True)
        self._save_meeting(group, m)
        return m

    def _existing(self, group: Group, meeting_id: str) -> dict:
        m = self.meeting(group, meeting_id)
        if not m:
            raise GroupError(_("Termin nicht gefunden."))
        return m

    def update_meeting(self, group: Group, meeting_id: str, data: dict) -> dict:
        m = self._existing(group, meeting_id)
        if m.get("status") == "cancelled":
            raise GroupError(_("Ein abgesagter Termin kann nicht mehr geändert werden."))
        m = self._apply(m, data, creating=False)
        m["sequence"] = int(m.get("sequence") or 0) + 1
        self._save_meeting(group, m)
        return m

    def cancel_meeting(self, group: Group, meeting_id: str) -> dict:
        m = self._existing(group, meeting_id)
        if m.get("status") == "cancelled":
            raise GroupError(_("Der Termin ist bereits abgesagt."))
        m["status"] = "cancelled"
        m["sequence"] = int(m.get("sequence") or 0) + 1
        self._save_meeting(group, m)
        return m

    def _check_member(self, group: Group, member_id: str | None) -> str:
        if not member_id:
            raise GroupError(_("Antworten und abstimmen können nur Logins mit Mitgliederdatensatz."))
        if member_id not in self.member_ids(group):
            raise GroupError(_("Nur Mitglieder der Gruppe können antworten."))
        return member_id

    def reply(self, group: Group, meeting_id: str, member_id: str | None, answer: str, note: str = "") -> dict:
        m = self._existing(group, meeting_id)
        member_id = self._check_member(group, member_id)
        if m.get("status") == "cancelled":
            raise GroupError(_("Der Termin wurde abgesagt."))
        if m.get("status") == "poll":
            raise GroupError(_("Für diese Terminumfrage ist noch kein Datum festgelegt."))
        if answer not in ANSWERS:
            raise GroupError(_("Ungültige Antwort."))
        m.setdefault("replies", {})[member_id] = {"answer": answer, "note": _text({"note": note}, "note"),
                                                  "at": ical.now_iso()}
        self._save_meeting(group, m)
        return m

    def vote(self, group: Group, meeting_id: str, member_id: str | None, options: list[str]) -> dict:
        m = self._existing(group, meeting_id)
        member_id = self._check_member(group, member_id)
        if m.get("status") != "poll":
            raise GroupError(_("Das ist keine Terminumfrage."))
        ids = [o["id"] for o in m.get("options") or []]
        chosen = list(dict.fromkeys(options or []))
        if any(o not in ids for o in chosen):
            raise GroupError(_("Unbekanntes Datum in der Abstimmung."))
        m.setdefault("votes", {})[member_id] = [o for o in ids if o in chosen]
        self._save_meeting(group, m)
        return m

    def decide(self, group: Group, meeting_id: str, option: str) -> dict:
        m = self._existing(group, meeting_id)
        if m.get("status") != "poll":
            raise GroupError(_("Das ist keine Terminumfrage."))
        chosen = next((o for o in m.get("options") or [] if o["id"] == option), None)
        if not chosen:
            raise GroupError(_("Unbekanntes Datum in der Abstimmung."))
        m.update(status="planned", start=chosen["start"], end=chosen.get("end"))
        m.pop("options", None)
        m.pop("votes", None)
        m["sequence"] = int(m.get("sequence") or 0) + 1
        self._save_meeting(group, m)
        return m

    def counts(self, group: Group, m: dict) -> dict:
        ids = self.member_ids(group)
        replies = m.get("replies") or {}
        out = {a: 0 for a in ANSWERS}
        for i in ids:
            answer = (replies.get(i) or {}).get("answer")
            if answer in out:
                out[answer] += 1
        out["open"] = len(ids) - sum(out.values())
        return out

    def personal_data(self, member_id: str) -> dict:
        """Everything the groups store about one member (right of access, Art. 25 DSG): group
        memberships and roles, own messages, replies to meetings and votes in date polls."""
        out: dict = {"groups": [], "messages": [], "replies": [], "votes": []}
        for g in self.all():
            if g.auto:
                if member_id in self.member_ids(g):
                    out["groups"].append({"key": g.key, "name": g.label, "automatic": True})
            elif member_id in g.members or member_id in g.leaders:
                out["groups"].append({"key": g.key, "name": g.name, "leader": member_id in g.leaders})
        if not self.dir.is_dir():
            return out
        # every folder, also automatic category groups whose key KEY_RE doesn't cover (e.g. gönner)
        for folder in sorted(p for p in self.dir.iterdir()
                             if p.is_dir() and not p.is_symlink() and not p.name.startswith(".")):
            for p in self.repo.data_files("groups", folder.name, "messages"):
                msg = self.repo.read_data("groups", folder.name, "messages", p.name) or {}
                if msg.get("author") == member_id:
                    out["messages"].append({"group": folder.name, **msg})
            for p in self.repo.data_files("groups", folder.name, "meetings"):
                m = self.repo.read_data("groups", folder.name, "meetings", p.name) or {}
                about = {"group": folder.name, "meeting": m.get("id"), "title": m.get("title", "")}
                if member_id in (m.get("replies") or {}):
                    out["replies"].append({**about, **m["replies"][member_id]})
                if member_id in (m.get("votes") or {}):
                    out["votes"].append({**about, "options": m["votes"][member_id]})
        return out

    def groups_of(self, member_id: str | None) -> list[Group]:
        if not member_id:
            return []
        return [g for g in self.all() if member_id in self.member_ids(g)]

    def feed_meetings(self, member_id: str, now: dt.datetime | None = None) -> list[tuple[Group, dict]]:
        """Meetings of the member's groups from ``FEED_DAYS`` ago on, polls left out; a series as
        one meeting per date (``ical.expand()``)."""
        since = (now or ical.now_local()) - dt.timedelta(days=FEED_DAYS)
        out = []
        for g in self.groups_of(member_id):
            for m in self.meetings(g):
                end = meeting_end(m)
                if m.get("status") != "poll" and end and end >= since:
                    out += [(g, x) for x in ical.expand(m, since)]
        return sorted(out, key=lambda gm: gm[1].get("start") or "")


# ---------------------------------------------------------------- calendar tokens (local only)
def _tokens(repo: DataRepo) -> dict:
    return repo.read_json(".zaeme", TOKENS_FILE, default={}) or {}


def create_token(repo: DataRepo, member_id: str) -> str:
    """A new personal feed token for the member; an older one stops working."""
    with repo.locked():
        tokens = {h: m for h, m in _tokens(repo).items() if m != member_id}
        token = secrets.token_urlsafe(24)
        tokens[_token_hash(token)] = member_id
        repo.write_json(f".zaeme/{TOKENS_FILE}", tokens)
    return token


def remove_token(repo: DataRepo, member_id: str) -> bool:
    with repo.locked():
        tokens = _tokens(repo)
        kept = {h: m for h, m in tokens.items() if m != member_id}
        repo.write_json(f".zaeme/{TOKENS_FILE}", kept)
    return len(kept) != len(tokens)


def has_token(repo: DataRepo, member_id: str | None) -> bool:
    return bool(member_id) and member_id in _tokens(repo).values()


def member_for_token(repo: DataRepo, token: str) -> str | None:
    if not token:
        return None
    return _tokens(repo).get(_token_hash(token))
