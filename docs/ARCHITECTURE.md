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
| backend | `backend/` | Python package `zaeme`: the core (`core/`), the optional modules (`modules/<key>/`), the JSON API (`api/`), the CLI (`zaeme init/serve/demo/check/migrate/adduser/reset-password/import-members/archive-invoices/modules`). |
| worker | `worker/` | Python package `zaeme_worker`: runs queued and scheduled jobs (git push, e-mail, archiving PDFs, housekeeping). |
| frontend | `frontend/` | Single-page app in Solid 2 + TypeScript, built with Vite. Caddy serves it and proxies `/api`. |

In one sentence: the web page asks the API, the API checks permissions and writes each change as
one git commit into a folder of plain files, and the worker does the slow jobs in the background.

What each part does for the user is in the [feature guide](FEATURES.md); the core and every module
have a README with their data, permissions and jobs: [core](../backend/src/zaeme/core/README.md),
modules in `backend/src/zaeme/modules/<key>/README.md` (listed in [README.md](../README.md)).

## Data

Everything an association owns is plain files in a git repository (`/data` in the containers):
members (`members/M0001.yaml`), logins (`access/users.yaml`), the beancount ledger
(`ledger/`), receipts and archived letters (`documents/<year>/`), `settings.yaml`, each module's
records in its own folder (`groups/`, `expenses/` …; see the module READMEs), and an append-only
event log `log/<year>.jsonl` for things that are not bookings (reminders sent, e-mails delivered,
applications, two-factor on or off), with member IDs only.

Every change is **one commit** (`DataRepo.write`, `ctx.write()` in the API), authored by the
logged-in person and rolled back completely if anything fails. Writes are locked across processes
(API and worker). That history is the audit trail the law asks for (GeBüV, Art. 957a/958f OR; see
[RESEARCH.md](RESEARCH.md)).

The ledger is append-only: entries are never edited or deleted, a correction is a reversal
(`ledger.reverse()`). Invoice and claim states are not stored: they are derived from the bookings
(`kind` and link keys in the meta).

`.zaeme/` inside the data directory is local machine state, never committed: the session key, the
write lock, the job queue, uploads waiting for confirmation, push status, two-factor secrets,
token hashes, calendar-feed links, the CalDAV/CardDAV and OIDC connections (secrets encrypted with
a key derived from the session key), sync state and, for `smtp.dry_run`, the mail outbox.

### Reads and caching

There is no cache across requests apart from the ledger index and the parsed record files, both
checked against each file's stat (path, inode, mtime, size, ctime). Within one API request or one
worker job (`repo.settings_scope()`), `settings.yaml` and the event log are parsed once and the
ledger files checked once; the request keeps the ledger state it saw first. Writes, ledger and
event-log appends and settings saves drop what they change, so a request sees its own writes. The
worker keeps one `Ledger` per pass (`ledger.shared()`, `Ledger.of(repo)`) and renders archive PDFs
before taking the write lock (`repo.ahead()`, thrown away when HEAD moved meanwhile).

beancount's own pickle cache is switched off when `core/ledger.py` is imported: it would be
committed with every booking, could serve old entries and would unpickle what a `git pull` brings.
`.gitignore` excludes `.*.picklecache`; an older data directory loses a committed pickle in a
commit of its own at its next write.

There is deliberately no cache or index service (Redis, a search engine): it would still have to
check the files to notice hand edits, `git pull` and rollbacks, would cost RAM and a container per
instance, and a shared one would put several associations' member data in one place. At the sizes
Zäme is built for (a few thousand members and transactions) reads stay fast by avoiding needless
work: one member is looked up with `members.get()`, never by loading all of them.
`scripts/bench.py` measures the read paths on synthetic data; `backend/tests/test_reads.py`
counts the work.

### Record files: YAML

The files people may open and edit (members, logins, module records, `settings.yaml`, the budget)
are YAML. Core and modules read and write them only through `DataRepo.read_data` / `write_data`
(`remove_data`, `has_data`, `data_files`), which use `core/datafile.py`. A module names its record
files in its descriptor (`records`, glob patterns such as `donors/D*`) so the migration finds them.

