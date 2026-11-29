"""Logins, roles and permissions.

Roles are additive. Every login is linked to a member record; a login with
only the ``member`` role can see and edit nothing but its own data.
Passwords are stored as salted scrypt hashes (hashlib, format
``scrypt:N:r:p$salt$hex`` - compatible with werkzeug's hashes). Invitation / reset
links are random tokens of which only a SHA-256 hash is stored.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import secrets
import threading
import time


SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 15, 8, 1


def _scrypt(password: str, salt: str, n: int, r: int, p: int) -> str:
    return hashlib.scrypt(password.encode(), salt=salt.encode(), n=n, r=r, p=p,
                          maxmem=132 * n * r * p, dklen=64).hex()


def generate_password_hash(password: str) -> str:
    salt = secrets.token_urlsafe(12)
    return f"scrypt:{SCRYPT_N}:{SCRYPT_R}:{SCRYPT_P}${salt}${_scrypt(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P)}"


def check_password_hash(stored: str, password: str) -> bool:
    try:
        method, salt, digest = stored.split("$", 2)
        name, n, r, p = method.split(":")
        if name != "scrypt":
            return False
        return secrets.compare_digest(_scrypt(password, salt, int(n), int(r), int(p)), digest)
    except (ValueError, TypeError):
        return False

from .errors import UserError
from .i18n import N_, _
from .repo import DataRepo

ROLES = {
    "member": N_("Mitglied"),
    "board": N_("Vorstand"),
    "treasurer": N_("Kassier/in"),
    "auditor": N_("Revisor/in"),
    "admin": N_("Administrator/in"),
}

# core's own permissions; the optional modules add theirs (``Module.permissions``): the registry
# (``core/modules.py``) fills them into PERMISSIONS and PERMISSION_LABELS while they are loaded
PERMISSIONS = {
    "members.read": {"board", "treasurer", "admin"},
    "members.write": {"board", "admin"},
    "finance.read": {"board", "treasurer", "auditor", "admin"},
    "finance.write": {"treasurer", "admin"},
    "users.manage": {"admin"},
    "settings.manage": {"admin"},
    "repo.manage": {"admin", "treasurer"},
}

PERMISSION_LABELS = {
    "members.read": N_("Mitgliederliste sehen"),
    "members.write": N_("Mitglieder erfassen und bearbeiten"),
    "finance.read": N_("Buchhaltung und Berichte einsehen"),
    "finance.write": N_("Buchen, Rechnungen stellen"),
    "users.manage": N_("Logins und Rollen verwalten"),
    "settings.manage": N_("Vereinseinstellungen ändern"),
    "repo.manage": N_("Datensicherung / git-Synchronisation"),
}

CORE_PERMISSIONS = frozenset(PERMISSIONS)

MIN_PASSWORD = 10
MAX_PASSWORD = 1024   # longer input is only good for burning CPU in the hash
INVITE_DAYS = 14
RESET_HOURS = 2      # a self-service reset link ("forgot password") is short-lived


class AuthError(UserError):
    pass


def has_perm(roles: list[str] | set[str], perm: str) -> bool:
    return bool(set(roles) & PERMISSIONS.get(perm, set()))


def check_password_policy(pw: str) -> None:
    if len(pw or "") < MIN_PASSWORD:
        raise AuthError(_("Das Passwort muss mindestens %(n)s Zeichen lang sein", n=MIN_PASSWORD))
    if len(pw) > MAX_PASSWORD:
        raise AuthError(_("Das Passwort darf höchstens %(n)s Zeichen lang sein", n=MAX_PASSWORD))
    if pw.lower() == pw and pw.isalpha():
        raise AuthError(_("Bitte ein weniger einfaches Passwort wählen (z.B. mit Ziffern oder Grossbuchstaben)"))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Users:
    FILE = "access/users.yaml"

    def __init__(self, repo: DataRepo):
        self.repo = repo

    def _load(self) -> dict:
        return self.repo.read_data(self.FILE, default={}) or {}

    def _save(self, users: dict) -> None:
        self.repo.write_data(self.FILE, users)

    def all(self) -> dict:
        return self._load()

    def get(self, username: str) -> dict | None:
        u = self._load().get(username or "")
        return dict(u, username=username) if u else None

    def for_member(self, member_id: str) -> dict | None:
        return next((dict(u, username=n) for n, u in self._load().items()
                     if u.get("member_id") == member_id), None)

    def create(self, username: str, member_id: str, roles: list[str] | None = None,
               password: str | None = None) -> str | None:
        """Create a login. Returns an invitation token unless a password is given."""
        username = (username or "").strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,39}", username):
            raise AuthError(_("Benutzername: 2-40 Zeichen, nur a-z, 0-9, Punkt, Bindestrich, Unterstrich"))
        users = self._load()
        if username in users:
            raise AuthError(_("Benutzername ist bereits vergeben"))
        if any(u.get("member_id") == member_id for u in users.values()):
            raise AuthError(_("Dieses Mitglied hat bereits ein Login"))
        roles = sorted({"member", *(roles or [])} & set(ROLES))
        entry = {"member_id": member_id, "roles": roles, "active": True,
                 "created": dt.datetime.now().isoformat(timespec="seconds"), "password_hash": None}
        token = None
        if password:
            check_password_policy(password)
            entry["password_hash"] = generate_password_hash(password)
        else:
            token = secrets.token_urlsafe(24)
            entry["invite"] = self._invite(token)
        users[username] = entry
        self._save(users)
        return token

    def _invite(self, token: str, valid: dt.timedelta | None = None) -> dict:
        expires = dt.datetime.now() + (valid or dt.timedelta(days=INVITE_DAYS))
        return {"hash": _token_hash(token), "expires": expires.isoformat(timespec="seconds")}

    def new_invite(self, username: str, valid: dt.timedelta | None = None) -> str:
        """A new link to set the password (replaces an older one). The password itself stays valid."""
        users = self._load()
        if username not in users:
            raise AuthError(_("Login nicht gefunden"))
        token = secrets.token_urlsafe(24)
        users[username]["invite"] = self._invite(token, valid)
        self._save(users)
        return token

    def new_reset(self, username: str, valid: dt.timedelta) -> str:
        """A link the member asked for (forgotten password). Kept apart from ``invite``, so an
        anonymous request never replaces the board's invitation link; either one sets the password."""
        users = self._load()
        if username not in users:
            raise AuthError(_("Login nicht gefunden"))
        token = secrets.token_urlsafe(24)
        users[username]["reset"] = self._invite(token, valid)
        self._save(users)
        return token

    def find_invite(self, token: str) -> str | None:
        h = _token_hash(token or "")
        for name, u in self._load().items():
            for inv in (u.get("invite") or {}, u.get("reset") or {}):
                if inv.get("hash") and secrets.compare_digest(inv["hash"], h):
                    if dt.datetime.fromisoformat(inv["expires"]) >= dt.datetime.now() and u.get("active"):
                        return name
        return None

    def redeem_invite(self, token: str, password: str) -> str:
        name = self.find_invite(token)
        if not name:
            raise AuthError(_("Der Link ist ungültig oder abgelaufen"))
        check_password_policy(password)
        users = self._load()
        users[name]["password_hash"] = generate_password_hash(password)
        users[name].pop("invite", None)
        users[name].pop("reset", None)   # the password is set: no other link works any more
        self._save(users)
        return name

    def end_links(self, username: str) -> bool:
        """End the login's open invitation and reset links without setting a password; True when
        there was one."""
        users = self._load()
        u = users.get(username)
        if not u or not (u.get("invite") or u.get("reset")):
            return False
        u.pop("invite", None)
        u.pop("reset", None)
        self._save(users)
        return True

    def set_password(self, username: str, old: str | None, new: str) -> None:
        users = self._load()
        u = users.get(username)
        if not u:
            raise AuthError(_("Login nicht gefunden"))
        if old is not None and not (u.get("password_hash") and check_password_hash(u["password_hash"], old)):
            raise AuthError(_("Das bisherige Passwort ist falsch"))
        check_password_policy(new)
        u["password_hash"] = generate_password_hash(new)
        # an outstanding invitation or reset link would set the password again: it ends here, as
        # when a link is used (someone who read the mail must not undo the change)
        u.pop("invite", None)
        u.pop("reset", None)
        self._save(users)

    def set_roles(self, username: str, roles: list[str], active: bool = True) -> None:
        users = self._load()
        if username not in users:
            raise AuthError(_("Login nicht gefunden"))
        new_roles = sorted({"member", *roles} & set(ROLES))
        if "admin" in users[username]["roles"] and ("admin" not in new_roles or not active):
            admins = [n for n, u in users.items() if "admin" in u.get("roles", []) and u.get("active")]
            if admins == [username]:
                raise AuthError(_("Der letzte aktive Administrator kann nicht entfernt werden"))
        users[username]["roles"] = new_roles
        users[username]["active"] = bool(active)
        self._save(users)

    def delete(self, username: str) -> None:
        users = self._load()
        if username in users:
            self.set_roles(username, [], active=False)  # runs last-admin check
            users = self._load()
            del users[username]
            self._save(users)

    def verify(self, username: str, password: str) -> bool:
        u = self._load().get(username or "")
        if len(password or "") > MAX_PASSWORD:
            return False
        if not u or not u.get("active") or not u.get("password_hash"):
            check_password_hash(_DUMMY_HASH, password or "")  # constant-ish timing
            return False
        return check_password_hash(u["password_hash"], password or "")

    @staticmethod
    def session_version(user: dict) -> str:
        return hashlib.sha256((user.get("password_hash") or "-").encode()).hexdigest()[:16]


