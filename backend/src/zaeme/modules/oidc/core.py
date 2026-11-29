"""Login with OpenID Connect: the client configuration, the account links, the pending logins,
the validation of ID and logout tokens, and the OIDC sessions (docs/ARCHITECTURE.md).

Zäme is a generic relying party: Authorization Code with PKCE (S256), state and nonce, discovery,
the provider's keys (JWKS) cached and refetched on an unknown ``kid``. Nothing here knows a
particular provider.

Local files in ``.zaeme/`` (never committed, mode 0600):

* ``oidc.json``: the client set up by the board or a hosting service (``managed``: "" or
  ``hosting``); the client secret **sealed** with ``core/secretbox.py``, never returned by the API.
  A client from the instance configuration (``ZAEME_OIDC__ISSUER``) wins and is never stored.
* ``oidc-links.json``: ``{login: {member_id, issuer, sub, at, by}}``; one provider account per login.
* ``oidc-pending.json``: logins under way, under the SHA-256 of their state, bound to the
  browser's session, used once, 10 minutes.
* ``oidc-cache.json``: the discovery document (an hour) and the JWKS (a day).
* ``oidc-sessions.json``: each session started by OIDC (provider ``sid`` / ``sub``, the ID token
  for the logout hint) under Zäme's own random ID, so a back-channel logout can end it.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import logging
import re
import secrets
import time
from dataclasses import dataclass
from urllib.parse import quote, urlencode, urlsplit

import jwt

from ...core import secretbox
from ...core.davclient import Options
from ...core.errors import UserError
from ...core.i18n import _
from ...core.repo import DataRepo
from . import client as C
from .client import OidcError

log = logging.getLogger("zaeme.oidc")

FILE = "oidc.json"
LINKS = "oidc-links.json"
PENDING = "oidc-pending.json"
CACHE = "oidc-cache.json"
SESSIONS = "oidc-sessions.json"
PURPOSE = "oidc-client-secret"

CALLBACK_PATH = "/login/oidc"                          # the SPA page the provider redirects to
BACKCHANNEL_PATH = "/api/auth/oidc/backchannel-logout"
LOGOUT_EVENT = "http://schemas.openid.net/event/backchannel-logout"

PENDING_SECONDS = 600
MAX_PENDING = 500
LEEWAY = 60
DISCOVERY_TTL = 3600
JWKS_TTL = 86400
SEEN_EVERY = 600            # how often the last use of an OIDC session is noted (seconds)
JWKS_REFETCH = 60            # an unknown kid fetches the keys again, at most this often (seconds)
ALGS = ("RS256", "PS256", "ES256")
TOKEN_AUTH = ("client_secret_basic", "client_secret_post", "none")
MAX_FIELD = 500
INACTIVE = ("resigned", "excluded", "deceased")     # a member with this status can't log in via OIDC

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def now() -> float:
    return time.time()


class OidcSettingsError(UserError):
    pass


class OidcLinkTaken(OidcSettingsError):
    """The provider account is already linked to another login (``login``)."""

    def __init__(self, login: str):
        super().__init__(_("Dieses Konto ist bereits mit einem anderen Login verknüpft."))
        self.login = login


def refused_message() -> str:
    """One answer for every account that can't log in (unknown, inactive, resigned): no enumeration."""
    return _("Mit diesem Konto ist hier keine Anmeldung möglich. Ist es noch nicht mit deinem Login verknüpft, "
             "melde dich einmal mit Benutzername und Passwort an und verknüpfe es unter «Meine Daten».")


# ---------------------------------------------------------------- configuration
@dataclass
class Client:
    issuer: str
    client_id: str
    client_secret: str | None     # None: none set, or it can't be opened (``problem``)
    scopes: str
    label: str
    password_login: bool
    match_email: bool
    token_auth: str               # "" = by the secret
    managed: str                  # "" (the board), "env" (instance configuration), "hosting"
    secret_set: bool
    secret_set_at: str
    problem: str                  # "" or "key": the instance key changed, enter the secret again

    @property
    def auth_method(self) -> str:
        return self.token_auth or ("client_secret_basic" if self.secret_set else "none")

    @property
    def button(self) -> str:
        return self.label or urlsplit(self.issuer).hostname or self.issuer

    @property
    def host(self) -> str:
        return urlsplit(self.issuer).hostname or ""


