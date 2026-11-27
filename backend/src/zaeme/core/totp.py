"""Two-factor login with time-based one-time codes (TOTP, RFC 6238), offered to every login.

Works with any authenticator app (Aegis, FreeOTP, Google/Microsoft Authenticator, 1Password …).
Local only (``.zaeme/totp.json``), never committed: a secret in git would let anyone with a copy
of the backup produce codes. After restoring a backup on another machine, people sign in with
their password alone and can set up the second factor again.

``{username: {"secret": base32, "since": iso, "last_step": int, "recovery": [sha256, …]}}``,
plus ``{username: {"pending": base32}}`` while the setup is not confirmed yet, and
``{username: {"off": random}}`` once switched off or reset (``version()``).
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import io
import secrets
import struct
import threading
import time
from urllib.parse import quote

from .repo import DataRepo

FILE = "totp.json"
DIGITS = 6
PERIOD = 30
WINDOW = 1              # also accept the code before and after (clocks of phones drift a little)
RECOVERY_CODES = 8
_lock = threading.Lock()


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(secret: str, step: int) -> str:
    key = base64.b32decode(secret)
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10 ** DIGITS).zfill(DIGITS)


def matching_step(secret: str, code: str, now: float | None = None) -> int | None:
    """The time step the code belongs to, or None."""
    code = "".join(ch for ch in str(code or "") if ch.isdigit())
    if len(code) != DIGITS:
        return None
    step = int((time.time() if now is None else now) // PERIOD)
    for s in range(step - WINDOW, step + WINDOW + 1):
        if hmac.compare_digest(code_at(secret, s), code):
            return s
    return None


def uri(secret: str, username: str, issuer: str) -> str:
    """The ``otpauth://`` link that authenticator apps read from the QR code."""
    label = quote(f"{issuer}:{username}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&digits={DIGITS}&period={PERIOD}"


def qr_svg(text: str) -> str:
    import qrcode
    import qrcode.image.svg

    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode()


def _hash(code: str) -> str:
    return hashlib.sha256(code.replace("-", "").strip().lower().encode()).hexdigest()


class Totp:
    def __init__(self, repo: DataRepo):
        self.repo = repo

    def _load(self) -> dict:
        return self.repo.read_json(".zaeme", FILE, default={}) or {}

    def _save(self, data: dict) -> None:
        # never readable by others, not even for a moment (the temp file is created with 0600)
        self.repo.write_json(f".zaeme/{FILE}", data, mode=0o600)

    def enabled(self, username: str) -> bool:
        return bool(self._load().get(username, {}).get("secret"))

    def version(self, username: str) -> str:
        """Changes whenever two-factor login is switched on, off or reset, and never comes back to
        an earlier value (API tokens are tied to it)."""
        entry = self._load().get(username, {})
        key = entry.get("secret") or entry.get("off")
        return hashlib.sha256(key.encode()).hexdigest()[:16] if key else "-"

    def users(self) -> set[str]:
        return {u for u, e in self._load().items() if e.get("secret")}

    def start(self, username: str) -> str:
        """A new secret to scan; it only counts after ``confirm`` with a valid code."""
        with _lock:
            data = self._load()
            secret = new_secret()
            data.setdefault(username, {})["pending"] = secret
            self._save(data)
        return secret

    def check_pending(self, username: str, code: str) -> tuple[str, int] | None:
        """``(secret, step)`` if the code matches the secret being set up; changes nothing."""
        secret = self._load().get(username, {}).get("pending")
        step = matching_step(secret, code) if secret else None
        return None if step is None else (secret, step)

    def confirm(self, username: str, code: str) -> list[str] | None:
        """Switch on with the first code from the app. Returns the recovery codes (shown once)."""
        checked = self.check_pending(username, code)
        return self.enable(username, *checked) if checked else None

    def enable(self, username: str, secret: str, step: int) -> list[str] | None:
        """Switch on with a secret checked by ``check_pending`` (None: set up anew in between)."""
        with _lock:
            data = self._load()
            if data.get(username, {}).get("pending") != secret:
                return None
            codes = [f"{secrets.token_hex(3)}-{secrets.token_hex(3)}" for __ in range(RECOVERY_CODES)]
            data[username] = {"secret": secret, "since": dt.datetime.now().isoformat(timespec="seconds"),
                              "last_step": step, "recovery": [_hash(c) for c in codes]}
            self._save(data)
        return codes

    def check(self, username: str, code: str) -> bool:
        """A current code (each one works once) or an unused recovery code."""
        with _lock:
            data = self._load()
            entry = data.get(username, {})
            if not entry.get("secret"):
                return False
            step = matching_step(entry["secret"], code)
            if step is not None and step > int(entry.get("last_step", -1)):
                entry["last_step"] = step
                self._save(data)
                return True
            h = _hash(code)
            if h in entry.get("recovery", []):
                entry["recovery"].remove(h)
                self._save(data)
                return True
        return False

    def recovery_left(self, username: str) -> int:
        return len(self._load().get(username, {}).get("recovery", []))

    def remove(self, username: str, forget: bool = False) -> None:
        """Switch off (or reset). A random mark stays behind, so ``version()`` never returns to an
        earlier value; ``forget``: nothing stays (the login is deleted)."""
        with _lock:
            data = self._load()
            entry = data.pop(username, None)
            if entry is None:
                return
            off = secrets.token_hex(8) if entry.get("secret") else entry.get("off")
            if off and not forget:
                data[username] = {"off": off}
            self._save(data)