_DUMMY_HASH = generate_password_hash("dummy-password-for-timing")


class RateLimiter:
    """In-memory login throttling: max `limit` failures per key within `window` seconds.

    Thread-safe (the API handlers run in a thread pool) and bounded: expired keys are dropped, and
    at most ``max_keys`` keys are kept, so rotating user names or addresses can't fill the memory.
    """

    def __init__(self, limit: int = 8, window: int = 900, max_keys: int = 10_000):
        self.limit, self.window, self.max_keys = limit, window, max_keys
        self.failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        return [t for t in self.failures.get(key, ()) if now - t < self.window]

    def blocked(self, key: str) -> bool:
        with self._lock:
            hits = self._recent(key, time.time())
            if hits:
                self.failures[key] = hits
            else:
                self.failures.pop(key, None)
            return len(hits) >= self.limit

    def fail(self, key: str) -> None:
        with self._lock:
            now = time.time()
            if key not in self.failures and len(self.failures) >= self.max_keys:
                for k in [k for k in self.failures if not self._recent(k, now)]:
                    del self.failures[k]
                while len(self.failures) >= self.max_keys:  # still full: forget the oldest key
                    del self.failures[next(iter(self.failures))]
            self.failures[key] = self._recent(key, now) + [now]

    def reset(self, key: str) -> None:
        with self._lock:
            self.failures.pop(key, None)


# the registry adds the modules' permissions to PERMISSIONS when it loads (``modules.activate()``)
from . import modules as _modules  # noqa: E402,F401
