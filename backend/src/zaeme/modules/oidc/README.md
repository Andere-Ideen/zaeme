# Login with OpenID Connect (module `oidc`)

Members sign in with a linked account of a login service (Keycloak, Authentik, Nextcloud,
Microsoft Entra, Google, a hosting service).

## What it does

* The sign-in page shows **Log in with *name***. Zäme never creates a login from it: a login is
  *linked* to one account at the service. Roles, permissions, the member record and two-factor
  login stay in Zäme (with two-factor on, Zäme still asks for the code).
* A member links or unlinks under **My data** (own password and second factor first). A hosting
  service links the logins of its instances itself. Optionally **link by e-mail**: the first
  sign-in links automatically if the service confirms the address and exactly one active login has it.
* Optionally **password login off** for linked logins; logins without a link keep their password.
  Invitation links of linked logins lead to the service; the Zäme password is then an optional
  emergency step (not offered with password login off).
* Signing out also signs out at the service (RP-initiated logout); back-channel logout ends the
  Zäme session.
* **Test the connection** checks discovery, keys and the stored secret. **Remove the login
  service** brings back password login; the links are kept.

## Who can use it

* Setup: `settings.manage` (administrator), page *Administration → Login with OpenID Connect*;
  saving needs the own password and second factor.
* Or the operator (`ZAEME_OIDC__ISSUER`, `__CLIENT_ID`, `__CLIENT_SECRET` …, wins) or a hosting
  service (`PUT /api/instance/oidc`, see [HOSTING.md](../../../../../docs/HOSTING.md)). Both are shown
  read-only, and the module cannot be switched off on the *Modules* page then.
* Linking: each login with a password, for itself.

## Settings

Issuer (exactly as in `/.well-known/openid-configuration`), client ID, client secret (empty for a
public client, PKCE only), button label, scopes (default `openid email profile`), token endpoint
authentication (`client_secret_basic`, `client_secret_post`, none), link by e-mail, password login.
At the service register: Authorization Code with PKCE S256; redirect URI `https://<instance>/login/oidc`;
post-logout URI `https://<instance>/`; optional back-channel logout URI
`https://<instance>/api/auth/oidc/backchannel-logout`. Needs `ZAEME_BASE_URL`.

## Data

All in `.zaeme/` (never committed, mode 0600): `oidc.json` (the client; secret encrypted with the
instance's `secret_key`), `oidc-links.json` (login → member ID, issuer, `sub`), `oidc-pending.json`
(started logins: hashed state, 10 minutes, used once), `oidc-sessions.json`, `oidc-cache.json`
(discovery and keys). Events `oidc-linked`, `oidc-unlinked`, `oidc-configured`, `oidc-removed`.
DSG export: the linked account. Deleting a member removes the link; after a restore from a backup
the service is connected again.

## Limits

* ID tokens signed with RS256, PS256 or ES256 only (HS256 only if the operator allows it).
* https only and no private networks, unless the operator allows them (`ZAEME_OIDC__ALLOW_HTTP`,
  `__ALLOW_PRIVATE`); redirects from the service are never followed.
* A login without a password cannot link or unlink itself: an administrator creates a reset link.

## Code

`backend/src/zaeme/modules/oidc/` (`core.py`, `client.py`, `api.py`), `frontend/src/modules/oidc/`.

User guide: [Login with OpenID Connect](../../../../../docs/FEATURES.md#login-with-openid-connect)
