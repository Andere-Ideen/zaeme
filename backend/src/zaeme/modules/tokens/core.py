"""API tokens: read-only access for other tools (a spreadsheet, a script, a website's member count).

A login with ``tokens.manage`` creates a named token with a scope (a subset of the *read*
permissions it has itself, ``SCOPES``) and an expiry date. The token is shown once; only its
SHA-256 hash is kept, locally in ``.zaeme/tokens.json`` (never committed: a hash in git would
outlive a revocation in every backup). ``Authorization: Bearer <token>`` then answers GET requests
of routes that need one of the scope's permissions, with the permissions of the scope that the
creator's login *still* has (``api/deps.py``). Anything else with a token is refused.

A token ends with what it was created under (``state()``): it is tied to the creator's password and
two-factor state (``binding()``: a new password, two-factor login switched on, off or reset end it),
it needs the creator's login to be active and to keep ``tokens.manage``, and a role change that
takes ``tokens.manage`` away or switches the login off ends it for good (``end_user()``), so it
does not come back with the role. Only working tokens count toward ``MAX_PER_LOGIN``.

Creating and revoking are events in the event log (``token-created``, ``token-revoked``; the
token's id and name, never the token), committed like any change. After restoring a backup on
another machine the tokens are gone and have to be created again, as with two-factor login.

``{id: {"name", "user", "scope": [...], "created": iso, "expires": date, "hash": sha256,
"bound": binding, "last_used": iso | None, "ended": iso (only once ended)}}``
"""

from __future__ import annotations

import datetime as dt
import hashlib
import secrets
import threading

from ...core.auth import Users, has_perm
from ...core.errors import UserError
from ...core.i18n import _
from ...core.repo import DataRepo
from ...core.totp import Totp

FILE = "tokens.json"
PREFIX = "zaeme_"
SCOPES = ("members.read", "finance.read")   # read permissions only
MAX_DAYS = 366
MAX_NAME = 60
MAX_PER_LOGIN = 20
TOUCH_EVERY = 60          # seconds: "last used" is written at most once a minute per token
EVENT_CREATED, EVENT_REVOKED = "token-created", "token-revoked"
MANAGE = "tokens.manage"
_lock = threading.Lock()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> dt.datetime:
    return dt.datetime.now().astimezone()


def expired(entry: dict, today: dt.date | None = None) -> bool:
    """A token works up to and including its expiry date."""
    try:
        return dt.date.fromisoformat(entry.get("expires", "")) < (today or dt.date.today())
    except ValueError:
        return True


def binding(user: dict, totp: Totp) -> str:
    """What a token is tied to: the creator's password and two-factor state at its creation."""
    raw = f"{Users.session_version(user)}|{totp.version(user.get('username', ''))}"
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def state(entry: dict, user: dict | None, totp: Totp, today: dt.date | None = None) -> str:
    """"active" (it works), "inactive" (the creator's login is off or deleted), "ended" (the password
    or two-factor login changed, or the login no longer has ``tokens.manage``) or "expired"."""
    if not user or not user.get("active"):
        return "inactive"
    if (entry.get("ended") or not has_perm(user.get("roles", []), MANAGE)
            or not secrets.compare_digest(entry.get("bound") or "", binding(user, totp))):
        return "ended"
    return "expired" if expired(entry, today) else "active"


def granted(entry: dict) -> set[str]:
    """The permissions a token may carry (before the creator's current role is applied)."""
    return set(entry.get("scope") or ()) & set(SCOPES)


def check_new(name: str, scope: list[str], expires: str, allowed: set[str]) -> tuple[str, list[str], str]:
    """A new token's name, scope and expiry, checked: ``allowed`` are the creator's own read permissions."""
    name = " ".join((name or "").split())
    if not name:
        raise UserError(_("Bitte einen Namen für das Token angeben."))
    if len(name) > MAX_NAME:
        raise UserError(_("Der Name ist zu lang (höchstens %(n)s Zeichen).", n=MAX_NAME))
    chosen = set(scope or ())
    if not chosen:
        raise UserError(_("Bitte mindestens eine Berechtigung für das Token wählen."))
    if not chosen <= set(SCOPES) or not chosen <= allowed:
        raise UserError(_("Ein Token kann nur Leserechte erhalten, die du selbst hast."))
    try:
        day = dt.date.fromisoformat((expires or "").strip())
    except ValueError:
        raise UserError(_("Ungültiges Ablaufdatum")) from None
    today = dt.date.today()
    if day <= today:
        raise UserError(_("Das Ablaufdatum muss in der Zukunft liegen."))
    if day > today + dt.timedelta(days=MAX_DAYS):
        raise UserError(_("Ein Token gilt höchstens %(n)s Tage.", n=MAX_DAYS))
    return name, sorted(chosen), day.isoformat()