* **Comments survive.** A write loads the file with ruamel.yaml in round-trip mode (YAML 1.2) and
  changes keys in place: hand-written comments, key order and blank lines stay, also for list items
  that stay (matched by `id` or value). A new file gets `id` first (then `key`, `number`, `name`,
  `title`, `first_name`, `last_name`, `status`), the other keys alphabetically. Output is block
  style, Unicode as it is, multi-line text as `|` blocks, no anchors, a trailing newline. Every
  write reads its output back and must get the same data.
* **No implicit typing.** Reading gives plain dicts, lists, text, whole numbers, decimals,
  true/false and null. A value is a bool only for `true`/`false`, null for `null`/`~`/empty, a
  number only when written like a JSON number; everything else stays text (`NO`, `yes`, `12:30`,
  `2026-03-01`, `0123`). Records without numbers (members, donors, households, inventory) read
  numbers as text too; the budget reads everything as text. Writing quotes every text another YAML
  reader would take for something else. Object-building tags, `!!binary`, `!!timestamp`, `!!set`,
  anchors, aliases and duplicate keys are refused.
* **A broken file** is a `UserError` naming file and line (a 422 in the API, never a 500).
* **Speed.** Reading uses PyYAML's safe loader with libyaml; ruamel.yaml (about 10 times slower)
  only runs when a file is written. Parsed files are kept per process, keyed by stat, and every
  caller gets its own copy; a file changed in the last 2 seconds is not kept. The worker drops them
  after each pass. On a laptop, `Members.all()` with 2,000 members takes about 340 ms on the first
  read and 55 ms cached; saving one member about 3 ms.
* **Migration.** Older data directories have `.json` records. `read_data` reads such a file while
  there is no `.yaml` one; writing the record replaces it. `DataRepo.migrate()` converts all of them
  (and an old `zaeme.json` into `settings.yaml`) in **one commit** under the write lock: `zaeme
  migrate <dir>` (`--dry-run` lists them), and automatically when the API and the worker start,
  never in a request. An invalid `.json` file is named and left; a `.json` record next to its
  `.yaml` is an error. History stays readable: `git log -- members/M0004.yaml members/M0004.json`.
* **What stays JSON.** The event log (appended line by line, so a git diff shows exactly the new
  lines), everything in `.zaeme/` (machine state), the provider's `state.json` (for programs) and
  the personal data export `/api/me/export.json` (Art. 25 DSG, a download for other programs).

## Backend

* `core/`: what every association needs. `repo.py` (files, git, lock), `datafile.py` (YAML),
  `ledger.py` (beancount), `members.py`, `auth.py` (roles, permissions, invitations, password
  hashes), `totp.py` (two-factor, RFC 6238), `qr.py` (Swiss QR bill), `pdf.py` (A4 letters, fonts in
  `zaeme/fonts/`), `images.py` (receipt photos), `events.py`, `settings.py`, `jobs.py`, `errors.py`
  (`UserError` → 422), `setup.py` (a new association), `projects.py`, `pain001.py` (payment files),
  `provider.py`, `dav.py`, `davclient.py`, `secretbox.py`, `i18n.py`, and the module registry
  (`modules.py`, `descriptor.py`, `module_settings.py`). Details:
  [core README](../backend/src/zaeme/core/README.md).
* `modules/<key>/`: one package per optional module: `module.py` (descriptor), `core.py` (logic),
  `api.py` (router behind `module("<key>")`), `tasks.py` (job handlers), `hooks.py` (core hooks),
  and a `README.md`. Modules import from `core/` and from the modules they build on; `core/` never
  imports a module at load time. Code that uses another module asks `ctx.has("<key>")` first (bank
  matching looks at invoices only while `invoices` is on).
* `api/`: `create_app()` wires the middlewares (language before session, security headers), the
  core routers in `api/routes/` and every module's routers from the registry
  (`api/module_routes.py`). Handlers are thin: check the permission, call the core inside
  `ctx.write(...)`, return JSON from `api/serialize.py`: money as strings with two decimals, dates
  as ISO strings, labels translated. Anything that is not a `UserError` is a 500 and logged.
