"""Address books per group (vCard 4.0), generated one-way from the member files, and the desired
state for the provider (``core/provider.py``).

Who sees whom (DSG):

* The board (``members.read``) sees every current member of a group with name, e-mail, phone and
  address, and has the address book of all current members (``DIRECTORY``). This is the default
  and needs nothing from the member: the board needs it to run the association.
* Other members of a group see only the members who chose to share their contact data, and only the
  fields they chose. The member's choice is ``address_book`` in their member file, changed by the
  member alone (never by the board)::

      "address_book": {"visibility": "groups", "fields": ["email", "phone"]}

  ``board`` (default): nobody else; ``groups``: the hand-made groups and the board group the member
  belongs to; ``members``: also the automatic groups (all members, categories).

Former members disappear from every address book at once; git keeps their record for the retention
period. Address books are read-only: corrections go through Zäme, so each is a commit.
"""

from __future__ import annotations

import datetime as dt
import uuid

from ...core import modules, provider
from ...core.auth import has_perm
from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.members import Members, full_name
from ...core.repo import DataRepo
from ..groups import core as G
from ..groups import ical
from . import vcard

KEY = "address_book"                  # in the member file
VISIBILITY = {
    "board": N_("Nur der Vorstand"),
    "groups": N_("Meine Gruppen"),
    "members": N_("Alle Mitglieder"),
}
FIELDS = {"email": N_("E-Mail"), "phone": N_("Telefon"), "address": N_("Adresse")}
DEFAULT_FIELDS = ["email", "phone"]
DIRECTORY = "auto-directory"           # every current member, for the board
DIRECTORY_NAME = N_("Alle Mitglieder (Vorstand)")
READ_ALL = "members.read"
MEDIA_TYPE = "text/vcard"

_roots: dict[str, str] = {}


class AddressBookError(UserError):
    pass


def setting(member: dict | None) -> dict:
    """The member's choice, with the defaults filled in."""
    raw = (member or {}).get(KEY)
    raw = raw if isinstance(raw, dict) else {}
    visibility = raw.get("visibility") if raw.get("visibility") in VISIBILITY else "board"
    chosen = raw.get("fields") if isinstance(raw.get("fields"), list) else DEFAULT_FIELDS
    return {"visibility": visibility, "fields": [f for f in FIELDS if f in chosen]}


def check(visibility: str, fields: list[str]) -> dict:
    if visibility not in VISIBILITY:
        raise AddressBookError(_("Unbekannte Sichtbarkeit: %(value)s", value=visibility))
    unknown = [f for f in fields if f not in FIELDS]
    if unknown:
        raise AddressBookError(_("Unbekanntes Feld: %(value)s", value=", ".join(unknown)))
    chosen = [f for f in FIELDS if f in fields]
    if visibility != "board" and not chosen:
        raise AddressBookError(_("Bitte mindestens ein Feld wählen, das deine Gruppen sehen dürfen."))
    return {"visibility": visibility, "fields": chosen}


def save(members: Members, member_id: str, visibility: str, fields: list[str]) -> tuple[dict, bool]:
    """Store the member's choice (inside ``repo.write``). Returns (member, changed)."""
    m = members.get(member_id)
    if not m:
        raise AddressBookError(_("Mitglied nicht gefunden"))
    new = check(visibility, fields)
    if m.get(KEY) == new:
        return m, False
    m[KEY] = new
    m["updated"] = dt.datetime.now().isoformat(timespec="seconds")
    members.repo.write_data(f"members/{member_id}.yaml", m)
    return m, True


def shared_fields(member: dict, group: G.Group) -> list[str] | None:
    """The fields the member shows the other members of ``group``, or None (not in its book)."""
    s = setting(member)
    if s["visibility"] == "members" or (s["visibility"] == "groups" and (not group.auto or group.key == G.AUTO_BOARD)):
        return s["fields"]
    return None


def _root(repo: DataRepo) -> str:
    """The first commit of the data repository: stable for its whole life (also in a clone), so the
    cards keep their UID when the association is renamed or moves to another server."""
    key = str(repo.path)
    if key not in _roots:
        roots = repo.git("rev-list", "--max-parents=0", "HEAD", check=False).split()
        if not roots:                  # no commit yet: do not remember a stand-in
            return key
        _roots[key] = sorted(roots)[0]
    return _roots[key]