def _key(repo: DataRepo, config) -> str:
    return getattr(config, "secret_key", "") or repo.secret_key()


def _read(repo: DataRepo, name: str) -> dict:
    data = repo.read_json(".zaeme", name, default={})
    return data if isinstance(data, dict) else {}


def _write(repo: DataRepo, name: str, data: dict) -> None:
    repo.write_json(f".zaeme/{name}", data, mode=0o600)


def env_managed(config) -> bool:
    return bool(getattr(getattr(config, "oidc", None), "issuer", ""))


def load(repo: DataRepo | None, config, decrypt: bool = True) -> Client | None:
    """The client: from the instance configuration, or from ``.zaeme/oidc.json``, or None."""
    if env_managed(config):
        oc = config.oidc
        return Client(oc.issuer, oc.client_id, oc.client_secret or None, oc.scopes, oc.label, oc.password_login,
                      oc.match_email, oc.token_auth, "env", bool(oc.client_secret), "", "")
    if repo is None:
        return None
    raw = _read(repo, FILE)
    if not raw.get("issuer"):
        return None
    secret, problem = None, ""
    if raw.get("client_secret") and decrypt:
        try:
            secret = secretbox.open(_key(repo, config), PURPOSE, raw["client_secret"])
        except secretbox.KeyChanged:
            problem = "key"
    return Client(raw["issuer"], raw.get("client_id", ""), secret, raw.get("scopes") or "openid email profile",
                  raw.get("label", ""), bool(raw.get("password_login", True)), bool(raw.get("match_email", False)),
                  raw.get("token_auth", ""), raw.get("managed", ""), bool(raw.get("client_secret")),
                  raw.get("secret_set_at", ""), problem)


def managed(repo: DataRepo | None, config) -> str:
    """"env" or "hosting" while whoever runs the instance manages the client, else ""."""
    c = load(repo, config, decrypt=False)
    return c.managed if c else ""


def _text(value: str, message: str, required: bool = True) -> str:
    value = (value or "").strip()
    if (required and not value) or len(value) > MAX_FIELD or _CONTROL.search(value):
        raise OidcSettingsError(message)
    return value


def validate(config, issuer: str, client_id: str, scopes: str, label: str, token_auth: str,
             secret: str | None) -> tuple[str, str, str, str, str]:
    """Check what was entered (no network): (issuer, client_id, scopes, label, token_auth)."""
    issuer = _text(issuer, _("Bitte die Adresse des Anmeldediensts (Issuer) angeben."))
    try:
        if C.check(issuer, C.options(config)) != issuer or urlsplit(issuer).query:
            raise OidcSettingsError(_("Bitte die Adresse des Anmeldediensts (Issuer) ohne Zusätze angeben."))
    except OidcError as exc:
        raise OidcSettingsError(str(exc)) from None
    client_id = _text(client_id, _("Bitte die Client-ID angeben."))
    scopes = " ".join((scopes or "").split()) or "openid email profile"
    if "openid" not in scopes.split() or len(scopes) > MAX_FIELD or _CONTROL.search(scopes):
        raise OidcSettingsError(_("Die Scopes müssen «openid» enthalten."))
    label = _text(label, _("Die Beschriftung ist zu lang oder enthält ungültige Zeichen."), required=False)[:60]
    token_auth = (token_auth or "").strip()
    if token_auth not in ("", *TOKEN_AUTH):
        raise OidcSettingsError(_("Unbekannte Art der Client-Anmeldung."))
    if secret is not None and (len(secret) > MAX_FIELD or _CONTROL.search(secret)):
        raise OidcSettingsError(_("Das Client-Secret ist zu lang oder enthält ungültige Zeichen."))
    return issuer, client_id, scopes, label, token_auth


