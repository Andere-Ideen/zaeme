<h1 align="center">
  <img src="docs/assets/wordmark.svg" width="340" alt="Zäme: a Z drawn as a chain of four linked points, the last one red, beside the lettering zäme">
</h1>

<p align="center">
  <strong>Open-source association management for Swiss <em>Vereine</em>.</strong><br>
  Members, QR-bills, bookkeeping and general assemblies: simple for volunteer boards,<br>
  plain files in one <code>git</code> repository underneath.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-AGPL--3.0--or--later-1d4e5f" alt="Licence: AGPL-3.0-or-later"></a>
  <img src="https://img.shields.io/badge/languages-DE%20%C2%B7%20FR%20%C2%B7%20IT%20%C2%B7%20EN-c8102e" alt="Languages: DE, FR, IT, EN">
  <img src="https://img.shields.io/badge/ledger-beancount%20%2B%20git-1e6b3a" alt="Beancount + git">
  <img src="https://img.shields.io/badge/deploy-Docker%20Compose-1d4e5f" alt="Docker Compose">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#modules">Modules</a> ·
  <a href="docs/FEATURES.md">Guide (EN</a> / <a href="docs/FEATURES.de.md">DE</a> / <a href="docs/FEATURES.fr.md">FR)</a> ·
  <a href="docs/COMPARISON.md">Comparison</a> ·
  <a href="docs/HOSTING.md">Hosting</a>
</p>

---

*Zäme* ("together" in Swiss German) is for music societies, sports clubs, choirs and other
non-profits. Members get their own login, the treasurer keeps real double-entry books
([beancount](https://beancount.github.io/)) and sends Swiss QR-bills, and the board runs the
general assembly. Everything is a text file, sorted into the folder where it belongs: no database and no structure forced on you, the data are simply yours. Zäme keeps them in git: every change is a snapshot, and each one builds on the one before. Easy to check, hard to tamper with. Swiss law (OR, ZGB, DSG) shapes the design; the [guide](docs/FEATURES.md) explains it in brief.
The app speaks German, French, Italian and English. One instance serves one association; you host
it yourself or let a hosting service run it.

## Modules

Members and bookkeeping are always on. Everything else is a module the board switches on or off
under *Modules*; switching off never deletes data.

| Module | What it does |
|---|---|
| [Core](backend/src/zaeme/core/README.md) | Members and their logins, roles, bookkeeping, projects, annual accounts, settings, backup |
| [`invoices`](backend/src/zaeme/modules/invoices/README.md) | Membership fee runs and single invoices with a Swiss QR-bill |
| [`reminders`](backend/src/zaeme/modules/reminders/README.md) | Reminder levels with deadlines and fees for overdue invoices |
| [`bank`](backend/src/zaeme/modules/bank/README.md) | Import camt files from any Swiss e-banking and book the lines |
| [`mail`](backend/src/zaeme/modules/mail/README.md) | Send invoices, invitations, group messages and circulars by e-mail |
| [`applications`](backend/src/zaeme/modules/applications/README.md) | A public form to apply for membership |
| [`groups`](backend/src/zaeme/modules/groups/README.md) | Working groups with messages, meetings, date polls and a calendar feed |
| [`budget`](backend/src/zaeme/modules/budget/README.md) | A budget per fiscal year next to the actual figures |
| [`expenses`](backend/src/zaeme/modules/expenses/README.md) | Expense claims and work bills, approved and paid with a pain.001 file |
| [`assembly`](backend/src/zaeme/modules/assembly/README.md) | The general assembly: agenda, invitation, attendance, votes, minutes |
| [`households`](backend/src/zaeme/modules/households/README.md) | One fee invoice per household |
| [`donations`](backend/src/zaeme/modules/donations/README.md) | Donations per donor, yearly donation receipts, supporter levels |
| [`inventory`](backend/src/zaeme/modules/inventory/README.md) | What the association owns and who has borrowed it |
| [`documents`](backend/src/zaeme/modules/documents/README.md) | Statutes, regulations and minutes with every version |
| [`addressbooks`](backend/src/zaeme/modules/addressbooks/README.md) | An address book per group; sync to a CalDAV/CardDAV server |
| [`tokens`](backend/src/zaeme/modules/tokens/README.md) | Read-only API tokens for other programs |
| [`events`](backend/src/zaeme/modules/events/README.md) | Events with sign-up, also for guests without a login |
| [`employment`](backend/src/zaeme/modules/employment/README.md) | Payslips with Swiss social insurance for a few employees |
| [`oidc`](backend/src/zaeme/modules/oidc/README.md) | Login with an OpenID Connect provider |
| [`twint`](backend/src/zaeme/modules/twint/README.md) | Show TWINT codes and book TWINT payouts |

You can also write your own module as a separate package: see
[docs/MODULES-AUTHORS.md](docs/MODULES-AUTHORS.md) and the example
[examples/zaeme-module-hello](examples/zaeme-module-hello/).

## Quick start

### With Docker

```bash
cp .env.example .env                      # set ZAEME_SEED__* for the first admin, or leave empty
docker compose up -d --build              # http://localhost:8080
docker compose logs backend               # shows the first admin's invitation link
```

For a production server (domain, TLS, backups, updates) read [docs/HOSTING.md](docs/HOSTING.md).

### Local development

With Python 3.13 and Node 22 or newer:

```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev]' -e worker
.venv/bin/zaeme demo ~/zaeme-demo          # demo association (add --lang fr|it|en)
.venv/bin/zaeme serve ~/zaeme-demo         # API on http://127.0.0.1:8000
cd frontend && npm install && npm run dev  # app on http://localhost:5173
```

Demo logins (password `demo-passwort-1`): `anna` (admin, board), `beat` (treasurer), `carla`
(auditor), `dario` and `erika` (members). A ready-made example is in [examples/](examples/README.md).

### Without Docker

```bash
zaeme init /srv/verein-daten --name "Turnverein Beispiel"   # new association and admin login
zaeme serve /srv/verein-daten --base-url https://verein.example.ch
zaeme-worker /srv/verein-daten                              # background jobs
```

Serve `frontend/dist` (`npm run build`) with `/api` proxied to the API, as in
[frontend/Caddyfile](frontend/Caddyfile).

## Documentation

* Guide for board, treasurer and members: [English](docs/FEATURES.md) ·
  [Deutsch](docs/FEATURES.de.md) · [Français](docs/FEATURES.fr.md)
* [Comparison](docs/COMPARISON.md) with other association software
  ([DE](docs/COMPARISON.de.md), [FR](docs/COMPARISON.fr.md))
* [Architecture](docs/ARCHITECTURE.md): how Zäme is built, the data directory
* [Hosting](docs/HOSTING.md): running one or many instances
* [Module authors](docs/MODULES-AUTHORS.md): writing your own module
* [Legal research](docs/RESEARCH.md): the Swiss law behind the design
* [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) ·
  [Website](site/README.md)

## Licence

[AGPL-3.0-or-later](LICENSE), © 2026 Andere Ideen and the Zäme contributors. If you run a modified
Zäme for others, you must offer them its source.

Copyright and licence of every file are stated after [REUSE 3.3](https://reuse.software/spec-3.3/)
in [REUSE.toml](REUSE.toml) and [LICENSES/](LICENSES/); only the bundled fonts have other licences.
