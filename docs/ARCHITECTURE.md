# Architecture

Zäme runs as three small processes around one data directory. Each association gets its own
instance: its own containers, its own data volume, its own logins.

```
browser ──► frontend (Caddy) ──/api/*──► backend (FastAPI) ──┐
            serves the SPA                JSON API, login     ├──► /data  (git repository)
                                          worker (jobs) ──────┘
```

| Part | Directory | What it does |
|---|---|---|
| backend | `backend/` | Python package `zaeme`: the core for members and bookkeeping (`core/`), the optional modules (`modules/<key>/`), the JSON API (`api/`), the CLI (`zaeme init/serve/demo/check/migrate/adduser/reset-password/import-members/archive-invoices`). |
| worker | `worker/` | Python package `zaeme_worker`: runs queued and scheduled jobs (git push with retries, e-mail, archiving issued invoices and reminders, finalising resignations, cleaning up uploads). |
| frontend | `frontend/` | Single-page app in Solid 2 + TypeScript, built with Vite. Caddy serves it and proxies `/api`. |

## In plain words

Imagine the association's **big binder** in a cupboard.

1. **The binder (data directory + git).** Everything is plain files: one file per member, the
   account book, the settings. The binder has a magic rule: every change gets a **stamp with the
   date and who did it** (a git commit). Nobody can secretly tear out a page. A mistake is fixed
   by writing a new line that cancels it (a reversal), exactly as Swiss law wants.
2. **The account book (beancount ledger).** Money only ever gets **new lines**, never rubbed out.
   Whether an invoice is "paid" is not written anywhere: the app works it out from the lines.
3. **The librarian (backend API).** You never touch the binder yourself, you ask the librarian.
   She first checks **who you are and what you may see**: a member sees only their own page, the
   treasurer sees the money. Then she reads or writes the binder for you, one stamped change at a
   time.
4. **The helper in the back room (worker).** Slow jobs go to the helper so the librarian never
   keeps you waiting: sending e-mails, printing piles of invoice PDFs, pushing the binder to the
   backup. They wait on a to-do list (the job queue) and get done one by one.
5. **The shop window (frontend).** The web page you click around in. It only shows things and
   asks the librarian. If the window hides a button, the librarian would still say "no" anyway:
   the window is never the real lock.
6. **Lego add-ons (modules).** Members and bookkeeping are always there. Everything else snaps on
   or off: invoices, reminders, bank import, e-mail, applications, groups, budget, expenses,
   general assembly, households, donations, inventory, documents. Switching one off hides it but never throws data away.
7. **Languages.** Everything is written in German first, then translated into French, Italian
   (not yet reviewed by a native speaker) and English.
8. **The box it ships in (Docker).** Librarian, helper and shop window are packed together, so
   every association runs its own copy.

In one sentence: the web page asks the API, the API checks permissions and writes stamped changes
into a git folder of plain files, and the worker does the slow jobs in the background.

## Data

Everything an association owns is plain files in a git repository (`/data` in the containers):
members as YAML (`members/M0001.yaml`), logins in `access/users.yaml`, the ledger as beancount, receipts under `documents/`, settings in
`settings.yaml`, groups with their messages and meetings under `groups/<key>/` (`group.yaml`, `messages/<id>.yaml`, `meetings/<id>.yaml`), the budget per
fiscal year in `budget/<year>.yaml`, expense claims in `expenses/<id>.yaml`, general assemblies in `assembly/<id>.yaml` (their
invitations and minutes under `documents/<year>/assembly/`), households in `households/<id>.yaml`, external donors in `donors/<id>.yaml` (the donations themselves are bookings), inventory items with their loans in `inventory/<id>.yaml`, association documents with all their versions under `documents/association/<id>/` (`document.yaml`), events with their sign-ups in `events/<id>/` (`event.yaml`, `signups.yaml`), and an append-only event log in `log/<year>.jsonl` for things that are not
bookings (reminders sent, e-mails delivered, circulars, applications, two-factor login switched on
or off), referring to members by ID only. Custom member fields are defined in `settings.yaml`
(`member_fields`) and stored in each member file under `custom`. Every change is **one commit** (`DataRepo.write`), authored by the logged-in
person, and rolled back completely if anything fails. That history is the audit trail the law asks
for (GeBüV, Art. 957a/958f OR). See [RESEARCH.md](RESEARCH.md).