def save(repo: DataRepo, config, *, issuer: str, client_id: str, client_secret: str | None, scopes: str = "",
         label: str = "", password_login: bool = True, match_email: bool = False, token_auth: str = "",
         managed: str = "") -> None:
    """Store the client (``validate`` first). An empty secret keeps the stored one, but only for
    the same issuer and client: a secret never goes to another provider without being typed again."""
    issuer, client_id, scopes, label, token_auth = validate(config, issuer, client_id, scopes, label, token_auth,
                                                            client_secret or None)
    with repo.locked():
        raw = _read(repo, FILE)
        same = (raw.get("issuer"), raw.get("client_id")) == (issuer, client_id)
        if client_secret:
            raw["client_secret"] = secretbox.seal(_key(repo, config), PURPOSE, client_secret)
            raw["secret_set_at"] = dt.datetime.now().isoformat(timespec="seconds")
        elif raw.get("client_secret") and not same:
            if token_auth != "none":
                raise OidcSettingsError(_("Für einen anderen Anmeldedienst oder Client bitte das Client-Secret neu eingeben."))
            raw.pop("client_secret", None)
            raw.pop("secret_set_at", None)
        elif raw.get("client_secret"):
            try:
                secretbox.open(_key(repo, config), PURPOSE, raw["client_secret"])
            except secretbox.KeyChanged:
                raise OidcSettingsError(_("Das gespeicherte Client-Secret lässt sich nicht mehr lesen (der Schlüssel des Servers hat sich geändert). Bitte neu eingeben.")) from None
        if token_auth in ("client_secret_basic", "client_secret_post") and not raw.get("client_secret"):
            raise OidcSettingsError(_("Für diese Art der Client-Anmeldung braucht es ein Client-Secret."))
        if token_auth == "none":
            raw.pop("client_secret", None)
            raw.pop("secret_set_at", None)
        if raw.get("issuer") != issuer:
            (repo.local / CACHE).unlink(missing_ok=True)
        raw.update(issuer=issuer, client_id=client_id, scopes=scopes, label=label, password_login=bool(password_login),
                   match_email=bool(match_email), token_auth=token_auth, managed=managed)
        _write(repo, FILE, raw)


def remove(repo: DataRepo) -> None:
    with repo.locked():
        for name in (FILE, CACHE, PENDING):
            (repo.local / name).unlink(missing_ok=True)


def usable(repo: DataRepo | None, config) -> Client | None:
    """The client when logins can use it: set, and its secret readable if it has one."""
    c = load(repo, config)
    if c is None or not c.client_id or c.problem:
        return None
    if c.auth_method != "none" and not c.client_secret:
        return None
    return c


def redirect_uri(base: str) -> str:
    return base.rstrip("/") + CALLBACK_PATH


# ---------------------------------------------------------------- discovery and keys (cached)
def _cache(repo: DataRepo, issuer: str) -> dict:
    raw = _read(repo, CACHE)
    return raw if raw.get("issuer") == issuer else {"issuer": issuer}


def discovery(repo: DataRepo, config, client: Client, fresh: bool = False) -> dict:
    cache = _cache(repo, client.issuer)
    if not fresh and cache.get("discovery") and now() - cache.get("discovery_at", 0) < DISCOVERY_TTL:
        return cache["discovery"]
    doc = C.discover(client.issuer, C.options(config))
    with repo.locked():
        cache = _cache(repo, client.issuer)
        if (cache.get("discovery") or {}).get("jwks_uri") != doc["jwks_uri"]:
            cache.pop("jwks", None)
        cache.update(discovery=doc, discovery_at=now())
        _write(repo, CACHE, cache)
    return doc


def _jwks(repo: DataRepo, config, client: Client, doc: dict, fresh: bool) -> list[dict] | None:
    """The provider's keys; ``fresh``: fetch again (None if that was done less than a minute ago)."""
    cache = _cache(repo, client.issuer)
    if not fresh and cache.get("jwks") is not None and now() - cache.get("jwks_at", 0) < JWKS_TTL:
        return cache["jwks"]
    if fresh:
        if now() - cache.get("jwks_tried_at", 0) < JWKS_REFETCH:
            return None
        with repo.locked():
            cache = _cache(repo, client.issuer)
            cache["jwks_tried_at"] = now()
            _write(repo, CACHE, cache)
    keys = C.jwks(doc["jwks_uri"], C.options(config))["keys"]
    with repo.locked():
        cache = _cache(repo, client.issuer)
        cache.update(jwks=keys, jwks_at=now())
        _write(repo, CACHE, cache)
    return keys