class Tokens:
    def __init__(self, repo: DataRepo):
        self.repo = repo

    def _load(self) -> dict:
        return self.repo.read_json(".zaeme", FILE, default={}) or {}

    def _save(self, data: dict) -> None:
        # never readable by others (the temp file is created with 0600)
        self.repo.write_json(f".zaeme/{FILE}", data, mode=0o600)

    def all(self) -> list[dict]:
        """Every token (without its hash), newest first."""
        rows = [{k: v for k, v in e.items() if k != "hash"} | {"id": tid} for tid, e in self._load().items()]
        return sorted(rows, key=lambda e: e.get("created", ""), reverse=True)

    def get(self, token_id: str) -> dict | None:
        e = self._load().get(token_id or "")
        return {k: v for k, v in e.items() if k != "hash"} | {"id": token_id} if e else None

    def of(self, username: str) -> list[dict]:
        return [e for e in self.all() if e.get("user") == username]

    def new_id(self) -> str:
        data = self._load()
        while True:
            tid = "T" + secrets.token_hex(4)
            if tid not in data:
                return tid

    def check_room(self, username: str, working: int) -> None:
        """``working``: the login's tokens that still work (expired and ended ones don't count)."""
        if working >= MAX_PER_LOGIN:
            raise UserError(_("Höchstens %(n)s Tokens pro Login. Bitte zuerst ein altes widerrufen.", n=MAX_PER_LOGIN))

    def add(self, token_id: str, username: str, name: str, scope: list[str], expires: str,
            bound: str = "") -> tuple[str, dict]:
        """Store a new token (after its event is committed). Returns the token itself (shown once) and its entry.

        ``bound``: ``binding()`` of the creator now; without it the token never works."""
        secret = PREFIX + secrets.token_urlsafe(32)
        entry = {"name": name, "user": username, "scope": scope, "expires": expires,
                 "created": _now().isoformat(timespec="seconds"), "last_used": None, "hash": _hash(secret),
                 "bound": bound}
        with _lock:
            data = self._load()
            data[token_id] = entry
            self._save(data)
        return secret, self.get(token_id)

    def remove(self, token_id: str) -> None:
        with _lock:
            data = self._load()
            if data.pop(token_id, None) is not None:
                self._save(data)

    def forget_user(self, username: str) -> None:
        """A deleted login's tokens go with it."""
        with _lock:
            data = self._load()
            keep = {k: v for k, v in data.items() if v.get("user") != username}
            if keep != data:
                self._save(keep)

    def end_user(self, username: str) -> None:
        """End the login's tokens for good (it lost ``tokens.manage`` or was switched off); they stay listed."""
        stamp = _now().isoformat(timespec="seconds")
        with _lock:
            data = self._load()
            changed = False
            for e in data.values():
                if e.get("user") == username and not e.get("ended"):
                    e["ended"], changed = stamp, True
            if changed:
                self._save(data)

    def find(self, token: str) -> dict | None:
        """The entry of a token that is valid today (not expired, not revoked), or None."""
        if not token or not token.startswith(PREFIX) or len(token) > 200:
            return None
        h = _hash(token)
        found = None
        for tid, e in self._load().items():   # compare all, in constant time each
            if secrets.compare_digest(e.get("hash", ""), h):
                found = {k: v for k, v in e.items() if k != "hash"} | {"id": tid}
        return None if found is None or expired(found) else found

    def touch(self, token_id: str) -> None:
        """Note the last use (at most once a minute, so a polling tool doesn't rewrite the file each time)."""
        now = _now()
        with _lock:
            data = self._load()
            e = data.get(token_id)
            if e is None:
                return
            last = e.get("last_used")
            try:
                if last and (now - dt.datetime.fromisoformat(last)).total_seconds() < TOUCH_EVERY:
                    return
            except ValueError:
                pass
            e["last_used"] = now.isoformat(timespec="seconds")
            self._save(data)


def personal_data(tokens: Tokens, username: str) -> list[dict]:
    """The login's tokens for the personal data export (Art. 25 DSG): what they may read and when they were used."""
    return [{k: e.get(k) for k in ("id", "name", "scope", "created", "expires", "last_used", "ended")}
            for e in tokens.of(username)]