beancount's own load cache (a pickle next to `main.beancount`, written by default once a load
takes a second) is switched off when `core/ledger.py` is imported: it would be committed with every
booking, served old entries after a new `years/<year>.beancount` include and unpickled what a
`git pull` brings. `.gitignore` excludes `.*.picklecache`; an older data directory gets the line and
loses a committed pickle in a commit of its own at its next write.

There is no cache across requests apart from the ledger index and the parsed record files (see
"Record files: YAML" below), both checked against the files' stat (path, inode, mtime, size, ctime). Within one API request or one worker job
(`repo.settings_scope()`), `settings.yaml` and the event log are parsed once and the ledger files
are checked once; the request keeps the ledger state it saw first, even while another thread
reloads the shared `Ledger`. A write (at its start and end, also after a rollback), an append to
the ledger or the event log and a settings save drop what they change, so a request sees its own
writes. The worker keeps one `Ledger` per pass (`ledger.shared()`, `Ledger.of(repo)`), renders
archive PDFs before taking the write lock (`repo.ahead()`, thrown away when HEAD moved meanwhile)
and checks the queue's `unique` flag by file name. `scripts/bench.py` measures the read paths on
synthetic data (by hand, not in `scripts/check.sh`); `backend/tests/test_reads.py` counts the work.

There is deliberately no separate cache or index service (Redis, memcached, a search engine): it
would still have to check the files' stat to notice hand edits, `git pull` and rollbacks, so it
would add no correctness, only RAM and a container per instance, it would be empty after every
restart, and a cache shared by several instances would put several associations' member data in
one place. At the sizes Zäme is built for (a few thousand members and transactions) the reads stay
fast by avoiding needless work instead: one member is looked up with `members.get()`, never by
loading all of them, and the event log and settings are parsed once per request.

### Record files: YAML

The files people may open and edit (members, logins, the modules' records, `settings.yaml`, the
budget) are YAML. Core and modules read and write them only through `DataRepo.read_data` /
`write_data` (`remove_data`, `has_data`, `data_files` for listings), which use `core/datafile.py`;
no module picks a file format itself, and a module names its record files in `core/modules.py`
(`Module.records`, glob patterns such as `donors/D*`) so the migration below finds them.

* **Comments survive.** A write loads the existing file with ruamel.yaml in round-trip mode (YAML
  1.2), changes, adds and removes keys in place and writes it back: a hand-written `# …` comment,
  the key order and blank lines stay (a comment above a key stays above it when a key before it is
  removed or a new key is inserted). In a list, the items that stay keep their comments when items
  are added, removed or changed (matched by `id` or by value), and the comment lines after the last
  item, which introduce the next key, stay where they are. A new file gets `id` first (then `key`, `number`, `name`,
  `title`, `first_name`, `last_name`, `status`), the other keys in alphabetical order. Output is block style, Unicode
  as it is, multi-line text as `|` blocks, no anchors or aliases, always a trailing newline. Every
  write reads its own output back and must get the same data (else it is written without `|`
  blocks, and a value that still does not come back is a bug, never a silently changed file).
* **No implicit typing traps.** Reading gives plain dicts, lists, text, whole numbers, decimals,
  true/false and null, nothing else. A plain value is a bool only for `true`/`false`, null for
  `null`/`~`/empty, a number only when it is written like a JSON number (`12`, `-3`, `1.5`, not
  `0123`, `1_000`, `0x1F`, `.inf`); everything else stays text: `NO` (Norway), `yes`, `12:30`,
  `2026-03-01`. Files without numbers (members, donors, households, inventory) read numbers as text
  too, so `house_no: 12` typed by hand is "12"; the budget reads everything as text. Writing
  quotes every text that a YAML 1.1 or 1.2 reader (another tool, PyYAML) would take for something
  else: `'NO'`, `'0123'`, `'12:30'`, `'yes'`, `'2026-03-01'`. Tags that build objects
  (`!!python/…`), `!!binary`, `!!timestamp`, `!!set`, anchors and aliases (an alias bomb) and
  duplicate keys are refused.