def _kty_ok(key: dict, alg: str) -> bool:
    if alg in ("RS256", "PS256"):
        return key.get("kty") == "RSA"
    if alg == "ES256":
        return key.get("kty") == "EC" and key.get("crv") == "P-256"
    return False


def _signing_key(repo: DataRepo, config, client: Client, doc: dict, header: dict):
    alg = header.get("alg")
    allowed = ALGS + (("HS256",) if getattr(getattr(config, "oidc", None), "allow_hs256", False) else ())
    if not isinstance(alg, str) or alg not in allowed:
        raise OidcError(_("Der Anmeldedienst hat das Token nicht sicher signiert."), f"alg-{str(alg)[:10]}")
    if alg == "HS256":
        if not client.client_secret:
            raise OidcError(_("Der Anmeldedienst hat das Token nicht sicher signiert."), "alg-hs256-no-secret")
        return alg, client.client_secret.encode("utf-8")
    kid = header.get("kid")
    for fresh in (False, True):
        keys = _jwks(repo, config, client, doc, fresh)
        if keys is None:
            break
        found = [k for k in keys if _kty_ok(k, alg) and k.get("use", "sig") == "sig" and k.get("alg") in (None, alg)
                 and (kid is None or k.get("kid") == kid)]
        if len(found) == 1 or (kid is not None and found):
            try:
                return alg, jwt.PyJWK(found[0], algorithm=alg).key
            except jwt.PyJWTError:
                raise OidcError(_("Die Schlüssel des Anmeldediensts lassen sich nicht laden."), "jwk-invalid") from None
        if kid is None and len(found) > 1:
            raise OidcError(_("Das Token des Anmeldediensts lässt sich nicht prüfen."), "kid-missing")
    raise OidcError(_("Das Token des Anmeldediensts lässt sich nicht prüfen."), "kid-unknown")


def _decode(repo: DataRepo, config, client: Client, doc: dict, token: str, require: list[str]) -> dict:
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise OidcError(_("Das Token des Anmeldediensts ist ungültig."), "token-format") from None
    alg, key = _signing_key(repo, config, client, doc, header)
    try:
        return jwt.decode(token, key, algorithms=[alg], audience=client.client_id, issuer=client.issuer,
                          leeway=LEEWAY, options={"require": require})
    except jwt.ExpiredSignatureError:
        raise OidcError(_("Das Token des Anmeldediensts ist abgelaufen. Bitte erneut anmelden."), "token-expired") from None
    except jwt.InvalidAudienceError:
        raise OidcError(_("Das Token des Anmeldediensts ist nicht für Zäme ausgestellt."), "token-aud") from None
    except jwt.InvalidIssuerError:
        raise OidcError(_("Das Token kommt nicht vom eingerichteten Anmeldedienst."), "token-iss") from None
    except jwt.ImmatureSignatureError:
        raise OidcError(_("Das Token des Anmeldediensts ist noch nicht gültig. Bitte die Uhr des Servers prüfen."), "token-nbf") from None
    except jwt.PyJWTError as exc:
        raise OidcError(_("Das Token des Anmeldediensts ist ungültig."), f"token-{type(exc).__name__}") from None


def verify_id_token(repo: DataRepo, config, client: Client, doc: dict, token: str, nonce: str, started: float) -> dict:
    """The claims of a fully validated ID token (signature, iss, aud, azp, exp/iat/nbf, nonce)."""
    claims = _decode(repo, config, client, doc, token, ["iss", "sub", "aud", "exp", "iat"])
    aud = claims.get("aud")
    # more than one audience: azp must name Zäme (OIDC Core 3.1.3.7: no untrusted extra audience)
    if (isinstance(aud, list) and len(aud) > 1 or "azp" in claims) and claims.get("azp") != client.client_id:
        raise OidcError(_("Das Token des Anmeldediensts ist nicht für Zäme ausgestellt."), "token-azp")
    if not isinstance(claims.get("nonce"), str) or not secrets.compare_digest(claims["nonce"], nonce):
        raise OidcError(_("Die Anmeldung passt nicht zu diesem Browser. Bitte erneut anmelden."), "token-nonce")
    iat = claims.get("iat")
    if not isinstance(iat, (int, float)) or iat < started - LEEWAY:
        raise OidcError(_("Das Token des Anmeldediensts ist zu alt. Bitte erneut anmelden."), "token-old")
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub or len(sub) > 255 or _CONTROL.search(sub):
        raise OidcError(_("Das Token des Anmeldediensts ist ungültig."), "token-sub")
    return claims


