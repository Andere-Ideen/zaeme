"""Small secrets encrypted at rest (a DAV password in ``.zaeme/``), with a key derived from the
instance's ``secret_key``: HKDF-SHA256 (RFC 5869) with a random salt and a purpose, then AES-256-GCM
with a random nonce. The purpose is also the associated data, so a sealed value can't be moved to
another use.

Uses the ``cryptography`` package: AES-GCM and HKDF are not in the standard library, and writing
them by hand is how secrets leak. A file mode of 0600 keeps others on the machine out; the
encryption keeps the secret out of a copy of the data volume that doesn't carry the instance's key
(``ZAEME_SECRET_KEY`` in the environment). Without a configured key the instance uses the one it
generated in ``.zaeme/secret_key``, next to the sealed value: then only the file mode protects it,
so a hosted or shared instance should set ``ZAEME_SECRET_KEY``.

If the key changed (a new ``ZAEME_SECRET_KEY``, a restored volume), :func:`open` raises
:class:`KeyChanged`: the secret has to be entered again; nothing crashes and nothing is guessed.
"""

from __future__ import annotations

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

VERSION = 1


class KeyChanged(Exception):
    """The sealed value can't be opened with this instance's key (key changed, or the file is damaged)."""


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _key(secret_key: str, purpose: str, salt: bytes) -> bytes:
    if not secret_key:
        raise KeyChanged("no instance key")
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt,
                info=f"zaeme/{purpose}/v{VERSION}".encode()).derive(secret_key.encode("utf-8"))


def seal(secret_key: str, purpose: str, plaintext: str) -> dict:
    """``{"v", "salt", "nonce", "ct"}`` (base64), safe to store in a JSON file."""
    salt, nonce = os.urandom(16), os.urandom(12)
    ct = AESGCM(_key(secret_key, purpose, salt)).encrypt(nonce, plaintext.encode("utf-8"), purpose.encode())
    return {"v": VERSION, "salt": _b64(salt), "nonce": _b64(nonce), "ct": _b64(ct)}


def open(secret_key: str, purpose: str, box: dict | None) -> str:  # noqa: A001 - the counterpart of seal
    try:
        if not isinstance(box, dict) or box.get("v") != VERSION:
            raise KeyChanged("unknown format")
        salt, nonce, ct = (base64.b64decode(box[k]) for k in ("salt", "nonce", "ct"))
        return AESGCM(_key(secret_key, purpose, salt)).decrypt(nonce, ct, purpose.encode()).decode("utf-8")
    except (InvalidTag, KeyError, ValueError, TypeError) as exc:
        raise KeyChanged("cannot open") from exc
