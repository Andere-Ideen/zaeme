"""A fake OpenID provider for the tests of the module ``oidc``: discovery, JWKS, the authorization
step (as the browser would go through it) and the token endpoint, behind the two seams of
``zaeme.modules.oidc.client`` (``resolve`` and ``_send``), so the network rules run for real.

Keys: an RSA key (RS256, PS256) and an EC key (ES256), generated once per test process."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from urllib.parse import parse_qs, urlsplit

import jwt
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from zaeme.modules.oidc import client as C

ISSUER = "https://id.example.ch/realms/verein"
CLIENT_ID = "zaeme-verein"
SECRET = "client-secret-for-the-tests-0123456789"   # long enough for HS256
PUBLIC_IP = "93.184.216.34"

RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
EC_KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def jwk(key, kid: str, alg: str | None = None) -> dict:
    if isinstance(key, rsa.RSAPrivateKey):
        out = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    else:
        out = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(key.public_key()))
    out.update(kid=kid, use="sig")
    if alg:
        out["alg"] = alg
    return out


class Provider:
    """One provider. ``requests`` records every request Zäme sent (method, URL, headers, body)."""

    def __init__(self, issuer: str = ISSUER):
        self.issuer = issuer
        self.base = issuer.rstrip("/")
        self.keys = [jwk(RSA_KEY, "rsa-1"), jwk(EC_KEY, "ec-1")]
        self.codes: dict[str, dict] = {}
        self.requests: list[tuple[str, str, dict, bytes | None]] = []
        self.discovery_extra: dict = {}
        self.token_status = 200
        self.token_error = ""
        self.redirect_discovery = False
        self.address = PUBLIC_IP

    # ------------------------------------------------------------ the documents
    def discovery(self) -> dict:
        return {"issuer": self.issuer, "authorization_endpoint": f"{self.base}/auth",
                "token_endpoint": f"{self.base}/token", "jwks_uri": f"{self.base}/certs",
                "end_session_endpoint": f"{self.base}/logout", "code_challenge_methods_supported": ["S256"],
                "id_token_signing_alg_values_supported": ["RS256", "ES256"], "backchannel_logout_supported": True,
                **self.discovery_extra}

    # ------------------------------------------------------------ the browser's part
    def authorize(self, url: str, sub: str = "user-anna", **claims) -> tuple[str, str]:
        """The person signs in: (code, state) for the redirect back to Zäme."""
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        assert q["response_type"] == "code" and q["code_challenge_method"] == "S256"
        assert q["client_id"] == CLIENT_ID and "openid" in q["scope"].split()
        code = secrets.token_urlsafe(16)
        self.codes[code] = {"challenge": q["code_challenge"], "redirect": q["redirect_uri"], "nonce": q["nonce"],
                            "sub": sub, "claims": claims}
        return code, q["state"]

    def id_token(self, nonce: str, sub: str, alg: str = "RS256", kid: str | None = None, key=None,
                 headers: dict | None = None, **claims) -> str:
        t = int(time.time())
        payload = {"iss": self.issuer, "sub": sub, "aud": CLIENT_ID, "exp": t + 300, "iat": t, "nonce": nonce,
                   "sid": f"sid-{sub}", **claims}
        payload = {k: v for k, v in payload.items() if v is not None}
        return sign(payload, alg, kid, key, headers)

    # ------------------------------------------------------------ the server's part
    def handle(self, method: str, url: str, headers: dict, body: bytes | None) -> C.Answer:
        self.requests.append((method, url, headers, body))
        path = urlsplit(url).path
        if path == urlsplit(self.base).path + "/.well-known/openid-configuration":
            if self.redirect_discovery:
                return C.Answer(302, {"location": "https://evil.example.org/"}, b"")
            return answer(self.discovery())
        if path.endswith("/certs"):
            return answer({"keys": self.keys})
        if path.endswith("/token") and method == "POST":
            return self.token(headers, body or b"")
        return answer({"error": "not_found"}, 404)

    def token(self, headers: dict, body: bytes) -> C.Answer:
        if self.token_status != 200:
            return answer({"error": self.token_error or "invalid_grant", "error_description": "secret detail"},
                          self.token_status)
        form = {k: v[0] for k, v in parse_qs(body.decode()).items()}
        grant = self.codes.pop(form.get("code", ""), None)
        if grant is None:
            return answer({"error": "invalid_grant"}, 400)
        verifier = form.get("code_verifier", "")
        if b64(hashlib.sha256(verifier.encode()).digest()) != grant["challenge"] or form.get("redirect_uri") != grant["redirect"]:
            return answer({"error": "invalid_grant"}, 400)
        auth = headers.get("Authorization", "")
        if auth:
            pair = base64.b64decode(auth.removeprefix("Basic ")).decode()
            if pair != f"{CLIENT_ID}:{SECRET}":
                return answer({"error": "invalid_client"}, 401)
        elif form.get("client_secret") not in (None, SECRET) or form.get("client_id") != CLIENT_ID:
            return answer({"error": "invalid_client"}, 401)
        claims = dict(grant["claims"])
        opts = {k: claims.pop(k) for k in ("alg", "kid", "key", "headers") if k in claims}
        nonce = claims.pop("nonce", grant["nonce"])
        token = self.id_token(nonce, grant["sub"], **opts, **claims)
        return answer({"access_token": "at-" + secrets.token_hex(4), "token_type": "Bearer", "id_token": token})

    def logout_token(self, sub: str | None = "user-anna", sid: str | None = "sid-user-anna", **claims) -> str:
        t = int(time.time())
        payload = {"iss": self.issuer, "aud": CLIENT_ID, "iat": t, "exp": t + 120, "jti": secrets.token_hex(8),
                   "events": {"http://schemas.openid.net/event/backchannel-logout": {}}, "sub": sub, "sid": sid, **claims}
        return sign({k: v for k, v in payload.items() if v is not None}, "RS256", "rsa-1", None, {"typ": "logout+jwt"})

    # ------------------------------------------------------------ the seams
    def install(self, monkeypatch, addresses: dict[str, str] | None = None) -> "Provider":
        host = urlsplit(self.issuer).hostname
        table = {host: self.address, **(addresses or {})}

        def resolve(name, port, type=None):
            if name not in table:
                raise OSError("unknown host")
            return [(2, 1, 6, "", (table[name], port))]

        def send(scheme, h, port, address, method, target, headers, body, opts):
            assert address == table[h]          # the connection goes to the address that was checked
            return self.handle(method, f"{scheme}://{h}{target}", headers, body)

        monkeypatch.setattr(C, "resolve", resolve)
        monkeypatch.setattr(C, "_send", send)
        return self


def sign(payload: dict, alg: str, kid: str | None, key, headers: dict | None = None) -> str:
    hdr = dict(headers or {})
    if alg == "none":
        head = {"alg": "none", "typ": "JWT", **hdr}
        return f"{b64(json.dumps(head).encode())}.{b64(json.dumps(payload).encode())}."
    if key is None:
        key = {"RS256": RSA_KEY, "PS256": RSA_KEY, "ES256": EC_KEY, "HS256": SECRET}[alg]
    if kid is None and alg != "HS256":
        kid = "ec-1" if alg == "ES256" else "rsa-1"
    if kid:
        hdr["kid"] = kid
    return jwt.encode(payload, key, algorithm=alg, headers=hdr)


def answer(data: dict, status: int = 200) -> C.Answer:
    return C.Answer(status, {"content-type": "application/json"}, json.dumps(data).encode())