def verify_logout_token(repo: DataRepo, config, client: Client, token: str) -> dict:
    """The claims of a valid back-channel logout token (OIDC Back-Channel Logout 1.0, 2.6)."""
    doc = discovery(repo, config, client)
    try:
        typ = jwt.get_unverified_header(token).get("typ")
    except jwt.PyJWTError:
        raise OidcError("logout token", "token-format") from None
    if typ not in (None, "JWT", "logout+jwt"):
        raise OidcError("logout token", "logout-typ")
    claims = _decode(repo, config, client, doc, token, ["iss", "aud", "iat", "jti"])
    if claims["iat"] < now() - PENDING_SECONDS:
        raise OidcError("logout token", "logout-old")
    events = claims.get("events")
    if not isinstance(events, dict) or not isinstance(events.get(LOGOUT_EVENT), dict):
        raise OidcError("logout token", "logout-event")
    if "nonce" in claims:
        raise OidcError("logout token", "logout-nonce")
    if not isinstance(claims.get("sid"), str) and not isinstance(claims.get("sub"), str):
        raise OidcError("logout token", "logout-subject")
    return claims


# ---------------------------------------------------------------- the flow
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _h(state: str) -> str:
    return hashlib.sha256(state.encode("utf-8")).hexdigest()


def safe_return(path: str | None) -> str:
    """A path inside the app to go back to after the login; anything else is ``/``."""
    path = (path or "/").strip()
    if (not path.startswith("/") or path.startswith("//") or "\\" in path or len(path) > 200
            or _CONTROL.search(path) or path.startswith(CALLBACK_PATH)):
        return "/"
    return path


def begin(repo: DataRepo, config, client: Client, bind: str, redirect: str, purpose: str = "login",
          return_to: str = "/", user: str | None = None) -> str:
    """Store a pending login and return the provider's authorization URL."""
    doc = discovery(repo, config, client)
    state, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    challenge = _b64(hashlib.sha256(verifier.encode("ascii")).digest())
    t = now()
    with repo.locked():
        pending = {k: v for k, v in _read(repo, PENDING).items() if t - v.get("at", 0) < PENDING_SECONDS}
        if len(pending) >= MAX_PENDING:
            raise OidcError(_("Zu viele Anmeldungen gleichzeitig. Bitte in ein paar Minuten erneut versuchen."), "pending-full")
        pending[_h(state)] = {"bind": bind, "nonce": nonce, "verifier": verifier, "at": t, "purpose": purpose,
                              "return_to": safe_return(return_to), "user": user, "issuer": client.issuer,
                              "redirect": redirect}
        _write(repo, PENDING, pending)
    params = {"response_type": "code", "client_id": client.client_id, "redirect_uri": redirect,
              "scope": client.scopes, "state": state, "nonce": nonce, "code_challenge": challenge,
              "code_challenge_method": "S256"}
    endpoint = doc["authorization_endpoint"]
    return endpoint + ("&" if urlsplit(endpoint).query else "?") + urlencode(params, quote_via=quote)


def take(repo: DataRepo, state: str, bind: str | None) -> dict:
    """The pending login of ``state``, removed (used once) before it is checked."""
    if not state or len(state) > 200:
        raise OidcError(_("Die Anmeldung ist abgelaufen oder ungültig. Bitte erneut anmelden."), "state-missing")
    with repo.locked():
        pending = _read(repo, PENDING)
        entry = pending.pop(_h(state), None)
        t = now()
        pending = {k: v for k, v in pending.items() if t - v.get("at", 0) < PENDING_SECONDS}
        _write(repo, PENDING, pending)
    if entry is None:
        raise OidcError(_("Die Anmeldung ist abgelaufen oder ungültig. Bitte erneut anmelden."), "state-unknown")
    if not bind or not secrets.compare_digest(entry.get("bind", ""), bind):
        raise OidcError(_("Die Anmeldung passt nicht zu diesem Browser. Bitte erneut anmelden."), "state-other-browser")
    if now() - entry.get("at", 0) >= PENDING_SECONDS:
        raise OidcError(_("Die Anmeldung ist abgelaufen oder ungültig. Bitte erneut anmelden."), "state-expired")
    return entry