* **A broken file** (a typo in a hand edit) is a `UserError` naming the file and the line
  (`members/M0004.yaml, Zeile 12: kein gültiges YAML (…)`), a 422 in the API, never a 500.
* **Speed.** Reading uses PyYAML's safe loader with its libyaml C parser and the rules above
  (PyYAML stays a dependency for the instance configuration file anyway); ruamel.yaml (pure
  Python, about 10 times slower) only does the round trip when a file is written. Parsed files are
  kept per process, keyed by the file's path, mtime, ctime, size and inode: a file is parsed again
  only after it changed (any write by the API, the worker, `git`, or a hand edit), and every caller
  gets its own copy. A file changed in the last 2 seconds is not kept (an in-place edit within one
  timestamp tick could keep its stamp). The worker drops the parsed files after each pass. Measured
  on a laptop (`Members.all()`, 26 Nov 2026):

  | | demo (6 members) | 2,000 members |
  |---|---|---|
  | JSON before (parse only) | – | 30 ms |
  | YAML, first read (libyaml) | 1 ms | 310–370 ms |
  | YAML, unchanged files (cache) | 0.15 ms | 55 ms |
  | YAML without libyaml (pure-Python PyYAML, for comparison) | – | 1.5 s |
  | ruamel.yaml round-trip load (for comparison) | – | 3.3 s |

  `access/users.yaml` with 2,000 logins (530 KB): 80 ms first read, 2 ms cached, 2.4 s to save
  (round trip of the whole file; logins change rarely). Saving one member: 3 ms.
* **Migration.** Older data directories have `.json` records. Until they are
  converted, `read_data` reads the `.json` file when there is no `.yaml` one (a write of such a
  record writes the `.yaml` file and removes the `.json` one in the same commit). `DataRepo.migrate()`
  converts all of them in **one commit** "Datenformat: JSON-Dateien in YAML umgewandelt", under the
  write lock: `zaeme migrate <dir>` (`--dry-run` lists them), and automatically when the API
  (`create_app`) and the worker start, never in a request. An old `zaeme.json` becomes
  `settings.yaml` in the same commit. A `.json` file that is not valid JSON is named and left; a
  `.json` record next to its `.yaml` is an error naming the file (delete the old one: its content is
  in the YAML file and in git). The history of a record stays readable across the conversion:
  `git log -- members/M0004.yaml members/M0004.json` (the member, household and inventory pages
  ask git for both names).
* **What stays JSON, and why.** The event log `log/<year>.jsonl`: append-only, one event per line,
  written by appending (no rewrite of the file), read line by line and prefiltered as text, and a
  git diff shows exactly the new lines; YAML is neither line-oriented nor appendable. Everything in
  `.zaeme/` (sessions' key, job queue, token hashes, two-factor secrets, DAV connection, sync
  state): local machine state, never committed and not meant for editing. The provider folder
  (`state.json` for the hosting service) is an interface for programs. The personal data export
  (`/api/me/export.json`, Art. 25 DSG) is an API download for other programs and stays JSON; a
  YAML variant would not help a member, who reads the same data on *Meine Daten*.

`.zaeme/` inside the data directory is local and never committed: the session key, the write
lock, the job queue, bank uploads waiting for confirmation, the last push status, the hashed
private calendar-feed links, the two-factor secrets and recovery codes (`totp.json`), the hashes
of the API tokens (`tokens.json`, module `tokens`), the last provider sync (`provider-sync.json`,
module `addressbooks`; the `files` provider writes to `.zaeme/provider/` by default), the
connection to a CalDAV/CardDAV server (`dav.json`, mode 0600, the password encrypted with a key
derived from the session key), its last test (`dav-check.json`) and what Zäme wrote there
(`dav-sync.json`), the worker's
schedule state and, for `smtp.dry_run`, the mail outbox.

