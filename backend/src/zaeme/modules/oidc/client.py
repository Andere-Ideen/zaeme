"""The network side of the OpenID Connect client: discovery, the provider's keys (JWKS) and the
token request. Standard library HTTP with the rules of ``core/davclient.py`` (whose checks it
reuses), since the issuer comes from a board member and the API may run inside a hosting network:

* **https only**; http only to ``localhost`` or with ``oidc.allow_http``.
* Every host name is resolved and **each address checked** (no loopback, private, link-local,
  shared or reserved ranges unless ``oidc.allow_private``); the connection goes to the checked
  address, so a second DNS answer can't change it. TLS certificates are verified.
* **No redirects at all**: discovery, JWKS and token endpoint answer directly, or the login fails.
* Timeouts and a cap on the size of an answer.

These calls run inside the API request (a login can't wait for the worker), so they are short and
their results cached (``core.py``). A failure is an :class:`OidcError` (a ``UserError``: 422 with
a translated message), never the provider's answer itself, and never a token or code in a text.
"""

from __future__ import annotations

import json
import socket
import ssl
import http.client
from dataclasses import dataclass
from urllib.parse import urlsplit

from ...core.davclient import Options, Refused, _HTTP, _HTTPS, _origin, blocked_address, check_url
from ...core.errors import UserError
from ...core.i18n import _

USER_AGENT = "Zaeme-OIDC/1"


class OidcError(UserError):
    """The login with the provider failed; the text is shown to the user (translated)."""

    def __init__(self, message: str, reason: str = ""):
        super().__init__(message)
        self.reason = reason or "error"   # a short code for the log (never a secret)


@dataclass
class Answer:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> dict:
        try:
            data = json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise OidcError(_("Der Anmeldedienst hat eine unlesbare Antwort geschickt."), "not-json") from None
        if not isinstance(data, dict):
            raise OidcError(_("Der Anmeldedienst hat eine unlesbare Antwort geschickt."), "not-json")
        return data


def options(config) -> Options:
    oc = getattr(config, "oidc", None)
    if oc is None:
        return Options(timeout=10.0, max_bytes=1_000_000)
    return Options(allow_private=oc.allow_private, allow_http=oc.allow_http, timeout=oc.timeout, max_bytes=oc.max_bytes)


def refused(exc: Refused) -> OidcError:
    return OidcError({
        "credentials": _("Benutzername und Passwort gehören nicht in die Adresse."),
        "http": _("Nur verschlüsselte Verbindungen (https://) sind erlaubt."),
        "private": _("Adressen im lokalen oder privaten Netz sind auf diesem Server gesperrt."),
    }.get(exc.code, _("Bitte eine Adresse mit https:// angeben.")), f"refused-{exc.code or 'scheme'}")


def check(url: str, opts: Options) -> str:
    """The URL if Zäme may use it (no network), else an :class:`OidcError`."""
    try:
        return check_url(url, opts)
    except Refused as exc:
        raise refused(exc) from None


# the two seams the tests replace: name resolution and the socket level
resolve = socket.getaddrinfo


def _send(scheme: str, host: str, port: int, address: str, method: str, target: str, headers: dict,
          body: bytes | None, opts: Options) -> Answer:
    if scheme == "https":
        conn = _HTTPS(host, port, address, opts.timeout, ssl.create_default_context())
    else:
        conn = _HTTP(host, port, address, opts.timeout)
    try:
        conn.request(method, target, body=body, headers=headers)
        resp = conn.getresponse()
        length = resp.getheader("Content-Length")
        if length and length.isdigit() and int(length) > opts.max_bytes:
            raise OidcError(_("Die Antwort des Anmeldediensts ist zu gross."), "too-large")
        data = resp.read(opts.max_bytes + 1)
        if len(data) > opts.max_bytes:
            raise OidcError(_("Die Antwort des Anmeldediensts ist zu gross."), "too-large")
        return Answer(resp.status, {k.lower(): v for k, v in resp.getheaders()}, data)
    finally:
        conn.close()