def exchange(repo: DataRepo, config, client: Client, doc: dict, code: str, verifier: str, redirect: str) -> dict:
    """The token request (RFC 6749 4.1.3 with PKCE); the answer's JSON (``id_token`` …)."""
    if not code or len(code) > 4096:
        raise OidcError(_("Die Anmeldung ist abgelaufen oder ungültig. Bitte erneut anmelden."), "code-missing")
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect, "code_verifier": verifier}
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    method = client.auth_method
    if method == "client_secret_basic":
        pair = f"{quote(client.client_id, safe='')}:{quote(client.client_secret or '', safe='')}"
        headers["Authorization"] = "Basic " + base64.b64encode(pair.encode("utf-8")).decode("ascii")
    else:
        form["client_id"] = client.client_id
        if method == "client_secret_post":
            form["client_secret"] = client.client_secret or ""
    answer = C.fetch("POST", doc["token_endpoint"], C.options(config), urlencode(form).encode("ascii"), headers)
    if answer.status != 200:
        try:
            error = answer.json().get("error")
        except OidcError:
            error = None
        code_name = error if isinstance(error, str) and re.fullmatch(r"[a-z_]{1,40}", error) else str(answer.status)
        raise OidcError(_("Der Anmeldedienst hat die Anmeldung abgelehnt (%(error)s). Bitte erneut anmelden.",
                          error=code_name), f"token-endpoint-{code_name}")
    data = answer.json()
    if not isinstance(data.get("id_token"), str):
        raise OidcError(_("Der Anmeldedienst hat kein ID-Token geschickt (fehlt der Scope «openid»?)."), "no-id-token")
    return data


# ---------------------------------------------------------------- links
def links(repo: DataRepo) -> dict[str, dict]:
    return _read(repo, LINKS)


def link_of(repo: DataRepo, username: str) -> dict | None:
    return links(repo).get(username)


def find(repo: DataRepo, issuer: str, sub: str) -> str | None:
    return next((name for name, ln in links(repo).items() if ln.get("issuer") == issuer and ln.get("sub") == sub), None)


def check_subject(issuer: str, sub: str) -> tuple[str, str]:
    issuer, sub = (issuer or "").strip(), (sub or "").strip()
    if not issuer or len(issuer) > MAX_FIELD or _CONTROL.search(issuer) or not issuer.startswith(("https://", "http://")):
        raise OidcSettingsError(_("Bitte die Adresse des Anmeldediensts (Issuer) angeben."))
    if not sub or len(sub) > 255 or _CONTROL.search(sub):
        raise OidcSettingsError(_("Ungültige Konto-ID (sub)."))
    return issuer, sub


def set_link(repo: DataRepo, username: str, member_id: str | None, issuer: str, sub: str, by: str,
             keep: str | None = None) -> dict:
    """Link the login to the provider account; refused when that account is another login's.

    A link that replaces another account ends the sessions that account started: the
    old holder loses access as with an unlink. ``keep`` is the session that may stay (the member
    relinking their own login, after password and second factor)."""
    issuer, sub = check_subject(issuer, sub)
    with repo.locked():
        data = links(repo)
        other = next((n for n, ln in data.items() if ln.get("issuer") == issuer and ln.get("sub") == sub), None)
        if other and other != username:
            raise OidcLinkTaken(other)
        old = data.get(username)
        entry = {"member_id": member_id, "issuer": issuer, "sub": sub,
                 "at": dt.datetime.now().isoformat(timespec="seconds"), "by": by}
        data[username] = entry
        _write(repo, LINKS, data)
        if old and (old.get("issuer"), old.get("sub")) != (issuer, sub):
            sessions = _read(repo, SESSIONS)
            stay = {k: v for k, v in sessions.items()
                    if k == keep or not (v.get("user") == username and v.get("iss") == old.get("issuer")
                                         and v.get("sub") == old.get("sub"))}
            if stay != sessions:
                _write(repo, SESSIONS, stay)
    return entry