## Backend

* `core/`: what every association needs. `repo.py` (files + git + lock), `ledger.py` (beancount,
  append-only, invoices derived from bookings), `datafile.py` (record files as YAML: round trip,
  typing rules, read cache), `members.py`, `auth.py` (roles, permissions,
  invitations, password hashes), `totp.py` (two-factor login, RFC 6238), `qr.py` (Swiss QR bill),
  `pdf.py` (A4 letters, fonts bundled in `zaeme/fonts/`), `images.py` (receipt photos shrunk on
  upload), `events.py`, `settings.py` (validation of `settings.yaml`), `jobs.py` (file job queue),
  `errors.py` (`UserError`, shown to the user as 422), `setup.py` (a new association), `chart.py`,
  `util.py`, `i18n.py`, `modules.py`, the registry of the optional modules (with
  `descriptor.py`, the `Module` type), and `module_settings.py` (a module's settings namespace).
* `modules/<key>/`: one package per optional module (`invoices`, `reminders`, `bank`, `mail`,
  `applications`, `groups`, `budget`, `expenses`, `assembly`, `households`, `donations`, `inventory`, `documents`, `employment`, `oidc` …): `core.py` its logic, `api.py` its router (behind `module("<key>")`),
  `tasks.py` its worker job handlers. `bank/core.py` parses and matches camt files,
  `invoices/archive.py` keeps invoice and reminder PDFs as sent, `mail/circulars.py` picks the
  recipients of a circular (status, category, group, opt-out), `groups/ical.py` writes RFC 5545,
  `budget/api.py` adds the budget columns to the annual accounts (the finance route asks `ctx.has("budget")`),
  `core/pain001.py` writes the pain.001 payment file (SPS) for approved expense claims and booked payslips,
  `employment/core.py` computes payslips (pure, `Decimal`) from the yearly rates of `employment/rates.py`,
  `assembly/core.py` plans general assemblies, checks the notice period and the majority rules
  (Art. 64–67 ZGB) and keeps invitation and minutes as Markdown documents; it reuses the date
  helpers of `groups` without needing that module (the calendar feed and the mail attachment ask
  `modules.enabled(...)` / import it lazily), `households/core.py` keeps households and plans the
  fee run per household (`invoices/api.py` imports it lazily and uses it while `ctx.has("households")`),
  `donations/core.py` keeps external donors and reads the donations from the ledger (`kind: donation`),
  `donations/receipt.py` draws the yearly donation receipts on the letter layout of `core/pdf.py`,
  `donations/archive.py` issues them (event `donation-receipt` in the event log: number, donor,
  year, date, the donations listed, the receipt it replaces) and the worker job
  `archive-donation-receipts` (`donations/tasks.py`) stores each PDF once under
  `documents/<year>/donations/`, `inventory/core.py` keeps the items and their loans (a loan ends
  with `until`, nothing is deleted; the member page, `/api/me` and the DSG export read them),
  `documents/core.py` keeps the association documents (a new version is a new file `v<n>.<ext>`
  next to the old ones; visibility board or members; the current statutes, which the statutes
  link of the settings and the application form can point to).
  Modules import from `core/` and from the modules they build on, never the other way round
  (exceptions: the core routes that touch a module's data, such as the DSG export).
* `api/`: `create_app()` wires middlewares (language, session cookie, security headers), the
  routers in `api/routes/` (core) and then every module's routers from the registry
  (`api/module_routes.py`). Handlers are thin: check the permission, call the core inside
  `ctx.write(...)`, return JSON from `api/serialize.py`. Money travels as strings with two decimals,
  dates as ISO strings, labels already translated.
* `api/schemas.py` and the models next to each route: the **response model** of every JSON route
  (`response_model=`) and the **request model** of every JSON write (a pydantic body; file uploads
  are multipart forms), the API contract. `api/openapi.py` prints the OpenAPI schema of
  `create_app()` without a server; `scripts/api-types.sh` generates `frontend/src/api-types.ts`
  from it with `openapi-typescript`. In the tests `schemas.STRICT` is on: a key a handler returns
  but its model does not declare is an error, not silently dropped.
* `config.py`: instance configuration from `config/zaeme.yaml`, `.env` and `ZAEME_*` variables
  (pydantic-settings).

### Login and security

* `POST /api/auth/login` sets a signed, httpOnly session cookie (`SameSite=Strict`, `Secure` when
  `base_url` is https). Changing the password invalidates other sessions.
* Two-factor login is offered, never required: with it on, the login answers `totp_required` and
  the session is only complete after a valid code or recovery code. The secrets stay in
  `.zaeme/totp.json`; an administrator can reset them.
* "Forgot password" mails a two-hour, single-use reset link when the `mail` module is on and the
  instance has a public address (`ZAEME_BASE_URL`; `password_reset` in `GET /api/session` tells the
  SPA whether to offer it), and answers the same whether a login exists or not; it is rate limited
  per address and login.
* Every non-GET request needs the header `X-CSRF-Token` with the token from `GET /api/session`.
  The API never sends CORS headers, so only the app on the same origin can call it.
* API tokens (module `tokens`, off by default): `Authorization: Bearer zaeme_…` stands for the
  login that created the token (`api/deps.py`: `login_dep`, `require()`), with only the
  permissions of its scope (`members.read`, `finance.read`) that the login still has. A token
  works on GET routes declared with `require(<permission>)`, and on the read routes that only
  need a login but declare the scope they read with `reader(<permission>)` (invoice view and PDF,
  documents, groups, assemblies, `/api/meta`): there the route's own rules apply, with the token's
  permissions only, never a managing one. Any other method, and the other routes that need just a
  login (`user_dep`, `ctx_dep`), answer 403, so a token never writes and never skips the CSRF
  check. The session cookie of such a request is ignored. A token is tied to its creator's
  password and two-factor state (`tokens.binding()`) and needs an active login with
  `tokens.manage`; a role change that takes that away ends it for good. Only a SHA-256 hash is
  stored (`.zaeme/tokens.json`); creating and revoking are events in the log.
* Login with OpenID Connect (module `oidc`, off by default; configuration in
  [HOSTING.md](HOSTING.md#login-with-openid-connect-the-service-as-login-provider)):
  Zäme as a generic relying party of any standard provider (a hosting service's, or the
  association's own). Authorization Code with PKCE, state and nonce; `POST /api/auth/oidc/start`
  stores the pending login server-side (`.zaeme/oidc-pending.json`, bound to the pre-login session,
  ten minutes, used once). Because the session cookie is `SameSite=Strict`, the provider redirects
  to the SPA page `/login/oidc`, whose same-origin `POST /api/auth/oidc/callback` carries cookie and
  CSRF header. The ID token is checked with PyJWT (RS256/PS256/ES256 from the cached JWKS, `iss`,
  `aud`, `azp`, `exp`/`iat`/`nbf`, `nonce`); discovery, JWKS and the token request run in the API
  request with the network rules of `core/davclient.py` (https, every address checked, no
  redirects, timeouts, size cap). OIDC never creates logins: a login is linked to (issuer, `sub`)
  in `.zaeme/oidc-links.json` (by the member after re-entering the password, by a verified e-mail
  if allowed, or by the hosting service's API); two-factor login is still asked for. The client
  secret is sealed in `.zaeme/oidc.json` (or comes from `ZAEME_OIDC__*`). Logout goes on to the
  provider's `end_session_endpoint`; its back-channel logout removes the session's entry in
  `.zaeme/oidc-sessions.json`, which `Ctx` checks for sessions that came from OIDC.
* Public routes without login: the membership application (`/api/apply`, module `applications`)
  and the event sign-up (`/api/public/events`, module `events`). Both need the session's CSRF
  token, check a signed form token that must be a few seconds old (for events bound to the
  event), drop what fills the hidden honeypot field, and limit stored and refused submissions per
  address (`app.state.apply_limiter`, `event_limiter` and their error limiters). A guest signs off
  with a signed token from the confirmation mail; guests' sign-ups are deleted by the worker
  (`events-cleanup`) a configurable number of days after the event.
* Permissions are checked per route (`require("finance.write")` …); a plain member only reaches
  their own data. Tests cover the 403s.
* The API answers with `default-src 'none'`; Caddy gives the app a strict CSP without inline
  scripts. No external services, CDNs or tracking.

## Worker and jobs

Jobs are JSON files in `.zaeme/jobs/queue/`. The worker claims one by renaming it (atomic, so two
workers never run the same job), then moves it to `done/` or back to the queue with exponential
backoff (30 s … 1 h, 6 attempts, then `failed/`). Scheduled jobs (housekeeping hourly, push retry
every 15 minutes) are queued by the worker itself. No Redis, no database: the queue lives on the
same volume as the data. The API enqueues a `push` after each commit when auto-push is on; the
*Daten & Backup* page shows waiting and failed jobs. The loop touches a heartbeat file in the
container's temp directory after every job and pass; `zaeme-worker --health` (the compose
healthcheck) fails when it is older than five minutes.

E-mail is a job kind too: the API composes the text and queues a `mail` job; the worker renders
the PDF attachment, sends over SMTP (configured per instance, `ZAEME_SMTP__*`) and notes the
delivery locally; a delayed `mail-log` job commits those notes into the event log, one commit per
batch. `smtp.dry_run` writes `.eml` files into `.zaeme/outbox/` instead. A circular is one
`circular` event plus one `mail` job per recipient. PDFs (invoices, reminders, batch print) are
rendered on request with ReportLab; only the original of each issued invoice and reminder is kept,
as a voucher under `documents/<year>/invoices|reminders/` (worker job `archive-invoices`).

New background work becomes a new job kind: core jobs in `worker/src/zaeme_worker/tasks.py`, a
module's jobs in `backend/src/zaeme/modules/<key>/tasks.py`, named with their schedules in the
module's descriptor (`jobs`, `schedules`; handlers get the repository, the payload and the
instance configuration). Jobs of a switched-off module are not scheduled, and queued ones are
dropped; a job whose module is not installed (or failed to load) waits in the queue
(`JobQueue.defer()`, an hour) and runs once the module is back.

Servers outside Zäme are reached only through a **provider** (`core/provider.py`): the module
`addressbooks` builds the desired state (groups with their members and list addresses, accounts
for members with a login, the e-mail addresses those need, one vCard address book per group as
group peers may see it, the board's book of all members, and one calendar per group with its
meetings, plus the assemblies and public events on the all-members calendar) and the job
`provider-sync` hands it over. `Ctx.write()` asks for a sync after each commit (debounced,
only with a provider configured); the worker also schedules it (`provider.sync_every`), and the
provider is skipped when the state's hash is unchanged, except for a full sync once a day. The
providers are `none`, `files` (instance configuration: a folder with `state.json`, `.vcf` and
`.ics` files) and `dav`: Zäme as a plain **CalDAV/CardDAV client** of any standard server
(`core/dav.py`, `core/davclient.py`), connected by an administrator on the page *Kalender und
Adressbücher* or by the operator (`ZAEME_DAV__*`, or a hosting service through
`PUT /api/instance/dav`). It finds the collections as in RFC 6764, writes one resource per card
and event with `If-None-Match` / `If-Match`, deletes only what it wrote and records href, UID and
ETag per resource. Network calls run only in the worker (`dav-check`, `provider-sync`), with
https only, every resolved address checked (no private, loopback or link-local targets unless the
operator allows them), requests only to the configured origins (no redirects to other hosts),
timeouts and a size cap.

Zäme speaks the standards, not a product: nothing in this code is specific to one server. Git
stays the source of truth for member data; address books and calendars on the server are a
one-way projection of it, and Zäme owns only what it wrote there. It writes with one account and
never needs admin rights on a shared server: sharing the collections with members' own accounts
is the server's business (the hosting service's, or the self-hoster's in their server's sharing
settings). Mail goes out by SMTP only (the `mail` module); Zäme does not read a mailbox (no IMAP).

## Modules and the registry

Members and bookkeeping are core; everything else is a module. Each
is described by one `Module` object (`core/descriptor.py`): key, labels, `requires`,
permissions, job kinds with their handlers and schedules, routers, record files, settings
model, hooks, all code as import strings resolved on first use. The built-in modules
have theirs in `zaeme/modules/<key>/module.py` (listed in `core/modules.py` `BUILTIN`).
Modules developed outside the source tree are Python packages with an entry point in the group
`zaeme.modules` ([MODULES-AUTHORS.md](MODULES-AUTHORS.md)). The API and the
worker call `modules.activate(config)` at start: the built-ins, then the external modules the
operator allows (`modules.external` in the instance configuration). An external module that
breaks a rule (import error, wrong API version, reserved or doubled key, a route outside
`/api/<key>`, a write without the CSRF check, a route without login or `response_model`) is kept
as *broken* with the reason: off, shown on the *Module* page, the rest of the app works.

Core acts for the modules through **hooks** where Swiss law or privacy makes it core's duty:
`personal_data` (the DSG export), `delete_blockers`, `forget_member` and `keep_until` (deleting
a member's data after the retention period, in one commit), `reverse_guard` and `ledger_links`
(a storno), plus `after_write` (after each commit, e.g. the provider sync of `addressbooks`)
and `housekeeping`. The duty hooks run also while a module is switched off: its data is still
there. An external module's code imports only `zaeme.module_api` (versioned, `API_VERSION`); its
tests use the test kit `zaeme.testing`, which Zäme's own `conftest.py` uses too. Its API texts
are a translation domain of their own (`i18n.translator(key)`: its catalog, then core's).

In the SPA an external module's frontend is copied into `src/modules/external/<key>/` before
the build (`zaeme modules frontend`) and collected by `src/moduleRegistry.ts`
(`import.meta.glob`): one bundle, same origin, CSP unchanged. It declares its routes and its
entries in core's slots (menu, dashboard, help, *Meine Daten*, the member page, settings) with
`defineModule()` and imports Zäme's surface as `zaeme` (`src/plugin-api.ts`); core renders them
only while the module is on, each inside its own error boundary. Its API types come from its own
routes (`scripts/api-types.sh --module <key>`); core's `api-types.ts` covers the built-ins only.

## Frontend

* `src/api.ts`: fetch wrapper (CSRF header, `ApiError` with the server's translated message, 401 →
  back to the login), typed from `src/api-types.ts`: `api.get("/api/groups/{key}", { key })` takes
  the route as the API declares it, fills the placeholders and returns the route's answer type;
  `api.post("/api/invoices/{number}/payments", body, { number })` checks `body` against the route's
  request model (`Payload<"post", …>`; `FormData` for uploads); `Model<"Invoice">` names a model.
* `src/session.ts`: who is logged in, permissions, `/api/meta` (roles, statuses, field lists,
  categories) cached per language.
* `src/pages/` (core) and `src/modules/<key>/` (pages of an optional module, wrapped in
  `gate("<key>", Page)` in `src/routes.ts`): one component per page; data comes from `useData(() => api.get(...))`, an async
  memo that reloads when route parameters or the language change; `refresh()` after a write.
  Forms are plain HTML forms read with `FormData`; the page turns them into the typed body at the
  call (`fields(form, …)`, `checked(form, …)` in `api.ts`, or an object literal).
* `src/i18n.ts` + `src/locale/{fr,en}.json`: German texts are the keys. `npm run i18n` fails on
  missing translations.
* `src/components/`: `Layout.tsx` (menu bar, error pages), `ui.tsx` (small shared pieces),
  `ModuleGate.tsx` (`gate()`), `ModuleSlots.tsx` (the external modules' slots), `Logo.tsx` (the
  chained Z; `public/favicon.svg` is the same mark).
* `src/styles/app.css`: one stylesheet with light/dark mode and print layouts (invoice with QR bill,
  annual accounts).

## Languages

The language is chosen per person (DE · FR · IT · EN in the menu bar, cookie `zaeme_lang`), else from
the browser, else the association's default. The SPA and the API read the same cookie, so labels and
error messages from the server match the UI.