def fetch(method: str, url: str, opts: Options, body: bytes | None = None, headers: dict | None = None) -> Answer:
    """One request under the network rules; a redirect is an error."""
    url = check(url, opts)
    scheme, host, port = _origin(url)
    try:
        infos = resolve(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise OidcError(_("Der Anmeldedienst %(host)s ist nicht erreichbar.", host=host), "dns") from None
    addresses = [info[4][0] for info in infos]
    if not addresses:
        raise OidcError(_("Der Anmeldedienst %(host)s ist nicht erreichbar.", host=host), "dns")
    if not opts.allow_private and any(blocked_address(a) for a in addresses):
        raise OidcError(_("Adressen im lokalen oder privaten Netz sind auf diesem Server gesperrt."), "refused-private")
    p = urlsplit(url)
    target = (p.path or "/") + (f"?{p.query}" if p.query else "")
    h = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
    try:
        answer = _send(scheme, host, port, addresses[0], method, target, h, body, opts)
    except OidcError:
        raise
    except (OSError, http.client.HTTPException, ssl.SSLError):
        raise OidcError(_("Der Anmeldedienst %(host)s ist nicht erreichbar.", host=host), "network") from None
    if 300 <= answer.status < 400:
        raise OidcError(_("Der Anmeldedienst leitet auf eine andere Adresse weiter; das ist nicht erlaubt."), "redirect")
    return answer


def discovery_url(issuer: str) -> str:
    return issuer.rstrip("/") + "/.well-known/openid-configuration"


def discover(issuer: str, opts: Options) -> dict:
    """The provider's discovery document (OpenID Connect Discovery 1.0), checked: the issuer named
    there must be exactly the configured one, the endpoints must pass the network rules."""
    answer = fetch("GET", discovery_url(issuer), opts)
    if answer.status != 200:
        raise OidcError(_("Der Anmeldedienst kennt diese Adresse nicht (Antwort %(status)s). Bitte die Adresse (Issuer) prüfen.",
                          status=answer.status), f"discovery-{answer.status}")
    doc = answer.json()
    if doc.get("issuer") != issuer:
        raise OidcError(_("Der Anmeldedienst nennt sich anders als eingerichtet. Bitte die Adresse (Issuer) genau so angeben, wie er sie nennt."),
                        "issuer-mismatch")
    for key in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
        if not isinstance(doc.get(key), str) or not doc[key]:
            raise OidcError(_("Dem Anmeldedienst fehlt eine Angabe (%(key)s).", key=key), f"missing-{key}")
        check(doc[key], opts)
    methods = doc.get("code_challenge_methods_supported")
    if isinstance(methods, list) and "S256" not in methods:
        raise OidcError(_("Der Anmeldedienst unterstützt PKCE (S256) nicht."), "no-pkce")
    end = doc.get("end_session_endpoint")
    try:
        if not isinstance(end, str) or not end:
            raise OidcError("", "no-end-session")
        check(end, opts)
    except OidcError:
        doc.pop("end_session_endpoint", None)   # no browser is sent there; logout stays local
    return {k: doc[k] for k in ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri", "end_session_endpoint",
                                "id_token_signing_alg_values_supported", "backchannel_logout_supported")
            if k in doc}


def jwks(url: str, opts: Options) -> dict:
    answer = fetch("GET", url, opts)
    if answer.status != 200:
        raise OidcError(_("Die Schlüssel des Anmeldediensts lassen sich nicht laden (Antwort %(status)s).",
                          status=answer.status), f"jwks-{answer.status}")
    data = answer.json()
    if not isinstance(data.get("keys"), list):
        raise OidcError(_("Die Schlüssel des Anmeldediensts lassen sich nicht laden."), "jwks-format")
    return {"keys": [k for k in data["keys"] if isinstance(k, dict)]}


__all__ = ["Answer", "OidcError", "check", "discover", "fetch", "jwks", "options"]