def remove_link(repo: DataRepo, username: str) -> dict | None:
    with repo.locked():
        data = links(repo)
        entry = data.pop(username, None)
        if entry is not None:
            _write(repo, LINKS, data)
    if entry is not None:
        drop_sessions(repo, username)
    return entry


def forget_member(repo: DataRepo, member_id: str) -> None:
    with repo.locked():
        data = links(repo)
        gone = [n for n, ln in data.items() if ln.get("member_id") == member_id]
        if gone:
            _write(repo, LINKS, {n: ln for n, ln in data.items() if n not in gone})
    for name in gone:
        drop_sessions(repo, name)


def login_for(repo: DataRepo, users, members, client: Client, claims: dict) -> tuple[str | None, bool]:
    """(login, linked by e-mail just now) for the validated claims, or (None, False).

    A link counts only for the same member ID it was made for (a new login under an old name
    inherits nothing), an active login, and a member who has not left."""
    name = find(repo, client.issuer, claims["sub"])
    by_email = False
    if name is None and client.match_email and claims.get("email_verified") is True and isinstance(claims.get("email"), str):
        email = claims["email"].strip().lower()
        taken = set(links(repo))
        hits = [u for u in (users.get(n) for n in users.all()) if u and u.get("active")
                and ((members.get(u.get("member_id")) or {}).get("email") or "").strip().lower() == email]
        if email and len(hits) == 1 and hits[0]["username"] not in taken:
            name, by_email = hits[0]["username"], True
    if name is None:
        return None, False
    u = users.get(name)
    if not u or not u.get("active"):
        return None, False
    if not by_email and (link_of(repo, name) or {}).get("member_id") != u.get("member_id"):
        return None, False
    member = members.get(u.get("member_id")) if u.get("member_id") else None
    if member and member.get("status") in INACTIVE:
        return None, False
    return name, by_email


# ---------------------------------------------------------------- sessions and logout
def _seen(entry: dict) -> float:
    return entry.get("seen", entry.get("at", 0))


def register_session(repo: DataRepo, config, username: str, claims: dict, id_token: str) -> str:
    """Record a session started by OIDC. Entries of sessions not used for longer than the cookie
    lives are dropped; the cookie's age slides with every request (``SessionMiddleware``), so an
    entry counts from its last use (``seen``, see ``session_alive``), not from the login."""
    zsid = secrets.token_urlsafe(24)
    t, max_age = now(), getattr(config, "session_max_age", 8 * 3600) + SEEN_EVERY
    with repo.locked():
        data = {k: v for k, v in _read(repo, SESSIONS).items() if t - _seen(v) < max_age}
        data[zsid] = {"user": username, "iss": claims.get("iss"), "sub": claims.get("sub"),
                      "sid": claims.get("sid") if isinstance(claims.get("sid"), str) else None,
                      "id_token": id_token, "at": t, "seen": t}
        _write(repo, SESSIONS, data)
    return zsid


def session_alive(repo: DataRepo, zsid: str, username: str) -> bool:
    """The session's entry is still there (no back-channel logout, no unlink); its last use is
    noted at most every ``SEEN_EVERY`` seconds, so a long-used session is not pruned."""
    entry = _read(repo, SESSIONS).get(zsid or "")
    if not entry or entry.get("user") != username:
        return False
    if now() - _seen(entry) > SEEN_EVERY:
        with repo.locked():
            data = _read(repo, SESSIONS)
            if zsid in data:
                data[zsid]["seen"] = now()
                _write(repo, SESSIONS, data)
    return True


def end_session(repo: DataRepo, zsid: str) -> dict | None:
    with repo.locked():
        data = _read(repo, SESSIONS)
        entry = data.pop(zsid or "", None)
        if entry is not None:
            _write(repo, SESSIONS, data)
    return entry


