"""The connection to a CalDAV / CardDAV server and the one-way sync to it (provider kind ``dav``).

Zäme is a plain client of a standard server (Nextcloud, Radicale, Baïkal, Stalwart, mailbox.org …):
one account, one URL (or one for CalDAV and one for CardDAV), discovered as in RFC 6764. Nothing
here knows a particular product. A hosting service sets up the server itself and hands Zäme the
same three values (``ZAEME_DAV__*`` or ``PUT /api/instance/dav``, docs/HOSTING.md).

Local files in ``.zaeme/`` (never committed, never in a backup bundle):

* ``dav.json`` (mode 0600): ``url``, ``carddav_url``, ``username``, ``enabled``, ``auto_create``,
  ``managed`` ("" or ``hosting``), ``mapping`` (per group: which address book and calendar) and
  ``password``, **encrypted** with a key derived from the instance's ``secret_key``
  (``core/secretbox.py``), plus ``password_set_at``. The password is never returned by the API and
  never written to ``settings.yaml``, git, the event log, a job or a log line.
* ``dav-check.json``: the last connection test (the worker job ``dav-check``): principal, home sets
  and the collections found.
* ``dav-sync.json``: what Zäme wrote, per collection: ``{uid: {href, etag, hash}}`` and the status
  of the last run. Zäme changes and deletes only what is listed there (or what carries one of its
  own UIDs at the address it would use), never anything else in a collection.

The sync is one-way: Zäme owns what it writes. A card or event changed on the server is
overwritten with Zäme's version on the next run; one deleted there is written again.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

from . import secretbox
from .davclient import Client, DavError, Options, Refused, _origin, check_url, normal, resource_name, uid_of
from .errors import UserError
from .i18n import _
from .repo import DataRepo

FILE = "dav.json"
CHECK = "dav-check.json"
TRACK = "dav-sync.json"
CHECK_JOB = "dav-check"
PURPOSE = "dav-password"
KINDS = ("addressbook", "calendar")
NEW = "new"                       # mapping value: create a collection for this group
TYPES = {"addressbook": (".vcf", "text/vcard"), "calendar": (".ics", "text/calendar")}
MAX_FIELD = 500


class DavSettingsError(UserError):
    pass


@dataclass
class Connection:
    url: str
    carddav_url: str
    username: str
    enabled: bool
    auto_create: bool
    managed: str                  # "" (set in the app), "env" (instance configuration), "hosting" (provisioning)
    password_set_at: str
    password: str | None          # None: not set, or it can't be opened (``problem``)
    problem: str                  # "", "missing" or "key" (the instance key changed: enter it again)

    @property
    def caldav(self) -> str:
        return self.url

    @property
    def carddav(self) -> str:
        return self.carddav_url or self.url

    @property
    def server(self) -> str:
        return urlsplit(self.url).hostname or ""

    def fingerprint(self) -> str:
        return f"{self.caldav}|{self.carddav}|{self.username}"


def options(config) -> Options:
    dc = getattr(config, "dav", None)
    if dc is None:
        return Options()
    return Options(allow_private=dc.allow_private, allow_http=dc.allow_http, timeout=dc.timeout, max_bytes=dc.max_bytes)


def _key(repo: DataRepo, config) -> str:
    return getattr(config, "secret_key", "") or repo.secret_key()


def _raw(repo: DataRepo) -> dict:
    return repo.read_json(".zaeme", FILE, default={}) or {}


def _write(repo: DataRepo, raw: dict) -> None:
    repo.write_json(f".zaeme/{FILE}", raw, mode=0o600)


def env_managed(config) -> bool:
    return bool(getattr(getattr(config, "dav", None), "url", ""))


def load(repo: DataRepo, config, decrypt: bool = True) -> Connection | None:
    """The connection: from the instance configuration (managed) or from ``.zaeme/dav.json``."""
    if env_managed(config):
        dc = config.dav
        return Connection(dc.url, dc.carddav_url, dc.username, True, dc.auto_create, "env", "",
                          dc.password or None, "" if dc.password else "missing")
    raw = _raw(repo)
    if not raw.get("url"):
        return None
    password, problem = None, "missing"
    if raw.get("password"):
        problem = ""
        if decrypt:
            try:
                password = secretbox.open(_key(repo, config), PURPOSE, raw["password"])
            except secretbox.KeyChanged:
                password, problem = None, "key"
    return Connection(raw["url"], raw.get("carddav_url", ""), raw.get("username", ""), bool(raw.get("enabled", True)),
                      bool(raw.get("auto_create", False)), raw.get("managed", ""), raw.get("password_set_at", ""),
                      password, problem)


def configured(repo: DataRepo | None, config) -> bool:
    """A connection is set and switched on (whether or not its password can be opened)."""
    if env_managed(config):
        return True
    if repo is None:
        return False
    c = load(repo, config, decrypt=False)
    return bool(c and c.enabled)


# ---------------------------------------------------------------- changing the connection
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _url(value: str, config, required: bool) -> str:
    value = (value or "").strip()
    if not value:
        if required:
            raise DavSettingsError(_("Bitte die Adresse des Servers angeben."))
        return ""
    if len(value) > MAX_FIELD or _CONTROL.search(value):
        raise DavSettingsError(_("Diese Adresse ist zu lang oder enthält ungültige Zeichen."))
    try:
        return check_url(value, options(config))
    except Refused as exc:
        raise DavSettingsError({
            "credentials": _("Benutzername und Passwort gehören nicht in die Adresse."),
            "http": _("Nur verschlüsselte Verbindungen (https://) sind erlaubt."),
            "private": _("Adressen im lokalen oder privaten Netz sind auf diesem Server gesperrt."),
        }.get(exc.code, _("Bitte eine Adresse mit https:// angeben."))) from None


def validate(config, url: str, carddav_url: str, username: str, password: str | None) -> tuple[str, str, str]:
    """Check what an administrator entered (no network: that is the worker's)."""
    url, carddav_url = _url(url, config, True), _url(carddav_url, config, False)
    username = (username or "").strip()
    if not username or len(username) > MAX_FIELD or _CONTROL.search(username):
        raise DavSettingsError(_("Bitte einen gültigen Benutzernamen angeben."))
    if password is not None and (len(password) > MAX_FIELD or _CONTROL.search(password)):
        raise DavSettingsError(_("Das Passwort ist zu lang oder enthält ungültige Zeichen."))
    return url, carddav_url, username


def save(repo: DataRepo, config, url: str, carddav_url: str, username: str, password: str | None,
         enabled: bool = True, auto_create: bool = False, managed: str = "") -> bool:
    """Store the connection (after ``validate``). ``password`` None or "" keeps the stored one, but
    only for the same server and user: credentials never go to a new address without being typed
    again. Returns True when the server or user changed (then the collections are chosen anew)."""
    url, carddav_url, username = validate(config, url, carddav_url, username, password or None)
    with repo.locked():
        raw = _raw(repo)
        same = (raw.get("url"), raw.get("carddav_url", ""), raw.get("username")) == (url, carddav_url, username)
        if password:
            raw["password"] = secretbox.seal(_key(repo, config), PURPOSE, password)
            raw["password_set_at"] = dt.datetime.now().isoformat(timespec="seconds")
        elif not same and raw.get("url"):
            raise DavSettingsError(_("Für einen anderen Server oder Benutzer bitte das Passwort neu eingeben."))
        elif not raw.get("password"):
            raise DavSettingsError(_("Bitte das Passwort eingeben."))
        else:
            try:
                secretbox.open(_key(repo, config), PURPOSE, raw["password"])
            except secretbox.KeyChanged:
                raise DavSettingsError(_("Das gespeicherte Passwort lässt sich nicht mehr lesen (der Schlüssel des Servers hat sich geändert). Bitte das Passwort neu eingeben.")) from None
        if not same:
            raw["mapping"] = {}
            for name in (CHECK, TRACK):
                (repo.local / name).unlink(missing_ok=True)
        raw.update(url=url, carddav_url=carddav_url, username=username, enabled=bool(enabled),
                   auto_create=bool(auto_create), managed=managed)
        _write(repo, raw)
    return not same


def remove(repo: DataRepo) -> bool:
    """Forget the connection, its test and what was synced (the server keeps its data)."""
    with repo.locked():
        existed = (repo.local / FILE).exists()
        for name in (FILE, CHECK, TRACK):
            (repo.local / name).unlink(missing_ok=True)
    return existed


# ---------------------------------------------------------------- collections per group
def mapping(repo: DataRepo) -> dict[str, dict[str, str]]:
    m = _raw(repo).get("mapping") or {}
    return {k: dict(m.get(k) or {}) for k in KINDS}


def target(repo: DataRepo, conn: Connection, kind: str, key: str) -> str:
    """Where a group's address book or calendar goes: a collection URL, ``new``, or "" (nowhere)."""
    chosen = mapping(repo)[kind].get(key)
    if chosen is not None and (chosen in ("", NEW) or _same_server(chosen, conn)):
        return chosen
    return NEW if conn.auto_create else ""          # not chosen yet, or chosen on a server no longer connected


def _same_server(url: str, conn: Connection) -> bool:
    """On the connected server: the client's origin, so ``:443`` and no port are the same."""
    try:
        return _origin(url) in {_origin(conn.caldav), _origin(conn.carddav)}
    except Refused:
        return False


def set_mapping(repo: DataRepo, config, choices: dict[str, dict[str, str]]) -> None:
    """``{"addressbook": {group key: value}, "calendar": {...}}``; a value is "", ``new`` or the URL
    of a collection of that kind the last connection test found or Zäme created."""
    found = {(c["kind"], normal(c["href"])): c["href"] for c in last_check(repo).get("collections") or []}
    found |= {(c.get("kind"), normal(h)): h for h, c in (tracked(repo).get("collections") or {}).items()}  # made by Zäme
    clean: dict[str, dict[str, str]] = {k: {} for k in KINDS}
    for kind in KINDS:
        seen: set[str] = set()            # one group per collection: two would delete each other's items
        for key, value in (choices.get(kind) or {}).items():
            value = (value or "").strip()
            if value in ("", NEW):        # ``new`` is a collection of the group's own (zaeme-<key>/)
                clean[kind][key] = value
            elif (kind, normal(value)) in found:
                if normal(value) in seen:
                    raise DavSettingsError(_("Zwei Gruppen können nicht in dieselbe Sammlung schreiben. "
                                             "Bitte für jede Gruppe eine eigene wählen."))
                seen.add(normal(value))
                clean[kind][key] = found[(kind, normal(value))]
            else:
                raise DavSettingsError(_("Diese Sammlung hat der Verbindungstest nicht gefunden. Bitte die Verbindung neu testen."))
    with repo.locked():
        raw = _raw(repo)
        if not raw.get("url") and not env_managed(config):   # a managed connection keeps its mapping here too
            raise DavSettingsError(_("Zuerst einen Server einrichten."))
        raw["mapping"] = clean
        _write(repo, raw)


def _remember(repo: DataRepo, kind: str, key: str, href: str) -> None:
    with repo.locked():
        raw = _raw(repo)
        raw.setdefault("mapping", {}).setdefault(kind, {})[key] = href
        _write(repo, raw)


# ---------------------------------------------------------------- the connection test (worker)
def last_check(repo: DataRepo) -> dict:
    return repo.read_json(".zaeme", CHECK, default={}) or {}


def client(conn: Connection, config, resolve=None) -> Client:
    kw = {"resolve": resolve} if resolve else {}
    return Client(conn.username, conn.password or "", [conn.caldav, conn.carddav], options(config), **kw)


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def password_problem(conn: Connection) -> str:
    if conn.problem == "key":
        return "Das gespeicherte Passwort lässt sich nicht mehr lesen; bitte neu eingeben."
    return "Kein Passwort gespeichert."


def run_check(repo: DataRepo, config, resolve=None) -> str:
    """Discovery for CalDAV and CardDAV; the result goes to ``.zaeme/dav-check.json``. Never raises
    for a server problem (a test is not retried; the page shows its result)."""
    conn = load(repo, config)
    result = {"at": _now(), "ok": False, "errors": [], "caldav": None, "carddav": None, "collections": [],
              "fingerprint": conn.fingerprint() if conn else ""}
    if conn is None:
        result["errors"].append("Keine Verbindung eingerichtet.")
    elif not conn.password:
        result["errors"].append(password_problem(conn))
    else:
        try:
            c = client(conn, config, resolve)
        except DavError as exc:
            result["errors"].append(str(exc))
        else:
            for kind, url, label in (("caldav", conn.caldav, "CalDAV"), ("carddav", conn.carddav, "CardDAV")):
                try:
                    found = c.discover(url, kind)
                except DavError as exc:
                    result["errors"].append(f"{label}: {exc}")
                    continue
                result[kind] = {"principal": found["principal"], "home": found["home"]}
                result["collections"] += found["collections"]
            result["ok"] = bool(result["caldav"] or result["carddav"])
    repo.write_json(f".zaeme/{CHECK}", result)
    if result["ok"]:
        n = len(result["collections"])
        return f"Verbindung in Ordnung, {n} Sammlungen gefunden" + (f" ({'; '.join(result['errors'])})" if result["errors"] else "")
    return "Verbindung fehlgeschlagen: " + "; ".join(result["errors"])


# ---------------------------------------------------------------- sync
def tracked(repo: DataRepo) -> dict:
    return repo.read_json(".zaeme", TRACK, default={}) or {}


def _save_track(repo: DataRepo, track: dict) -> None:
    repo.write_json(f".zaeme/{TRACK}", track)


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _safe_key(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", key).strip("_") or "gruppe"


class DavProvider:
    """Writes each group's address book (one vCard per member) and calendar (one event per
    meeting, assembly, event) into the collections chosen for it, creating them when asked."""

    kind = "dav"

    def __init__(self, repo: DataRepo, config, resolve=None):
        self.repo, self.config, self.resolve = repo, config, resolve
        self.conn = load(repo, config)

    @property
    def target(self) -> str:
        return self.conn.fingerprint() if self.conn else ""

    def status(self) -> dict[str, str]:
        return {"url": self.conn.url if self.conn else ""}

    def _plan(self, state: dict) -> list[tuple[str, str, str, dict[str, str]]]:
        """(kind, group key, name, {uid: text}) of every address book and calendar of the state."""
        plan = []
        for book in state.get("address_books", []):
            plan.append(("addressbook", book["key"], book.get("name") or book["key"],
                         {c["uid"]: c["vcf"] for c in book.get("cards", [])}))
        for cal in state.get("calendars", []):
            plan.append(("calendar", cal["key"], cal.get("name") or cal["key"],
                         {e["uid"]: e["ics"] for e in cal.get("events", [])}))
        return plan

    def _homes(self, c: Client) -> dict[str, str]:
        check = last_check(self.repo)
        homes = {}
        if check.get("fingerprint") == self.conn.fingerprint():
            homes = {"calendar": (check.get("caldav") or {}).get("home"), "addressbook": (check.get("carddav") or {}).get("home")}
        for kind, dav, url in (("calendar", "caldav", self.conn.caldav), ("addressbook", "carddav", self.conn.carddav)):
            if not homes.get(kind):
                homes[kind] = c.discover(url, dav)["home"]
        return {k: v if v.endswith("/") else v + "/" for k, v in homes.items()}

    def sync(self, state: dict) -> str:
        from .provider import ProviderError

        conn = self.conn
        if conn is None or not conn.enabled:
            raise ProviderError("Kein Kalender- und Adressbuch-Server eingerichtet.")
        if not conn.password:
            raise ProviderError(password_problem(conn))
        c = client(conn, self.config, self.resolve)
        track = tracked(self.repo)
        cols = track.setdefault("collections", {})
        homes: dict[str, str] | None = None
        errors, wanted, totals = [], set(), {"created": 0, "updated": 0, "deleted": 0, "conflicts": 0}
        for kind, key, name, items in self._plan(state):
            where = target(self.repo, conn, kind, key)
            if not where:
                continue
            col = None
            try:
                created = False
                if where == NEW:
                    homes = homes or self._homes(c)
                    where = urljoin(homes[kind], f"zaeme-{_safe_key(key)}/")
                    c.make_collection(where, kind, name)
                    _remember(self.repo, kind, key, where)
                    created = True
                if normal(where) in wanted:   # two groups on one collection (old or by hand): first wins
                    errors.append(f"{name}: Diese Sammlung ist schon einer anderen Gruppe zugeordnet.")
                    continue
                wanted.add(normal(where))
                col = next((v for h, v in cols.items() if normal(h) == normal(where)), None)
                if col is None:
                    col = cols.setdefault(where, {"kind": kind, "key": key, "created": created, "items": {}})
                col.update(kind=kind, key=key)
                counts, problems = self._sync_collection(c, where, kind, items, col["items"])
                for k in totals:
                    totals[k] += counts.get(k, 0)
                col["status"] = {"at": _now(), "ok": not problems, "count": len(items),
                                 "conflicts": counts.get("conflicts", 0), "error": "; ".join(problems)[:1000]}
                if problems:
                    errors.append(f"{name}: {'; '.join(problems)}")
            except DavError as exc:
                errors.append(f"{name}: {exc}")
                if col is not None:
                    col["status"] = {"at": _now(), "ok": False, "count": len(items), "conflicts": 0, "error": str(exc)[:1000]}
            finally:
                _save_track(self.repo, track)
        # collections no longer chosen: remove what Zäme wrote there (former mapping)
        for href in [h for h in cols if normal(h) not in wanted]:
            try:
                counts, problems = self._sync_collection(c, href, cols[href].get("kind", "addressbook"), {},
                                                         cols[href].get("items", {}))
                totals["deleted"] += counts.get("deleted", 0)
                if problems:
                    errors.append("; ".join(problems))
                elif not cols[href].get("items"):
                    del cols[href]
            except Refused:
                del cols[href]            # on another server now: nothing Zäme may still do there
            except DavError as exc:
                errors.append(str(exc))
            finally:
                _save_track(self.repo, track)
        summary = (f"{len(wanted)} Sammlungen: {totals['created']} neu, {totals['updated']} geändert, "
                   f"{totals['deleted']} gelöscht" + (f", {totals['conflicts']} Konflikte" if totals["conflicts"] else ""))
        if errors:
            raise ProviderError(f"{summary}; Fehler: " + " | ".join(errors)[:1500])
        return summary

    def _sync_collection(self, c: Client, href: str, kind: str, items: dict[str, str],
                         done: dict[str, dict]) -> tuple[dict[str, int], list[str]]:
        """Make one collection hold exactly ``items`` of Zäme's (``done``: what Zäme wrote there)."""
        ext, ctype = TYPES[kind]
        base = href if href.endswith("/") else href + "/"
        server = c.etags(base)
        counts = {"created": 0, "updated": 0, "deleted": 0, "conflicts": 0, "unchanged": 0}
        problems: list[str] = []
        for uid, text in items.items():
            h = _hash(text)
            known = done.get(uid)
            url = known["href"] if known else urljoin(base, resource_name(uid, ext))
            now_etag = server.get(normal(url))
            if known and now_etag and now_etag == known.get("etag") and known.get("hash") == h:
                counts["unchanged"] += 1
                continue
            if now_etag is not None and known is None:
                now_etag = self._adopt(c, url, uid)
                if now_etag is None:
                    counts["conflicts"] += 1
                    problems.append(f"{url.rsplit('/', 1)[-1]} gehört nicht Zäme und bleibt unverändert")
                    continue
            r = c.put(url, text, ctype, now_etag)
            if r.status == 412:               # changed (or created) on the server in between: Zäme's version wins
                fresh = c.etag_of(url)
                if fresh is None:
                    r = c.put(url, text, ctype)
                elif known or self._adopt(c, url, uid):
                    r = c.put(url, text, ctype, fresh)
            if r.status == 412:
                counts["conflicts"] += 1
                problems.append(f"{url.rsplit('/', 1)[-1]}: auf dem Server gleichzeitig geändert, nächster Versuch später")
                continue
            if r.status not in (200, 201, 204):
                problems.append(f"PUT {url.rsplit('/', 1)[-1]}: Antwort {r.status}")
                continue
            done[uid] = {"href": url, "etag": r.etag or c.etag_of(url) or "", "hash": h}
            counts["created" if now_etag is None and known is None else "updated"] += 1
        for uid in [u for u in done if u not in items]:
            url = done[uid]["href"]
            now_etag = server.get(normal(url))
            if now_etag is None:
                del done[uid]                 # already gone
                continue
            r = c.delete(url, now_etag)
            gone = r.status in (200, 204, 404)
            if r.status == 412:               # changed on the server: still Zäme's, so it goes
                fresh = c.etag_of(url)
                gone = fresh is None or c.delete(url, fresh).status in (200, 204, 404)
            if gone:
                del done[uid]
                counts["deleted"] += 1
            else:
                problems.append(f"DELETE {url.rsplit('/', 1)[-1]}: Antwort {r.status}")
        return counts, problems

    def _adopt(self, c: Client, url: str, uid: str) -> str | None:
        """A resource at Zäme's address that Zäme has no record of (the local record was lost):
        its ETag if it holds Zäme's UID, else None (somebody else's: never touched)."""
        r = c.get(url)
        if r.status == 200 and uid_of(r.body.decode("utf-8", "replace")) == uid:
            return r.etag or c.etag_of(url)
        return None
