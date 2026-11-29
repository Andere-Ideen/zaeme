# Hosting Zäme for many associations

Zäme is built so that a hosting service can run **one instance per association** behind a shared
proxy, without changing Zäme itself. This page is the contract between such a service (one that
creates, updates and backs up instances) and the open source instance. Self-hosters need only
[One instance](#one-instance) and [Operations](#operations).

## One instance

An instance is the three containers from [compose.yaml](../compose.yaml) (`frontend`, `backend`,
`worker`) plus one data volume. Instances share nothing: separate data, logins, session keys and
processes. A compromised or broken instance cannot reach another one.

```
                ┌─ verein-a.example.ch ─► instance A (frontend :80 → backend, worker, volume A)
proxy (TLS) ────┼─ verein-b.example.ch ─► instance B
                └─ …
```

* The proxy terminates TLS and forwards to the instance's `frontend` container on port 80. Leave
  `ZAEME_DOMAIN` empty so Caddy serves plain HTTP.
* Set `ZAEME_BASE_URL=https://verein-a.example.ch` (secure cookies, links in e-mails). Without it,
  links in e-mails (password reset, invitations, circulars …) are refused on any host but
  `localhost`.
* Set `ZAEME_TRUSTED_PROXIES` to the proxy's address range (e.g. `private_ranges`), so Caddy passes
  the visitor's address on in `X-Forwarded-For`. Without it every visitor seems to come from the
  proxy, and the limits per address (8 failed logins in 15 minutes, 5 applications and 5 "forgot
  password" requests per hour) apply to all visitors together. The proxy must append to
  `X-Forwarded-For` (nginx `$proxy_add_x_forwarded_for`, Traefik's default) or set it.
* The API trusts `X-Forwarded-*` only from `ZAEME_FORWARDED_ALLOW_IPS` (in compose: the private
  ranges of the internal network) and takes the last address outside them as the client.
* The proxy passes the `Authorization` header on unchanged (nginx and Traefik do by default) and
  must not use it for its own authentication on the instance's host: API tokens use it.
* Instance configuration comes from `config/zaeme.yaml` (see
  [config/zaeme.example.yaml](../config/zaeme.example.yaml)), overridden by `.env`, then by
  `ZAEME_*` variables (nested keys with `__`, e.g. `ZAEME_SMTP__HOST`). Secrets go there, never into
  the data. The association's own settings are `settings.yaml` in the data, edited in the app;
  `ZAEME_SEED__*` only fills it on the very first start.
* Give each instance its own random `ZAEME_SECRET_KEY` (or let it generate one in its volume) and
  its own `ZAEME_PROVISION_TOKEN`.

## Endpoints for the service

All on the instance's own address; none of them reveal association data.

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /healthz` | none | `{"status": "ok", "provisioned": bool, "version": "…"}`: liveness, readiness, version |
| `GET /api/instance` | none | public name, default language, languages, version, provisioned, `hosting_api`, `source_url`, `modules` (the allowed external modules: key, package, version, source URL, broken) |
| `POST /api/instance/provision` | `Authorization: Bearer <ZAEME_PROVISION_TOKEN>` | create the association in the empty volume |
| `PUT /api/instance/dav` | same token | connect the association's CalDAV/CardDAV account (or give it a new password) |
| `DELETE /api/instance/dav` | same token | remove that connection (one the board set up itself stays) |
| `GET`, `PUT`, `DELETE /api/instance/oidc` | same token | the instance's OpenID Connect client, when the service is the login provider (secret write-only) |
| `GET /api/instance/oidc/links` | same token | every login linked to a provider account (for reconciliation) |
| `PUT`, `DELETE /api/instance/oidc/links/{login}` | same token | link a login to a provider account, or remove the link |

The provisioning token is never accepted as an API token.

**Versioning.** This contract has a version: `hosting_api` in `GET /api/instance` (now `1`, also
`version` in `GET /api/instance/oidc/links`). New optional fields and new endpoints keep the
version; renaming, removing or changing the meaning of a field raises it.

### Provisioning

```json
{"name": "Turnverein Beispiel", "language": "fr", "first_name": "Anna", "last_name": "Muster",
 "email": "anna@example.ch", "username": "anna", "modules": ["invoices", "groups"]}
```

`modules` is optional: the module keys to switch on (see the module list in
[README.md](../README.md)). Without it, a new association starts with `invoices` only; the board
changes this later in the app. An unknown module or a missing requirement (`reminders` without
`invoices`) is refused with `422`. Optional `oidc`, `oidc_link` and `dav` objects are described
below.

Answer `201`: `{"member_id": "M0001", "username": "anna", "invite_link": "https://…/invite/…",
"invite_needed": true, "password_login": true}`. The service hands the invitation link to the
person (valid 14 days, single use); they set their own password. The service never learns or
stores it. `invite_needed` and `password_login` matter when the service is also the login provider
(below, point 4): `invite_needed: false` means the first login signs in with the provider and does
not need the link to get in; `password_login` says whether it can also have a password.

| Status | Meaning |
|---|---|
| 404 | no `ZAEME_PROVISION_TOKEN` configured: provisioning is switched off |
| 401 | wrong token |
| 409 | the instance already has data |
| 422 | invalid request body |

Instead of the endpoint, `ZAEME_SEED__*` variables create the association on the first start (the
invitation link is printed in the backend log).

### Login with OpenID Connect (the service as login provider)

When the hosting service runs an OpenID provider (one account per person, who may be a member or
board member of several associations), each instance is an ordinary OpenID Connect client of it
(module `oidc`, [README](../backend/src/zaeme/modules/oidc/README.md)). Any provider with
discovery, Authorization Code and PKCE (S256) works. The whole path is automatic; no member has to
do anything on the profile page.

1. **Register a client per instance** at the provider: confidential, Authorization Code with PKCE,
   redirect URI `https://<instance>/login/oidc`, post-logout redirect URI `https://<instance>/`,
   optionally the back-channel logout URI `https://<instance>/api/auth/oidc/backchannel-logout`
   (with `sid` in the logout token). `GET /api/instance/oidc` answers these three addresses, built
   from `ZAEME_BASE_URL`, which the instance needs for OIDC.
2. **Configure the instance**, in the provisioning request (`oidc`) or later:

   ```http
   PUT /api/instance/oidc
   Authorization: Bearer <ZAEME_PROVISION_TOKEN>

   {"issuer": "https://id.example.net/realms/vereine", "client_id": "verein-a", "client_secret": "<secret>",
    "label": "Vereinskonto", "password_login": false}
   ```

   Optional: `scopes` (default `openid email profile`), `label` (the button "Anmelden mit …",
   default the issuer's host), `password_login` (default `true`; `false` refuses the password for
   logins that have a link, while logins without one keep theirs, so nobody is locked out),
   `match_email` (default `false`), `token_auth` (`client_secret_basic`, `client_secret_post` or
   `none`; default by the secret). The `issuer` must be exactly the one in the provider's
   discovery document. The call switches the module on (a commit with the event
   `oidc-configured`, user `hosting`). An empty `client_secret` keeps the stored one for the same
   issuer and client; the secret is stored encrypted in `.zaeme/oidc.json` (keyed by
   `ZAEME_SECRET_KEY`), never returned, never in git or the event log. The board sees the client
   read-only and cannot switch the module off while the service manages it. Answer `200`: the
   state, as `GET` gives it (`configured`, `managed: "hosting"`, `enabled`, `issuer`, `client_id`,
   `secret_set`, the options, the three URIs); `409` before provisioning or while
   `ZAEME_OIDC__ISSUER` is set; `422` for an address Zäme refuses (only https, no private
   addresses unless the operator sets `ZAEME_OIDC__ALLOW_PRIVATE`).
3. **Link the logins**: `PUT /api/instance/oidc/links/{login}` with `{"issuer": "…", "sub": "…"}`
   (the provider's subject of that person). It replaces the login's earlier link and ends the
   OIDC sessions the earlier account started (the same account again ends nothing); `404` for an
   unknown login, `409` when that account is linked to another login (remove that link first),
   `422` for an empty `sub`. Answer: `{"login", "member_id", "issuer", "sub", "linked_at", "by",
   "active"}`. `DELETE …/links/{login}` removes it (`{"login", "unlinked": bool}`) and ends that
   login's OIDC sessions. `GET /api/instance/oidc/links` lists every link (`{"version": 1, "links":
   […]}`, `by`: `hosting`, `member` or `email`) so the service can reconcile. Each change is an
   event (`oidc-linked`, `oidc-unlinked`, user `hosting`, member ID only).
4. **A new association without any password**: the provisioning request may carry the client and
   the first login's account:

   ```json
   {"name": "Turnverein Beispiel", "first_name": "Anna", "last_name": "Muster", "username": "anna",
    "oidc": {"issuer": "https://id.example.net/realms/vereine", "client_id": "verein-a", "client_secret": "<secret>",
             "password_login": false},
    "oidc_link": {"issuer": "https://id.example.net/realms/vereine", "sub": "4f1c…"}}
   ```

   Anna then signs in with the provider. The answer says so with `invite_needed: false` (the
   login is linked to the client from the same request); `invite_link` is always there, so older
   services keep working. What the link does then depends on `password_login`:

   | `invite_needed` | `password_login` | The invitation page shows | For the service |
   |---|---|---|---|
   | `true` | `true` | "Choose a password", as without a provider (no link, or no usable client) | hand over the link: it is the way in |
   | `false` | `true` | "Already linked to *label*" with the button "Log in with *label*" first; setting a Zäme password is a folded, optional emergency step, labelled as only for when the provider fails and for export and moving to self-hosting | the provider is the way in; offer the link as that optional emergency access |
   | `false` | `false` | "Already linked to *label*" and the button only, no password form | the link is not needed; the provider is the only way in |

   "Linked" means: the module is on, the client is usable (its secret can be read), the link is to
   that client's issuer and for the login's own member, the login is active and the member has not
   left, and the instance knows its public address (`ZAEME_BASE_URL`), which the provider's
   sign-in needs. A login with a link that fails one of these while `password_login` is `false`
   can use neither way: its invitation page says to ask the board (and `POST` answers `409`), the
   same as the sign-in page refuses it; fix the client or the link.

   The invitation page reads the link each time it is opened, so it is the same for members the
   board adds later and for an older invitation whose login was linked afterwards (through
   `PUT /api/instance/oidc/links/{login}` or by the member on *Meine Daten*). With
   `password_login: false`, `POST /api/auth/invite/{token}` refuses a password for a linked login
   (`409`): it could never sign in. The link itself stays valid until it expires or until the
   person first signs in with the provider (after Zäme's two-factor code, if that is on); that
   sign-in ends it, in a commit "Einladungslink erledigt (Anmeldung mit OpenID Connect)". With
   `password_login: true` the link stays until it expires or sets the password: for a login without
   a password it is the only way to get the fallback one (changing the password on *Meine Daten*
   asks for the old one). Reset links ("forgot password") behave the same way.

Zäme never creates members or logins from the provider: the board adds members and logins as
usual (the service then links them). Roles, permissions and two-factor login stay Zäme's; with
Zäme's two-factor login on, the code is still asked for after the provider. An inactive login or a
member who has left cannot sign in this way either. Logging out of Zäme sends the browser to the
provider's `end_session_endpoint` (with `id_token_hint` and `post_logout_redirect_uri`); the
provider's back-channel logout ends the Zäme sessions of that `sid` (or every one of the `sub`).
`DELETE /api/instance/oidc` removes the service's client (one the board set up stays); the links
are kept for when it comes back.

#### Configuration sources, network rules and security

The OIDC client comes from one of three sources; the first one that is set wins and the others
are not read:

1. **Instance configuration** (operator): `ZAEME_OIDC__ISSUER`, `__CLIENT_ID`, `__CLIENT_SECRET`,
   `__SCOPES` (default `openid email profile`), `__LABEL`, `__PASSWORD_LOGIN` (default true),
   `__MATCH_EMAIL` (default false), `__TOKEN_AUTH`. It does the same as the endpoint (switch the
   module on with `"modules": [..., "oidc"]` in the provisioning request); the links still come
   through the API. The board sees it read-only.
2. **Hosting service**: `PUT /api/instance/oidc` (above), stored with `managed: hosting`, also
   read-only for the board.
3. **The board** (`settings.manage`, page *Anmeldung mit OpenID Connect*), for self-hosters with
   their own provider: changing or removing it needs the own password and second factor; Zäme
   fetches the discovery document before it saves, so a typo is reported at once.

While the client is managed (instance configuration or hosting service), the board cannot switch
the module off: that would bring back passwords nobody has. `token_auth` is `client_secret_basic`
(default with a secret), `client_secret_post`, or `none` (a public client, PKCE alone).

The network rules are the operator's alone, as for CalDAV/CardDAV: https only (http only to
localhost or with `ZAEME_OIDC__ALLOW_HTTP`), every resolved address checked (no private, loopback
or link-local targets unless `ZAEME_OIDC__ALLOW_PRIVATE`, for a provider in the LAN), the
connection goes to the checked address, TLS verified, no redirects at all, `ZAEME_OIDC__TIMEOUT`
(10 s) and `ZAEME_OIDC__MAX_BYTES` (1 MB). Discovery, the JWKS and the token request run inside
the API request (the login is synchronous), so the **backend** container needs outbound HTTPS to
the provider. Discovery is cached for an hour and the JWKS for a day in `.zaeme/oidc-cache.json`;
a token signed with an unknown `kid` refetches the JWKS, at most once a minute. The discovery
document's `issuer` must equal the configured one exactly; the endpoints may be on other hosts
but each must pass the network rules.

What Zäme checks, so the operator knows what the provider has to deliver:

* **The flow**: Authorization Code with PKCE (S256), state and nonce. The pending login is kept
  server-side in `.zaeme/oidc-pending.json` (under the SHA-256 of the state, bound to the browser's
  pre-login session, ten minutes, used once, at most 500); starts are limited per address and the
  callback like the password login (8 failures in 15 minutes per address).
* **Why the redirect URI is a page of the app**: the session cookie is `SameSite=Strict`, so the
  browser does not send it on the cross-site redirect from the provider. The provider therefore
  redirects to `/login/oidc`, a static page of the SPA, which posts code and state with a
  same-origin request (cookie and CSRF header) to `POST /api/auth/oidc/callback`. The proxy must
  serve that path to the instance like any other app page.
* **The ID token** (validated with PyJWT): signed with RS256, PS256 or ES256 by a key of the JWKS
  (`none` never; HS256 with the client secret only with `ZAEME_OIDC__ALLOW_HS256`), `iss` equal to
  the issuer, `aud` containing the client ID, `azp` equal to it when present and required when
  `aud` names several audiences, `exp`, `iat`, `nbf` valid with 60 seconds of leeway, and the
  pending login's `nonce`. Claims come from the ID token only (no userinfo request).
* **Errors** are shown as one clear message, never the provider's answer (only a standard OAuth
  error code such as `invalid_grant` is named); an unknown account, an inactive login and a member
  who has left all get the same neutral refusal. The log gets the reason, never a token, code or
  verifier.
* **E-mail match** (`match_email`): an account without a link is linked on its first login only
  when the ID token says `email_verified: true` and exactly one active, unlinked login has a member
  with that address.
* **Links** belong to the login *and* its member ID (a new login under an old name never inherits
  a link); they are kept in `.zaeme/oidc-links.json`, removed when the member's data is deleted,
  and part of the member's data export. Members can link and unlink themselves on *Meine Daten*
  (with their password); a login without a password cannot unlink.
* **Back-channel logout** (OIDC Back-Channel Logout 1.0): the provider posts a signed
  `logout_token` to `POST /api/auth/oidc/backchannel-logout` (server to server, no cookie and no
  CSRF token). It is validated like an ID token (signature, `iss`, `aud`, `iat`, the logout
  event, no `nonce`, `sid` or `sub`). Each OIDC login is recorded in `.zaeme/oidc-sessions.json`;
  a logout token removes the matching entries, and the session ends on its next request (also
  during the two-factor step). An entry goes once it has been unused for longer than the
  session's maximum age.

Not supported: front-channel logout, the userinfo endpoint, `private_key_jwt` client
authentication, and more than one provider per instance.

### Calendars and address books (CalDAV/CardDAV)

With the module `addressbooks` on ([README](../backend/src/zaeme/modules/addressbooks/README.md)),
Zäme writes each group's address book and calendar to any standard CalDAV (RFC 4791) / CardDAV
(RFC 6352) server and finds the collections itself (RFC 6764: `/.well-known/caldav`,
`current-user-principal`, the home sets). Zäme is a client with one account; it never needs admin
rights on the server, and nothing in it is specific to one product. The connection comes from one
of three places (the first two are read-only for the board):

* the operator: `ZAEME_DAV__URL`, `ZAEME_DAV__USERNAME`, `ZAEME_DAV__PASSWORD` (optional
  `ZAEME_DAV__CARDDAV_URL`, `ZAEME_DAV__AUTO_CREATE`); the password then never touches the volume;
* a hosting service that runs a groupware server creates an account for the association there and
  hands Zäme the same values an administrator would type in, either in the provisioning request

  ```json
  {"name": "Turnverein Beispiel", "first_name": "Anna", "last_name": "Muster", "modules": ["groups", "addressbooks"],
   "dav": {"url": "https://dav.example.net/", "username": "turnverein", "password": "<app password>"}}
  ```

  or later with `PUT /api/instance/dav` and the body of `dav` (`carddav_url` and `auto_create`,
  default `true`, are optional). Answer `200`: `{"server": "dav.example.net", "connected": true}`;
  `409` before provisioning or while `ZAEME_DAV__URL` is set; `422` for an address Zäme refuses.
  The same call with a new password rotates it; another server or user starts the choice of
  collections afresh. `DELETE /api/instance/dav` ends the connection (`{"server": "",
  "connected": false}`); what Zäme wrote stays on the server;
* an administrator on the page *Kalender und Adressbücher*.

The password is stored in `.zaeme/dav.json` (mode 0600), encrypted with a key derived from
`ZAEME_SECRET_KEY` or `.zaeme/secret_key` (if that key changes, the page asks for the password
again); it is never returned, never in git or the event log (the event `dav-connection-set` has the
host only). With `auto_create`, Zäme creates an address book and a calendar per group (MKCOL /
MKCALENDAR) in the account's home sets; sharing them with the members' own accounts (read-only)
is the server's business (the hosting service's, or the self-hoster's), since only it has admin
rights there.

Network rules, the operator's alone: https only (`ZAEME_DAV__ALLOW_HTTP=true` also allows http://,
which is always allowed to localhost), addresses in private, loopback, link-local
(169.254.169.254) and shared ranges are refused after DNS unless `ZAEME_DAV__ALLOW_PRIVATE=true`
(a Radicale on your LAN), no redirects to another host, `ZAEME_DAV__TIMEOUT` (20 s) per request,
`ZAEME_DAV__MAX_BYTES` (5 MB) per answer. The worker makes all requests, so the **worker**
container needs outbound HTTPS to the server.

**Provider for a folder**: `ZAEME_PROVIDER__KIND=files` writes the same desired state (groups,
accounts, list addresses, address books, calendars) as `state.json`, `.vcf` and `.ics` files into
`ZAEME_PROVIDER__PATH` (default `.zaeme/provider/` in the volume), for checking or a script of
yours; while it is set, nothing goes to a DAV server. `ZAEME_PROVIDER__DOMAIN` is the
association's mail domain for list addresses. The worker syncs shortly after each change, every
`ZAEME_PROVIDER__SYNC_EVERY` seconds (3600) and fully once a day. The files hold members' contact
data: Zäme writes them 0600 and creates its folders 0700, for the worker's user only. A script of
yours running as another user needs a group set up on a folder you lock down yourself.

## Operations

* **Updates**: replace the images; the data format is read backwards-compatibly. Older data
  directories with `.json` records are converted into `.yaml` files when the API and the worker
  start, in one commit "Datenformat: JSON-Dateien in YAML umgewandelt" (by hand: `zaeme migrate
  /data`, `--dry-run` to list them first). A file that cannot be converted is logged with its name
  and read as it is until it is fixed. Run `zaeme check` in the backend container after an update.
* **Smoke test**: before rolling out a new version, `scripts/smoke.sh` builds and starts it as a
  separate compose project (port 18080, throw-away association, no e-mail), waits for the
  healthchecks, checks `/healthz`, `/api/instance`, `/api/session` and the app through Caddy, then
  removes it.
* **Continuous integration**: `.gitlab-ci.yml` runs `scripts/check.sh` (job `check`) on every
  merge request and push to `main`, with the same pinned Python and Node as the images. The job
  `smoke` runs `scripts/smoke.sh` against a `docker:dind` service, by hand or from a pipeline
  schedule (e.g. weekly on `main`). It needs a runner that allows privileged containers
  (GitLab.com's hosted Linux runners do; an own runner also needs `volumes = ["/certs/client"]` in
  its `config.toml`, for the dind TLS certificates).
* **Updating the pins**: the base images are pinned by exact version and digest in
  `docker/*.Dockerfile` (`python:3.13.x-slim-trixie`, also the modules stage of the frontend image,
  `node:24.x-alpine`, `caddy:2.x-alpine`): change tag and digest together, e.g. after `docker
  buildx imagetools inspect python:3.13-slim-trixie`. The Python packages come from
  `docker/constraints.txt`: upgrade them in the `.venv`, run the tests, then `.venv/bin/python
  scripts/pin-python.py` (`scripts/check.sh` fails while the file and the `.venv` differ). The npm
  packages are pinned exactly in `frontend/package-lock.json`. `.gitlab-ci.yml` pins its Node
  (`NODE_VERSION`, `NODE_SHA256` from `https://nodejs.org/dist/v<version>/SHASUMS256.txt`) and
  `docker:<version>-cli` / `-dind` by digest; `backend/tests/test_ci.py` fails when its Python or
  Node differ from the Dockerfiles.
* **Health**: `GET /healthz` (the backend's Docker healthcheck, also through Caddy) and
  `zaeme-worker --health` in the worker container (the compose healthcheck): the worker loop
  touches a heartbeat file after every job and pass; older than five minutes (or ten queue
  intervals) means it hangs. Compose only reports `unhealthy`; restarting on it is up to the
  orchestrator.
* **External modules**: packages developed outside Zäme go into the images through the build
  argument `MODULES_FILE` (compose: `ZAEME_MODULES_FILE` in `.env`), a requirements file pinned
  with hashes (default `docker/modules.none.txt`: none), and must be allowed with
  `ZAEME_MODULES__EXTERNAL`. Details: [MODULES-AUTHORS.md](MODULES-AUTHORS.md#12-for-operators).
* **HSTS**: with `ZAEME_DOMAIN` set, Caddy holds the certificate and sends
  `Strict-Transport-Security: max-age=31536000` on HTTPS answers. Behind the service's proxy
  (`ZAEME_DOMAIN` empty, plain HTTP) Caddy sends none: the proxy should.
* **Backups**: the volume is a git repository. Snapshot the volume, or let the association set a
  private git remote (pushed by the worker; mount an SSH deploy key with write access into `worker`
  and `backend`, Zäme refuses an address with a password or token in it), or fetch `GET /api/admin/data/backup.bundle` with an
  admin login. Restore: `git clone backup.bundle /data`. A bundle or remote with `.json` records
  restores as it is and is converted at the next start.
* **Local state**: `.zaeme/` in the volume (session key, job queue, two-factor secrets, API token
  hashes, CalDAV/CardDAV and OIDC connections) is not in git. After a restore from a git remote or
  bundle alone, two-factor login is off for everybody until they set it up again, API tokens have
  to be created anew and the connections set up again. Snapshot the whole volume to keep it.
* **Hand edits** of record files (`members/M0001.yaml`, `settings.yaml` …) are fine: comments are
  kept when the app saves the file, a broken file is reported with file and line. The API keeps
  parsed files in memory keyed by mtime, ctime, size and inode; an in-place edit that keeps the
  size within the same timestamp tick (only on a file system with coarse timestamps) is the one
  change it could miss, until the next write of that file or a restart.
* **Logs**: all three containers log to stdout. The backend never logs passwords or tokens.
* **E-mail**: SMTP is part of the instance configuration (`ZAEME_SMTP__*`), never of the data.
  Without it the `mail` module cannot be switched on, "forgot password" asks the member to contact
  the board, and everything else works by printing. The sign-in page offers "forgot password" only
  with e-mail and `ZAEME_BASE_URL` set (on a public host the link never comes from the request).
* **API tokens** (module `tokens`, [README](../backend/src/zaeme/modules/tokens/README.md)): other
  programs read the API with `Authorization: Bearer zaeme_…`; failed attempts are limited per
  address like logins. See the proxy rule under [One instance](#one-instance).
* **Resources**: an instance is a Python API, a Python worker and Caddy, all mostly idle (size
  them from your own test). The API must run as a single process (login throttling is in
  memory); the worker is safe next to it.
* **Deleting an association**: stop the instance and remove its volume, after the statutory
  retention period (10 years for the books, Art. 958f OR). Hand the association its data first
  (bundle or volume copy).

## Licence

Zäme is AGPL-3.0-or-later. A service that runs Zäme for others must offer the users the source of
the Zäme version it runs, including its own changes to Zäme (`ZAEME_SOURCE_URL` shows where, in
*Hilfe → Über Zäme* and on `/api/instance`; without it, both link Zäme's own source at the
version that runs, `https://gitlab.com/andere-ideen/zaeme/-/tree/v<version>`). Code that only
talks to the endpoints above (proxy, provisioning, billing, setting up a CalDAV/CardDAV account
and handing it over with `PUT /api/instance/dav`) is a separate program and may be closed. A
**module** is different: it runs inside Zäme's process, so it must be under the AGPL or a
compatible licence and its source is offered to the users as well (see
[MODULES-AUTHORS.md](MODULES-AUTHORS.md#11-releasing)). Keep the service's own closed parts
outside the process, behind the endpoints. This is our reading of the licence, not legal advice.