def drop_sessions(repo: DataRepo, username: str) -> int:
    with repo.locked():
        data = _read(repo, SESSIONS)
        keep = {k: v for k, v in data.items() if v.get("user") != username}
        if keep != data:
            _write(repo, SESSIONS, keep)
    return len(data) - len(keep)


def backchannel_logout(repo: DataRepo, config, client: Client, token: str) -> int:
    """End the sessions a valid logout token names (by ``sid``, else every one of the ``sub``)."""
    claims = verify_logout_token(repo, config, client, token)
    sid, sub = claims.get("sid"), claims.get("sub")
    with repo.locked():
        data = _read(repo, SESSIONS)
        keep = {k: v for k, v in data.items()
                if not (v.get("iss") == claims["iss"] and ((sid and v.get("sid") == sid and (not sub or v.get("sub") == sub))
                                                           or (not sid and v.get("sub") == sub)))}
        if keep != data:
            _write(repo, SESSIONS, keep)
    return len(data) - len(keep)


def logout_url(repo: DataRepo, config, client: Client, entry: dict, base: str | None) -> str:
    """Where the browser goes to end the provider's session too (RP-initiated logout), or ""."""
    if entry.get("iss") != client.issuer:
        return ""
    try:
        doc = discovery(repo, config, client)
    except OidcError:
        return ""
    end = doc.get("end_session_endpoint")
    if not end:
        return ""
    params = {"client_id": client.client_id}
    if entry.get("id_token"):
        params["id_token_hint"] = entry["id_token"]
    if base:
        params["post_logout_redirect_uri"] = base.rstrip("/") + "/"
    return end + ("&" if urlsplit(end).query else "?") + urlencode(params, quote_via=quote)


def password_refused(repo: DataRepo, config, username: str) -> str | None:
    """The provider's label when this login may no longer use its password (``password_login``
    off and the login linked to that provider), else None. Logins without a link keep theirs."""
    c = load(repo, config, decrypt=False)
    ln = link_of(repo, username)
    if c is None or c.password_login or not ln or ln.get("issuer") != c.issuer:
        return None
    return c.button


def provider_for(repo: DataRepo, config, user: dict | None, member: dict | None = None) -> Client | None:
    """The client this login signs in with: a usable client and the login's link to that
    provider, made for the same member ID, for an active login of a member who has not left (what
    ``login_for`` requires). None otherwise: the invitation page then asks for a password as
    before. The caller checks the module is on."""
    if not user or not user.get("active") or (member or {}).get("status") in INACTIVE:
        return None
    c = usable(repo, config)
    ln = link_of(repo, user["username"])
    if c is None or not ln or ln.get("issuer") != c.issuer or ln.get("member_id") != user.get("member_id"):
        return None
    return c


def use_up_links(repo: DataRepo, config, users, username: str) -> None:
    """After a sign-in through the provider: with password login off, an open invitation or
    reset link of this login has done its work (it can't set a password, it only leads to
    the provider), so it ends here, in one commit. With password login on it stays until it
    expires or sets a password: it is the only way for a login without a password to get its
    fallback one (changing it on "Meine Daten" needs the old one)."""
    if password_refused(repo, config, username) is None:
        return
    u = users.get(username) or {}
    if u.get("invite") or u.get("reset"):
        with repo.write(f"Einladungslink erledigt (Anmeldung mit OpenID Connect) [{username}]"):
            users.end_links(username)


def logout(repo: DataRepo, config, zsid: str, base: str | None) -> str:
    """End Zäme's record of an OIDC session; the provider's logout URL for the browser, or ""."""
    entry = end_session(repo, zsid)
    client = load(repo, config) if entry else None
    return logout_url(repo, config, client, entry, base) if client else ""


def personal_data(repo: DataRepo, username: str | None) -> dict | None:
    ln = link_of(repo, username) if username else None
    return {k: ln.get(k) for k in ("issuer", "sub", "at", "by")} if ln else None


__all__ = ["Client", "OidcError", "OidcSettingsError", "Options", "load", "save", "remove", "usable", "begin", "take",
           "exchange", "verify_id_token", "login_for", "set_link", "remove_link", "links", "link_of"]
