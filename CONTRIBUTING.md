# Contributing to Zäme

Zäme is association management for Swiss associations (Vereine): members with their own login,
beancount bookkeeping, QR-bill invoices, annual accounts. Its users are volunteer board members and
treasurers, not accountants or developers. All data is plain files in a git repository. Licence
AGPL-3.0-or-later.

Issues and merge requests are welcome. Each release of Zäme reaches this repository as one commit,
so a merge request is not merged here directly: it is taken into the next release, you are thanked
by name in [CHANGELOG.md](CHANGELOG.md), and the merge request is closed with a note once that
release is out. Security problems:
see [SECURITY.md](SECURITY.md).

## Setting up

```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev,docs]' -e worker
cd frontend && npm install && cd ..
.venv/bin/zaeme demo /tmp/demo && .venv/bin/zaeme serve /tmp/demo   # API on :8000
cd frontend && npm run dev                                          # app on :5173, proxies /api
```

Demo logins: `anna`, `beat`, `carla`, `dario`, `erika`, password `demo-passwort-1`
(`zaeme demo --lang fr|it|en` for the other languages).

## Before every merge request

```bash
scripts/check.sh            # everything below in one go (--quick: without the slow API tests)
```

It runs the backend tests (`cd backend && ../.venv/bin/pytest -n auto`), the worker tests, the
translation checks (`.venv/bin/python -m zaeme.core.i18n` must print nothing; `npm run i18n`), the
example module's tests, the Docker pin check, and in `frontend/`: `npm run typecheck`, `npm test`,
`npm run build`. After changing a request or response model, run `scripts/api-types.sh` and commit
`frontend/src/api-types.ts`. `scripts/smoke.sh` is the Docker end-to-end check (needs Docker).
`git config core.hooksPath .githooks` runs `scripts/check.sh` before every push.

## Layout

```
backend/    Python package "zaeme": core/ (members, bookkeeping), modules/<key>/ (optional modules),
            api/ (FastAPI JSON API), cli.py, locale/
worker/     Python package "zaeme_worker": background jobs on the same data directory
frontend/   Solid 2 + TypeScript SPA (Vite), Caddyfile
docker/     Dockerfiles (pinned), constraints.txt; compose.yaml and .env.example in the root
examples/   data_dir (the demo), zaeme-module-hello (an external module: the starting point for authors)
site/       the website (GitLab Pages), site/README.md
docs/       ARCHITECTURE.md (how it fits together), HOSTING.md (operators), MODULES-AUTHORS.md,
            FEATURES (the guide, built to HTML and PDF by docs/build_docs.py)
```

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains the data directory, the ledger, the API and
the modules.

## Rules that matter

* **Swiss law drives the design** ([docs/RESEARCH.md](docs/RESEARCH.md)): Art. 957a OR (vouchers,
  verifiability), Art. 958f OR (10-year retention), GeBüV (tamper-evident history = git), Art. 70 /
  61a ZGB, DSG. No feature may break these: bookings are never edited or deleted (corrections are
  reversals), member data is not deleted before its retention period.
* **Every change of data is one git commit** through `repo.write(msg)` (`ctx.write(msg)` in the
  API), rolled back on any error. Record files are YAML and go only through `repo.read_data()` /
  `repo.write_data()`.
* **Privacy**: plain members see only their own data; every API route checks its permission
  (`require(...)`); the SPA only hides what the API already forbids. Secrets (passwords, SMTP
  credentials, tokens) never go into `settings.yaml` or anything committed: local-only data lives in
  `.zaeme/`, instance secrets in `.env` or the environment.
* **API**: JSON only, same origin, cookie session (`SameSite=Strict`), `X-CSRF-Token` on every
  non-GET request, no CORS, no writes in GET handlers, money never as float. Every JSON route has a
  `response_model`, every JSON write a pydantic request model.
* **Frontend**: Solid 2 (not Solid 1), router 2, uncontrolled HTML forms read with `FormData`, no
  inline scripts or styles (CSP), no external services, CDNs or tracking, no `any` (use the
  generated types). Every write goes through `useSubmit` / `useAction`.
* **Translations**: German is the source language. UI texts `t("…")` with French, Italian and
  English in `frontend/src/locale/`, API texts `_()` with catalogs in `backend/src/zaeme/locale/`.
  German addresses the user with *du*, French with *vous*, Italian formally (*Lei*); Swiss terms
  (CC/CO/LPD, comité, revisore/a dei conti …). Placeholders are named:
  `t("Rechnung %(number)s", { number })`, never concatenation or f-strings inside the call.
  Never `_` as a throwaway variable in Python (it shadows gettext). Commit messages of the data
  repository (the audit trail), CLI and worker output stay German.
* **Modules**: members and bookkeeping are the core; everything else is an optional module in
  `backend/src/zaeme/modules/<key>/` and `frontend/src/modules/<key>/` with its descriptor
  `module.py`. A module that stores data about members writes the hooks `personal_data` (DSG export)
  and `forget_member`. Switching a module off never deletes data or hides it from the export.
  External modules: [docs/MODULES-AUTHORS.md](docs/MODULES-AUTHORS.md).
* **Tests** for every feature: core logic, API flows with the `client_for` fixture including the
  permission checks (403 for wrong roles) and CSRF, worker jobs in `worker/tests/`, pages with
  vitest in `frontend/tests/`.
* **Comments and names explain the reason** for the code, in plain words.
* **Keep it simple**: small, readable modules; the standard library first; a new dependency (Python
  or npm) needs a reason. Pin versions exactly.

## Documentation

When a feature lands, update `README.md` and the feature guide (`docs/FEATURES.md`, `.de.md`,
`.fr.md`); `docs/build_docs.py` builds the HTML and PDF and takes the screenshots (needs Chromium).
`docs/COMPARISON.md` compares Zäme with other software. If the data format changes, regenerate
`examples/data_dir`:

```bash
rm -rf examples/data_dir && .venv/bin/zaeme demo examples/data_dir && rm -rf examples/data_dir/.git examples/data_dir/.zaeme
```