class Books:
    """The address books of one data directory. Cheap to create; create one per request."""

    def __init__(self, repo: DataRepo, groups: G.Groups):
        self.repo, self.groups = repo, groups

    def uid(self, member_id: str) -> str:
        return f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, f'zaeme:{_root(self.repo)}:{member_id}')}"

    def card(self, m: dict, fields) -> str:
        fields = set(fields)
        address = "address" in fields
        street = f"{m.get('street', '')} {m.get('house_no', '')}".strip() if address else ""
        return vcard.card(self.uid(m["id"]), m.get("first_name", ""), m.get("last_name", ""),
                          email=m.get("email", "") if "email" in fields else "",
                          phone=m.get("phone", "") if "phone" in fields else "",
                          street=street, postcode=m.get("postcode", "") if address else "",
                          city=m.get("city", "") if address else "", country=m.get("country", "") if address else "",
                          org=self.repo.settings.get("name", ""))

    def entries(self, group: G.Group, full: bool) -> list[tuple[dict, list[str]]]:
        """(member, fields) of the group's address book: everyone with all fields for the board
        (``full``), else those who share with this group, with their fields."""
        out = []
        for i in self.groups.member_ids(group):
            m = self.groups.current[i]
            fields = list(FIELDS) if full else shared_fields(m, group)
            if fields is not None:
                out.append((m, fields))
        return out

    def group_vcf(self, group: G.Group, full: bool) -> str:
        return "".join(self.card(m, f) for m, f in self.entries(group, full))

    def directory(self) -> list[tuple[dict, list[str]]]:
        return [(m, list(FIELDS)) for m in self.groups.current.values()]

    def directory_vcf(self) -> str:
        return "".join(self.card(m, f) for m, f in self.directory())

    # ------------------------------------------------------------ desired state for the provider
    def state(self, config) -> dict:
        """Everything the provider should make true (``core/provider.py``, ``FORMAT`` 1). Members
        appear with e-mail only where an account or a list address needs them."""
        gs = self.groups
        logins = {}
        for name, u in sorted(gs.users.all().items()):
            mid = u.get("member_id")
            if u.get("active") and mid in gs.current and mid not in logins:
                logins[mid] = (name, u.get("roles") or [])
        accounts = [i for i in gs.current if i in logins]
        needed = set(accounts)
        groups, books, cals = [], [], []
        calendars = Calendars(self.repo, gs, config)
        for g in gs.all():
            ids = gs.member_ids(g)
            list_members = [m["id"] for m in gs.mail_recipients(g)] if g.list_address else []
            needed.update(list_members)
            groups.append({"key": g.key, "name": g.label, "automatic": g.auto, "members": ids,
                           "leaders": gs.leader_ids(g), "list_address": g.list_address or None,
                           "list_members": list_members})
            readers = [i for i in ids if i in logins]
            books.append(self._book(g.key, g.label, readers, self.entries(g, full=False)))
            events = calendars.events(g)
            cals.append({"key": g.key, "name": g.label, "readers": readers, "count": len(events),
                         "ics": ical.calendar([lines for __, lines in events], g.label),
                         "events": [{"uid": uid, "ics": ical.calendar([lines], method=None)} for uid, lines in events]})
        board = [i for i in accounts if has_perm(logins[i][1], READ_ALL)]
        books.append(self._book(DIRECTORY, _(DIRECTORY_NAME), board, self.directory()))
        return {
            "format": provider.FORMAT,
            "association": {"name": self.repo.settings.get("name", ""), "domain": provider.domain(config)},
            "members": [{"id": i, "name": full_name(gs.current[i]), "email": gs.current[i].get("email", "")}
                        for i in gs.current if i in needed],
            "accounts": [{"member_id": i, "login": logins[i][0]} for i in accounts],
            "groups": groups,
            "address_books": books,
            "calendars": cals,
        }

    def _book(self, key: str, name: str, readers: list[str], entries: list[tuple[dict, list[str]]]) -> dict:
        cards = [{"uid": self.uid(m["id"]), "vcf": self.card(m, f)} for m, f in entries]
        return {"key": key, "name": name, "readers": readers, "count": len(cards),
                "vcf": "".join(c["vcf"] for c in cards), "cards": cards}


class Calendars:
    """The events of each group's calendar on a CalDAV server (one-way, like the address books):
    the group's meetings (a series as one event with RRULE, polls left out) from ``DAYS`` ago on;
    the calendar of all members also has the general assemblies the members were invited to
    (module ``assembly``) and the public events (module ``events``). ``DTSTAMP`` is fixed, so an
    event only changes when its content does (``SEQUENCE`` counts the changes)."""

    DAYS = 365
    STAMP = dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc)

    def __init__(self, repo: DataRepo, groups: G.Groups, config):
        self.repo, self.groups, self.config = repo, groups, config
        self.base_url = (getattr(config, "base_url", "") or "").rstrip("/")
        self.on = modules.enabled(repo.settings, config)
        self.since = ical.now_local() - dt.timedelta(days=self.DAYS)

    def _link(self, path: str) -> str:
        return f"{self.base_url}{path}" if self.base_url else ""

    def _event(self, meeting: dict, key: str, name: str, path: str) -> tuple[str, list[str]]:
        lines = ical.event(meeting, key, name, self.base_url, self._link(path), stamp=self.STAMP)
        return next(x[4:] for x in lines if x.startswith("UID:")), lines

    def events(self, group: G.Group) -> list[tuple[str, list[str]]]:
        """(UID, VEVENT content lines) of the group's calendar."""
        out = []
        for m in self.groups.meetings(group):
            end = G.meeting_end(m)
            if m.get("status") != "poll" and m.get("start") and end and end >= self.since:
                out.append(self._event(m, group.key, group.label, f"/groups/{group.key}/meetings/{m['id']}"))
        if group.key == G.AUTO_MEMBERS:
            since = self.since.strftime(ical.LOCAL_FORMAT)
            if "assembly" in self.on:
                from ..assembly import core as assembly
                out += [self._event(assembly.ical_meeting(a), "assembly", self.repo.settings.get("name", ""),
                                    f"/assembly/{a['id']}") for a in assembly.feed(self.repo) if a["start"] >= since]
            if "events" in self.on:
                from ..events import core as public_events
                out += [self._event(public_events.as_meeting(ev), "event", "", f"/events/{ev['id']}")
                        for ev in public_events.records(self.repo) if ev.get("start") and ev["start"] >= since]
        return out