* `api/schemas.py` and the models next to each route are the API contract: every JSON route has a
  `response_model`, every JSON write a pydantic request model (uploads are multipart forms). In the
  tests `schemas.STRICT` is on: an undeclared key is an error. `api/openapi.py` prints the OpenAPI
  schema; `scripts/api-types.sh` generates `frontend/src/api-types.ts` from it.
* `config.py`: instance configuration (pydantic-settings): `ZAEME_*` variables (nested with `__`) >
  `.env` > `config/zaeme.yaml` > defaults. Association data never goes here, secrets never into the
  data repository.

## Security model

* **Session.** `POST /api/auth/login` sets a signed, httpOnly cookie (`SameSite=Strict`, `Secure`
  with an https `base_url`). A new password ends other sessions. Two-factor login is optional:
  with it on, the session is complete only after a valid code or recovery code.
* **CSRF and origin.** Every non-GET request needs `X-CSRF-Token` from `GET /api/session`. The API
  sends no CORS headers, so only the app on the same origin can call it. No writes in GET handlers.
* **Permissions** are checked per route (`require("finance.write")` …); a plain member reaches only
  their own data. The SPA only hides what the API already forbids. Tests cover the 403s.
* **API tokens** (module `tokens`): `Authorization: Bearer` stands for the creator's login on GET
  routes declared with `require(<permission>)` or `reader(<permission>)`, limited to the token's
  scope; every other route answers 403, so a token never writes. Only hashes are stored.
  [tokens README](../backend/src/zaeme/modules/tokens/README.md).
