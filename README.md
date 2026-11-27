<h1 align="center">
  <img src="docs/assets/wordmark.svg" width="340" alt="Zäme: a Z drawn as a chain of four linked points, the last one red, beside the lettering zäme">
</h1>

<p align="center">
  <strong>Modern, open-source association management built for Swiss <em>Vereine</em>.</strong><br>
  Members, Swiss QR-bills, double-entry bookkeeping, general assemblies, expense claims, donations, and more —<br>
  friendly for volunteer boards on the surface, plain text in one <code>git</code> repository underneath.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-AGPL--3.0--or--later-1d4e5f" alt="Licence: AGPL-3.0-or-later"></a>
  <img src="https://img.shields.io/badge/languages-DE%20%C2%B7%20FR%20%C2%B7%20IT%20%C2%B7%20EN-c8102e" alt="Languages: DE, FR, IT, EN">
  <img src="https://img.shields.io/badge/ledger-beancount%20%2B%20git-1e6b3a" alt="Beancount + git">
  <img src="https://img.shields.io/badge/deploy-Docker%20Compose-1d4e5f" alt="Docker Compose">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#features">Features</a> ·
  <a href="docs/FEATURES.md">Feature guide (EN</a> / <a href="docs/FEATURES.de.md">DE</a> / <a href="docs/FEATURES.fr.md">FR)</a> ·
  <a href="docs/COMPARISON.md">Comparison (EN</a> / <a href="docs/COMPARISON.de.md">DE</a> / <a href="docs/COMPARISON.fr.md">FR)</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/HOSTING.md">Hosting</a> ·
  <a href="site/README.md">Website</a>
</p>

---

## Why Zäme?

*Zäme* ("together" in Swiss German) takes the paperwork out of running a Swiss association — whether you're a music society, sports club, choir, or non-profit — without locking your club's history into a proprietary cloud or charging per member.

* **Built for volunteers, trusted by auditors.** Everyday tasks use simple forms (*income / expense*, one-click fee runs, member self-service), backed by real double-entry [beancount](https://beancount.github.io/) bookkeeping and Swiss KMU accounts.
* **Designed around Swiss law from day one.** Statutory resignation dates (Art. 70 ZGB), member retention periods (Art. 61a ZGB), general assembly notice & majority rules (Art. 64–68 ZGB), self-service data export (Art. 25 DSG), 10-year voucher retention (Art. 958f OR), and tamper-evident history (GeBüV) are built in — see [docs/RESEARCH.md](docs/RESEARCH.md).
* **Every change chained in git.** The logo is a **Z drawn as a chain** (*Kette*): every edit, booking, invoice, and approval is a single git commit authored by the signed-in person, and nothing is ever silently altered or erased.
* **Start simple, grow as you need.** Only members and bookkeeping are mandatory. Nineteen optional modules — from QR-bill invoicing and bank imports to expense claims, households, general assemblies, donations, a small payroll, the inventory, association documents, address books, read-only API tokens, public events with sign-up, TWINT codes, and login with OpenID Connect — can be toggled on or off anytime without deleting data.
* **Zero lock-in, four languages.** Self-host in three small containers (`docker compose up`), back up with `git clone` or a one-click `git bundle`, and switch effortlessly between **German, French, Italian, and English**.

---

## Features

### Members & Self-Service

* **Member register & portal**: Every member can receive their own login via a one-time invitation link (valid 14 days). Plain members can only see and edit their own contact details, view their invoices and QR-bills, export all their personal data (Art. 25 DSG), and declare resignation online with automatic Art. 70 ZGB notice-date calculation.
* **Modern account security**: Optional **two-factor login** (TOTP with authenticator apps and one-time recovery codes) offered to every login, plus self-service *Forgot password?* two-hour reset links when e-mail and the public address `ZAEME_BASE_URL` are configured (the sign-in page offers it only then; the same answer and the same steps for known and unknown logins; the worker creates and sends the link).
* **Login with OpenID Connect** *(module `oidc`, off by default)*: Sign in with the account of any standards-compliant login service (Keycloak, Authentik, Zitadel, Nextcloud, Microsoft Entra, Google …) or of the hosting service that runs the instance — Zäme is a generic client (Authorization Code with PKCE, state and nonce, discovery, ID tokens checked with PyJWT: RS256/PS256/ES256 only). It never creates logins: a login is linked to one account (by the member on *My data* after re-entering the password, optionally by a verified e-mail address, or by the hosting service through its API), roles and two-factor login stay in Zäme. Optionally linked logins can't use their password any more (unlinked ones always can). Signing out reaches the service too (RP-initiated logout), and its back-channel logout ends the Zäme session. Set up by an administrator (own password and second factor), by the operator (`ZAEME_OIDC__*`) or by a hosting service (`PUT /api/instance/oidc`, links via `/api/instance/oidc/links`, and the first login of a new association without any password); the client secret is write-only and stored encrypted outside git. See [docs/FEATURES.md](docs/FEATURES.md#login-with-openid-connect) and, for operators, [docs/HOSTING.md](docs/HOSTING.md#login-with-openid-connect-the-service-as-login-provider).
* **Custom member fields**: Define association-specific fields in *Settings* (instrument, licence number, T-shirt size, …) as text, number, date, or dropdown — each configurable as *board only*, *visible to member*, or *editable by member*, and included in CSV import/export and DSG personal exports.
* **Households & family memberships** *(module)*: Link members living together into a household with one contact person. Fee runs issue a single consolidated invoice per household — categories marked *per household* count once, others once per member. The other members of the household see that invoice read-only on *My data* and the dashboard. Leaving a household preserves history with an end date.
* **Inventory & lending** *(module)*: Keep instruments, costumes, and equipment with serial number, value, and location (`inventory/I0001.yaml`), search and filter them, and export the list as CSV (e.g. for the insurance). Lend an item to a current member with a start date and take it back with a return date; earlier loans stay on the item's page, and retired items (sold, broken, lost) keep their history instead of being deleted. Members see what they have borrowed under *My data*, on the dashboard and in their data export; the board finds it in the menu, sees what is lent out on the dashboard, and manages it with the `inventory.manage` permission.
* **Association documents** *(module)*: Statutes, regulations, minutes, and annual reports under `documents/association/DOK0001/`, each with title, kind, date, and visibility (*board only* or *all members*). Uploading a new version keeps every earlier one with date, file, and uploader (and the git history); members see and download the documents shown to all members (also under *My data*, the newest on the dashboard). The invitations and minutes of the general assemblies are listed read-only next to them. What no longer applies is archived, not deleted. The statutes link in *Settings* can point to the statutes in force, so the online application form links them and each application keeps the link to the version the applicant confirmed. Permission `documents.manage` (board, administrator).
* **Online membership application** *(module)*: Public `/apply` form with built-in spam protection (honeypot, minimum fill time, rate limit — no third-party CAPTCHA or tracking); the board reviews and accepts or rejects applications in one click.

### Bookkeeping & Swiss Finances

* **Plain-text double-entry bookkeeping**: Simple *income / expense* entry backed by [beancount](https://beancount.github.io/) and a Swiss KMU chart of accounts. Receipts are attached to numbered vouchers (uploaded photos are automatically resized to keep the repository lean), and corrections are always reversals (*Storno*), never silent edits.
* **Annual accounts & year-end closing**: Print-ready income statement and balance sheet with prior-year comparison for auditors and the general assembly. Year-end closing locks the fiscal period and tags the git history (e.g. `abschluss-2026`).
* **Projects / cost centres**: Track an event, section, or fund by defining projects under *Bookkeeping → Projects* and tagging entries (`#projekt-<key>`). Projects are also offered in the bank import and when approving an expense claim. Annual accounts break down income, expenses, and results per project (plus "no project", reconciling to the income statement) with CSV export. Wrong projects are corrected via reversal + new entry in one commit.
* **Budget & variance** *(module)*: Enter a fiscal-year budget per income and expense account (or copy last year's) stored in `budget/<year>.yaml`, keeping the ledger untouched while showing budget and variance alongside actuals in the annual accounts.
* **Fee invoices & Swiss QR-bills** *(module)*: Idempotent annual fee runs, Swiss **QR-bill** payment slips (QR-IBAN / IBAN with RF reference), partial payment tracking, window-envelope PDF letters with full Unicode font support, and postcode-sorted batch PDFs for postal mailing. Every issued invoice is archived as an immutable PDF voucher for auditors.
* **Reminders (Mahnungen)** *(module)*: Configurable reminder levels and fees; reminder fees are booked directly onto the invoice and paid with the same QR reference.
* **Bank file import** *(module)*: Import `camt.052`, `camt.053`, or `camt.054` exports from any Swiss e-banking. Payments match invoices automatically via QR/RF reference, payouts of approved expense claims via the claim number of the pain.001 file (or amount and IBAN), remaining lines book to accounts and projects you choose (with remembered IBANs), and duplicate lines are ignored even across overlapping weekly/monthly exports.
* **Expense claims, work bills & pain.001 payouts** *(module)*: Members and external people (status *External*: a login without membership, for contractors, lenders or anyone the association pays) submit expenses with amount, date, description, and a photo or PDF receipt, or bills for work (hours × rate or an amount; without their own bill Zäme makes a work report PDF as the voucher, and the treasurer is warned when the person is not self-employed, since it is then a wage under the AHV); treasurers approve (booked as an expense against a liability to the member with the receipt as voucher, optionally on a project) or reject with a reason. Members can withdraw a claim until it is decided; new claims show on the treasurer's dashboard and, with the mail module on, arrive by e-mail. Export an ISO 20022 **pain.001** (Swiss Payment Standards) file to pay approved claims to members' IBANs through e-banking; the bank import then recognises and books the payouts (or book them by hand).
* **Donations & yearly receipts** *(module)*: Book donations from members or external donors (persons or organisations, with addresses visible only to roles with member-list access). View yearly totals per donor and issue numbered PDF **donation receipts** quoting your tax-exemption text — individually or as a postcode-sorted yearly batch, self-service under *My data* for members. Each issued receipt is archived once as a voucher (`documents/<year>/donations/`), so reprinting never changes it; a correction issues a new number that replaces the old one, and a receipt whose donations were all reversed is withdrawn (from the overview or the donor page). External donor addresses can be deleted once retention expires. **Supporter levels** (minimum amount within the last months, optionally for one project such as a working group) are derived from the donations; other systems of the association read who has which level through a read-only API token and grant what goes with it.
* **TWINT** *(module)*: Register the TWINT codes or payment links the association gets for free from the TWINT portal (one per working group, event or purpose — Zäme never makes TWINT codes itself). The QR code shows on the group's, event's and public sign-up page and as a printable poster. The treasurer enters each payout from TWINT's statement per code (gross and fee); Zäme books income to the code's account and project, the fee as an expense and the rest to a TWINT clearing account, which the bank import then clears.
* **Employment & pay** *(module, off by default)*: For associations that pay a conductor, a trainer or a cleaner. Employments of members or external persons (pay per month, hour, event or year; hours and events entered per day), monthly pay runs with editable drafts, and payslips computed in Decimal to the 5 Rappen: AHV/IV/EO, ALV, NBU/BU, FAK and the compensation office's costs by yearly rates that ship with their source (and are filled in for the Kasse and insurer), the **CHF 2'500 small-wage rule** with the catch-up when a year passes it, the culture-association exception, the 17th-birthday and reference-age rules, BVG as fixed amounts and the 5% tax of the simplified procedure — with warnings for what the module does not decide (BVG threshold, BGSA limits, missing accident insurer …). Booking is append-only (reversal or a correction payslip), payouts go out as **pain.001** and the bank import recognises them; payslip PDFs are archived as vouchers. The year gives the AHV wage declaration (PDF/CSV) and the **Lohnausweis** figures in Form 11 field order. Only the treasurer, auditors and administrator see the details (never an API token); employees with a login see their own payslips under *My data*. Not included: ELM/Swissdec, cantonal withholding-tax tables, BVG computation — beyond a few employees use a payroll program.

### Governance & Community

* **General assembly (Art. 64–68 ZGB)** *(module)*: Plan date, place, and agenda (votes, elections, information — starting from an ordinary assembly template) and invite all members by e-mail (with a calendar file in each member's language) and/or letter; invitations are refused if the statutory notice period can no longer be met. Track RSVPs and apologies, print the attendance list with a signature column, record attendance and decisions with Art. 67 ZGB or statutory majority rules (only on announced items), and draft, approve, and archive minutes in git (`documents/<year>/assembly/`) visible to all members.
* **Groups, meetings & calendar feeds** *(module)*: Create working groups with leaders alongside automatic groups (all members, board, each category). Leaders post messages (stored in Zäme and optionally e-mailed) and organize meetings with yes/no/maybe RSVPs, date polls, and printable attendance lists. Every member gets a private **iCalendar (`.ics`)** feed for their calendar app.
* **Public events with sign-up** *(module `events`, needs groups, off by default)*: Announce a concert, course, or summer party with date, place, description, limited places (counted in people), and an optional waiting list that moves up first come, first served when someone cancels or places are added. Members sign up while logged in; public events also get a **sign-up page without login** for guests (`/signup/<event>`: name, e-mail, number of people, privacy note), protected like the membership application (honeypot, signed form token, per-address rate limit). The board and the leaders of the organising group see the list and export it as CSV; with the mail module on, every sign-up gets a confirmation (with a calendar file and, for guests, a sign-off link), and moving up from the waiting list or a cancellation is mailed too. Guests' data is **deleted automatically** a configurable number of days after the event (default 30, Art. 6 DSG) by the worker job `events-cleanup`, recorded in the event log; members see their sign-ups in their calendar feed and data export.
* **Meeting series**: A group meeting can repeat weekly, every two weeks, or monthly (same date or same weekday, e.g. the first Tuesday) until a given date, with single dates left out; the calendar feed lists every date, a downloaded `.ics` carries the `RRULE`.
* **Address books per group** *(module, needs groups)*: Each group has a **vCard 4.0 (`.vcf`)** address book to download, generated one-way from the member files. The board sees everyone; other members see only those who opted in on the *Address books* page (*only the board* by default, *my groups* or *all members*, and which of e-mail, phone, address), never birth dates, notes or IBANs. Groups can have a list address. **CalDAV/CardDAV:** an administrator connects any standard server (Nextcloud, Radicale, Baïkal, Stalwart, mailbox.org …) with its URL, a username and an app password on the page *Calendars and address books* (in the menu next to *Settings*); Zäme finds the collections (RFC 6764) and the worker writes each group's address book and calendar (meetings, general assemblies, public events) there, one way, touching only what it wrote. The password is write-only, stored encrypted outside git, and changing it needs the administrator's own password; only https, no private addresses or redirects to other hosts unless the operator allows them. A hosting service hands Zäme the same settings (`ZAEME_DAV__*` or `PUT /api/instance/dav`). The operator can write the state to a folder instead (`provider.kind: files`).
* **Optional e-mail & circulars** *(module)*: Background SMTP delivery with automatic retries for invoices, reminders, login invitations, password resets, group messages, and **circulars** filtered by status, category, and group — with recipient preview (who gets it, who has no address, who opted out under *My data*). Works completely without SMTP by printing PDFs.

### Modularity, Languages & Data Ownership

* **Switchable modules**: Members and bookkeeping are always on; all 19 optional modules (`invoices`, `reminders`, `bank`, `mail`, `applications`, `groups`, `budget`, `expenses`, `assembly`, `households`, `donations`, `inventory`, `documents`, `addressbooks`, `tokens`, `events`, `employment`, `oidc`, `twint`) can be switched on or off per association under *Modules*; the in-app *Help* page explains just the modules that are on. Switching a module off hides it completely without deleting any data — see [docs/FEATURES.md](docs/FEATURES.md#modules) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#modules-and-the-registry).
* **Your own modules** *(extensions)*: A module for your club alone (a tournament draw, a federation's reporting form) can live in its own repository as a Python package with an entry point, and bring its own routes, worker jobs, settings, translations and SPA pages, menu entries, dashboard and help cards — without forking Zäme. The operator installs and allows it (`ZAEME_MODULES__EXTERNAL`, `MODULES_FILE` for the Docker images), the board switches it on under *Modules*, which shows who wrote it and where its source is (AGPL §13). A module that fails to load is shown with the reason and stays off; the rest of Zäme works. It imports only the versioned surface `zaeme.module_api`, runs its tests with `zaeme.testing`, and takes part in the DSG export and member deletion through hooks. Start from [examples/zaeme-module-hello](examples/zaeme-module-hello/); the guide is [docs/MODULES-AUTHORS.md](docs/MODULES-AUTHORS.md).
* **Read-only API tokens** *(module, off by default)*: Board members, treasurers, and administrators create named tokens for other programs (a spreadsheet, a script, the website) with a scope limited to their own read permissions (member list, bookkeeping) and an expiry date. The token is shown once and only its SHA-256 hash is kept in `.zaeme/` (never committed); `Authorization: Bearer <token>` answers GET requests only, with the scope intersected with the creator's current role; the read pages that only need a login (an invoice and its PDF, documents, groups, general assemblies) answer it too, with the members' view, never the board's. A token ends for good when the creator's password or two-factor login changes, or the login loses the role or is deactivated. Any write with a token is refused (`403`). Creating and revoking are events in the log; the list shows each token's last use.
* **Four languages (DE · FR · IT · EN)**: Switch anytime in the menu bar; otherwise browser language or the association's default applies. `zaeme init --lang fr` and `zaeme demo --lang it` seed categories and charts of accounts in that language.
  > *Note:* The Italian interface, letters, and e-mails (using Swiss terms: *comitato*, *cassiere/a*, *revisore/a dei conti*, *CC/CO/LPD*) have **not yet been reviewed by a native speaker** — corrections to `it.json` are very welcome. UI texts live in `frontend/src/locale/*.json` and API messages in `backend/src/zaeme/locale/*.json` (German is the source); `npm run i18n` and `python -m zaeme.core.i18n` list missing keys.
* **One git repository for everything**: Back up with `git clone`, the one-click `git bundle` download under *Data & backup*, or by copying the directory. Sync to any private git remote (`git@…`) with automatic background pushes.

---

## Quick start

### With Docker

```bash
cp .env.example .env                      # set ZAEME_SEED__* for the first admin, or leave empty
docker compose up -d --build              # http://localhost:8080
docker compose logs backend               # shows the first admin's invitation link
```

### Local development (Python 3.13 & Node 22+)

```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev]' -e worker
.venv/bin/zaeme demo ~/zaeme-demo          # demo association with sample data (add --lang fr|it|en)
.venv/bin/zaeme serve ~/zaeme-demo         # API on http://127.0.0.1:8000
cd frontend && npm install && npm run dev  # app on http://localhost:5173 (proxies /api)
```

Or start from the ready-made example in [examples/data_dir](examples/README.md):

```bash
cp -r examples/data_dir ~/zaeme-example && .venv/bin/zaeme serve ~/zaeme-example
```

A data directory without its own `.git` (like a copy of the example) gets a fresh git repository on first start, so its data is never committed into a surrounding repository.

**Demo logins** (password `demo-passwort-1`): `anna` (admin/board), `beat` (treasurer), `carla` (auditor), `dario` and `erika` (plain members).

### Without Docker (self-hosted)

```bash
zaeme init /srv/verein-daten --name "Turnverein Beispiel"   # creates repo + admin login
zaeme serve /srv/verein-daten --base-url https://verein.example.ch
zaeme-worker /srv/verein-daten                              # background jobs
```

Serve `frontend/dist` (after `npm run build`) with `/api` proxied to the API, as in [frontend/Caddyfile](frontend/Caddyfile).

---

## Roles & permissions

| Role | Capabilities |
|---|---|
| **Mitglied** *(every login)* | See and edit own contact data & editable custom fields, view own invoices + QR-bills, donation receipts and borrowed items, read the association documents shown to all members, submit own expense claims, RSVP to meetings & assemblies, sign up for events, change password, enable two-factor login, export own data (Art. 25 DSG), declare resignation |
| **Vorstand** *(Board)* | + member list, create and edit members & households, keep the inventory and lend items, file association documents and read the board's, manage groups, announce events and see their sign-up lists, organise general assemblies, read the books, write to all members, send e-mail circulars |
| **Kassier/in** *(Treasurer)* | + bookings, projects, budgets, invoices, reminders, bank import, payments, expense claim approval & pain.001 export, donations & receipts, payroll (module `employment`), year-end closing, backup/sync |
| **Revisor/in** *(Auditor)* | Read-only access to all bookkeeping, vouchers, and reports, payslips included (no member list) |
| **Administrator/in** | + logins and roles (including resetting two-factor login), association settings and modules, git remote, revoking anyone's API tokens |

Roles add up. Logins are created on a member's page as **invitation links** valid for 14 days and usable once; the person chooses their own password. With the e-mail module on, Zäme mails the link automatically; otherwise you pass it on yourself. Circulars by e-mail require `mail.send` (board and administrator); read-only API tokens require `tokens.manage` (board, treasurer, administrator) and can never read more than the login that created them.

---

## Configuration

Two kinds of settings, kept strictly apart:

* **Instance** (how the server runs): `config/zaeme.yaml` (see [config/zaeme.example.yaml](config/zaeme.example.yaml)), overridden by `.env` and then by environment variables `ZAEME_*` (nested keys with `__`, e.g. `ZAEME_SMTP__HOST`). Secrets belong in `.env` or the environment, never in the data repository.
* **Association** (name, address, IBAN, fee categories, custom fields, projects, modules, statutory options): `settings.yaml` in the data repository, edited in the app under *Settings*, versioned in git like everything else. `ZAEME_SEED__*` only populates it on the very first start.

Hosting multiple associations (one isolated instance each, behind a reverse proxy) is documented in [docs/HOSTING.md](docs/HOSTING.md).

---

## Data directory

```text
README.md                   what is where, for anyone who opens the directory
settings.yaml               association settings (name, IBAN, fee categories, custom member fields,
                            projects, modules, statutory options)
members/M0001.yaml          one YAML file per member (custom field values under "custom")
access/users.yaml           logins: scrypt password hashes + roles
ledger/main.beancount       beancount entry point
ledger/accounts.beancount   chart of accounts (Swiss KMU numbering)
ledger/years/2026.beancount transactions (append-only, numbered vouchers; project = tag #projekt-<key>)
documents/2026/…            receipts; invoices/ and reminders/: letters as sent (module "invoices")
groups/<key>/               group.yaml, messages/ and meetings/ (one YAML file each; module "groups")
budget/2026.yaml            budget per fiscal year: account -> amount (module "budget")
expenses/S2026-0001.yaml    an expense claim (receipt in documents/<year>/expenses/; module "expenses")
assembly/A2027-01.yaml      a general assembly: agenda, invitations, replies, attendance, decisions;
                            invitation and minutes in documents/<year>/assembly/ (module "assembly")
households/H0001.yaml       a household: name, contact, members with since/until (module "households")
donors/D0001.yaml           an external donor: name and address (module "donations"; the donations are bookings)
twint/T0001.yaml            a TWINT code: name, payment link or sticker, group or event, account, project (module "twint")
inventory/I0001.yaml        an item: name, category, serial number, value, location, loans with since/until (module "inventory")
employment/E0001.yaml       an employment; people/P0001.yaml external employees, entries/<year>/ hours and events,
                            drafts/, payslips/<year>/L2026-0001.yaml booked payslips (PDFs in documents/<year>/employment/),
                            rates/<year>.yaml the year's rates with their sources (module "employment")
documents/association/DOK0001/  a document: document.yaml (title, kind, date, visibility, versions) and v1.pdf, v2.pdf … (module "documents")
events/<id>/                event.yaml and signups.yaml (module "events")
log/2026.jsonl              event log: reminders, mail deliveries, circulars, applications,
                            two-factor on/off, OpenID Connect links (member IDs only; JSON lines, append-only)
.zaeme/                     local only: session secret, lock, job queue, bank uploads, calendar
                            links, two-factor secrets (totp.json), mail outbox, the OpenID Connect
                            client (oidc.json, secret encrypted) and its links (git-ignored)
```

The record files are YAML so people can read and edit them by hand: a comment (`# …`) written into
a file stays when the app saves it later, a broken file is reported with its name and line, and a
text that looks like a number, a date or yes/no is quoted (`postcode: '0123'`, `country: 'NO'`).
Data directories of earlier versions (`.json` records) are converted once, in one commit, when the
API or the worker starts (or with `zaeme migrate <dir>`).

Every change in the app is **one git commit**, authored by the logged-in person:

* **Backup**: `git clone`, the download button under *Data & backup* (a `git bundle` with full history), or simply copy the directory.
* **Sharing / multiple machines**: configure a *private* remote (`git@…`) in the app, optionally with auto-push after every change (the worker pushes in the background and retries on failure).
* **Integrity (GeBüV)**: commit hashes chain the entire history together. `zaeme check` runs `git fsck` and validates the ledger. Year-end closing adds a tag such as `abschluss-2026`.
* **Interop**: the ledger is standard beancount, so `bean-check`, `bean-query`, and `fava` all work directly on `ledger/main.beancount`.

You can also edit files by hand — the app commits any outside changes before its next write, so a failed write can never wipe them.

---

## Bookkeeping rules built in

* Entries are never edited or deleted. A correction is always a **reversal** (*Storno*), followed by a new entry.
* Every entry gets a sequential voucher number (`2026-0001`, …) and can carry an uploaded receipt.
* The app refuses any entry that leaves beancount with errors (unbalanced, unknown account, …) and rolls the whole change back.
* After year-end closing, no entry can be dated in the closed period.
* Receivables are tracked per member (`Assets:1100-…:M0001`). Fee runs are idempotent, so running one twice skips members who were already invoiced.

---

## Stack & production notes

Zäme is a JSON API (**FastAPI**) with cookie sessions, a single-page app (**Solid 2 + TypeScript + Vite**) on top, and a **background worker** for git pushes, e-mail retries, and PDF archiving — see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

* `docker compose` runs three containers — `frontend` (Caddy serving the SPA and proxying `/api`), `backend` (one uvicorn process), and `worker` — sharing one data volume. With `ZAEME_DOMAIN` set, Caddy fetches TLS certificates automatically and sends HSTS (one year); without it, place any HTTPS reverse proxy in front and set `ZAEME_BASE_URL` (secure cookies and invitation links).
* Images are pinned by exact version and digest, and Python packages by `docker/constraints.txt` (matching the tested versions; updated via `scripts/pin-python.py`). Backend and worker expose healthchecks (`/healthz`, `zaeme-worker --health`).
* `scripts/smoke.sh` builds the images, starts an isolated stack on port `18080` with a throw-away association, waits for healthchecks, verifies the app and API through Caddy, and cleans up afterwards (requires Docker).
* Run a single API process (login throttling is kept in memory per process). The worker runs alongside it safely via cross-process write locking per data directory.
* Use a deploy key with write access for the git remote (mounted into `worker` and `backend`).

---

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev,docs]' -e worker
cd frontend && npm install && cd ..
scripts/check.sh                            # full check: both test suites, translations, typecheck, build
scripts/check.sh --quick                    # skip the slower API tests
scripts/api-types.sh                        # after changing a request or response model: regenerate frontend/src/api-types.ts
.venv/bin/python scripts/pin-python.py      # after upgrading Python packages: pin them for Docker images
scripts/smoke.sh                            # Docker end-to-end: build, start, check /healthz & app, remove
git config core.hooksPath .githooks         # opt in: run scripts/check.sh before every push
.venv/bin/zaeme-worker ~/zaeme-demo --once  # run due background jobs once (mail, archive, push)
.venv/bin/python docs/build_docs.py --no-shots --no-pdf   # rebuild docs HTML after editing docs/*.md
```

**CI:** `.gitlab-ci.yml` runs `scripts/check.sh` on every merge request and every push to `main` (pinned Python image and Node version, the same as the Docker images; pip and npm cached). `scripts/smoke.sh` is a manual or scheduled job on `docker:dind` (privileged runner); see [docs/HOSTING.md](docs/HOSTING.md#operations). The job `pages` publishes the website on GitLab Pages on every push to the default branch.

**Website:** `site/` holds the project's website: pages in Markdown (DE/FR/EN), and the built guides and comparisons. `.venv/bin/python site/build.py /tmp/site` builds it locally; see [site/README.md](site/README.md).

**Repository layout:** `backend/src/zaeme/core/` (files + git, beancount, members, roles, QR-bill, PDF letters, projects, event log, module registry), `backend/src/zaeme/modules/<key>/` (one self-contained package per optional module: `invoices`, `reminders`, `bank`, `mail`, `applications`, `groups`, `budget`, `expenses`, `assembly`, `households`, `donations`, `inventory`, `documents`, `addressbooks`, `tokens`, `events`, `employment`, `oidc`, `twint` — each with logic, API router, and worker jobs), `backend/src/zaeme/api/` (FastAPI app and core routes), `backend/src/zaeme/module_api.py` and `testing.py` (the surface and test kit for external modules), `worker/` (job queue runner), `frontend/src/` (`pages/`, `modules/<key>/`, `components/`, `locale/`), `docker/`, and `compose.yaml`.

The API is **typed end to end**: pydantic response models (`backend/src/zaeme/api/schemas.py` and route modules) produce the OpenAPI schema, `scripts/api-types.sh` generates `frontend/src/api-types.ts` (committed; `scripts/check.sh` fails if stale), and `api.get("/api/invoices/{number}", { number })` in the SPA carries the exact response type. Request bodies are typed the same way: every JSON write takes a pydantic request model, and `api.post(path, body, params)` checks the body against it. A renamed field in Python fails `npm run typecheck`.

Bundled PDF fonts (DejaVu Sans for letters, Liberation Sans for the QR payment part) live in `backend/src/zaeme/fonts/` with their licences.

For contributor conventions, see [CONTRIBUTING.md](CONTRIBUTING.md); for the design, [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Not included

* VAT (MWST)
* IMAP (bounces and replies to sent e-mails)
* An Italian feature guide (the Italian interface exists)

## Licence

[AGPL-3.0-or-later](LICENSE). If you run a modified Zäme for others, you must offer them its source.