* **OpenID Connect** (module `oidc`): Zäme is a generic relying party (Authorization Code with
  PKCE, state, nonce). Because the cookie is `SameSite=Strict`, the provider redirects to the SPA
  page `/login/oidc`, which posts code and state same-origin. OIDC never creates logins; it links
  existing ones. [oidc README](../backend/src/zaeme/modules/oidc/README.md), operator side in
  [HOSTING.md](HOSTING.md#login-with-openid-connect-the-service-as-login-provider).
* **Public routes** without login: the membership application (`/api/apply`), event sign-up
  (`/api/public/events`) and, read only, a public event's TWINT codes (`/api/public/twint`). The
  forms need the session's CSRF token and a signed
  form token that must be a few seconds old, drop what fills a honeypot field, and are rate limited
  per address.
* **Outgoing network** (CalDAV/CardDAV, OIDC) goes through the rules of `core/davclient.py`: https
  only, every resolved address checked (no private, loopback or link-local targets unless the
  operator allows them), no redirects to other hosts, timeouts, a size cap.
* **Headers.** The API answers with `default-src 'none'`; Caddy gives the app a strict CSP without
  inline scripts or styles. No external services, CDNs or tracking.

## Worker and jobs

Jobs are JSON files in `.zaeme/jobs/queue/`. The worker claims one by renaming it (atomic, so two
workers never run the same job), then moves it to `done/` or back to the queue with exponential
backoff (30 s … 1 h, 6 attempts, then `failed/`). Scheduled jobs (housekeeping hourly, push retry
every 15 minutes, the modules' schedules) are queued by the worker itself. No Redis, no database:
the queue lives on the data volume. The API queues a `push` after each commit when auto-push is
on; *Daten & Backup* shows waiting and failed jobs. The loop touches a heartbeat file after every
job and pass; `zaeme-worker --health` fails when it is older than five minutes.

Anything slow or retried is a job, never a thread in the API. E-mail is one: the API composes the
text and queues a `mail` job; the worker renders attachments, sends over SMTP and notes the
delivery; a delayed `mail-log` job commits the notes into the event log, one commit per batch. PDFs
are rendered on request with ReportLab; only the originals of issued letters are archived as
vouchers by worker jobs ([invoices README](../backend/src/zaeme/modules/invoices/README.md)).

Core jobs are in `worker/src/zaeme_worker/tasks.py`; a module's jobs in its `tasks.py`, named with
their schedules in its descriptor. Jobs of a switched-off module are not scheduled and queued ones
are dropped; a job of a module that is not installed (or failed to load) waits in the queue
(`JobQueue.defer()`, an hour) until the module is back.

**Providers.** Servers outside Zäme are reached only through a provider (`core/provider.py`): the
module `addressbooks` builds the desired state (groups, accounts, list addresses, address books,
calendars) and the job `provider-sync` hands it over; unchanged states are skipped. The providers
are `none`, `files` (a folder) and `dav`, a plain CalDAV/CardDAV client of any standard server.
Git stays the source of truth: the server gets a one-way projection, and Zäme owns only what it
wrote there. Network calls run only in the worker. Mail goes out by SMTP only; Zäme reads no
mailbox. [addressbooks README](../backend/src/zaeme/modules/addressbooks/README.md), operator
settings in [HOSTING.md](HOSTING.md#operations).

## Modules and the registry

Members and bookkeeping are core; everything else is a module. Each is described by one `Module`
object (`core/descriptor.py`): key, labels, `requires`, permissions, job kinds and schedules,
routers, record files, settings model, hooks, all code as import strings resolved on first use.
The built-in modules have theirs in `zaeme/modules/<key>/module.py` (listed in `core/modules.py`
`BUILTIN`); external ones are Python packages with an entry point in the group `zaeme.modules`.
The API and the worker call `modules.activate(config)` at start: the built-ins, then the external
modules the operator allows. An external module that breaks a rule is kept as *broken* with the
reason and stays off; the rest of the app works.

The board chooses the modules (`modules:` in `settings.yaml`); data directories without it keep
everything on. Switching off returns 404 on the module's routes but deletes nothing.

Core acts for the modules through **hooks** where law or privacy make it core's duty:
`personal_data` (DSG export), `delete_blockers`, `forget_member` and `keep_until` (deleting a
member after the retention period, in one commit), `reverse_guard` and `ledger_links` (a storno),
plus `after_write` and `housekeeping`. The duty hooks run also while a module is off: its data is
still there.

In the SPA, an external module's frontend is copied into `src/modules/external/<key>/` before the
build (`zaeme modules frontend`) and collected by `src/moduleRegistry.ts`: one bundle, same origin,
CSP unchanged. It fills core's slots (`components/ModuleSlots.tsx`), each inside its own error
boundary. How to write one, and its exact API: [MODULES-AUTHORS.md](MODULES-AUTHORS.md).

## Frontend

* `src/api.ts`: fetch wrapper (CSRF header, `ApiError` with the server's translated message, 401 →
  login), typed from `src/api-types.ts`: `api.get("/api/groups/{key}", { key })` fills the
  placeholders and returns the route's answer type; `api.post(path, body, params)` checks `body`
  against the route's request model; `Model<"Invoice">` names a model.
* `src/session.ts`: who is logged in, permissions, `/api/meta` cached per language.
* `src/pages/` (core) and `src/modules/<key>/` (a module's pages, wrapped in `gate("<key>", Page)`
  in `src/routes.ts`): one component per page. Data comes from `useData(() => api.get(...))`, an
  async memo that reloads when route parameters or the language change; `refresh()` after a write.
  Forms are uncontrolled HTML forms read with `FormData` (`fields(form, …)`, `checked(form, …)`).
  Every write goes through `useSubmit` / `useAction` (`components/ui.tsx`: busy state, double-click
  guard, confirm, error flash).
* `src/components/`: `Layout.tsx`, `ui.tsx`, `ModuleGate.tsx`, `ModuleSlots.tsx`, `Logo.tsx`.
* `src/styles/app.css`: one stylesheet with light/dark mode and print layouts.

## Languages

German is the source language; French, Italian and English are translations
(`frontend/src/locale/{fr,it,en}.json`, checked by `npm run i18n`; API texts in
`backend/src/zaeme/locale/`, checked by `python -m zaeme.core.i18n`). The language is chosen per
person: `?lang=` > cookie `zaeme_lang` (shared by SPA and API, so server messages match the UI) >
the browser's Accept-Language > the association's default > German. Git commit messages, CLI and
worker output stay German.
