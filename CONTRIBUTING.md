# Contributing to Zäme

Issues and merge requests are welcome. Each release reaches this repository as one commit, so a
merge request is not merged here directly: it goes into the next release, you are thanked by name
in [CHANGELOG.md](CHANGELOG.md), and the merge request is closed with a note once that release is
out. Security problems: [SECURITY.md](SECURITY.md).

Zäme's users are volunteer board members and treasurers, not accountants or developers. How the
code is laid out and fits together is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md); what each
module does is in its README (table in [README.md](README.md#modules)).

## Setting up

```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev,docs]' -e worker
cd frontend && npm install && cd ..
```

Then start the demo as in the [quick start](README.md#local-development).

## Before every merge request

```bash
scripts/check.sh            # everything in one go (--quick: without the slow API tests)
```

It runs the backend and worker tests, the translation checks (`python -m zaeme.core.i18n` must
print nothing; `npm run i18n`), the example module's tests, the Docker pin check, the licence check
(`reuse lint`) and, in `frontend/`, `npm run typecheck`, `npm test` and `npm run build`.

* After changing a request or response model, run `scripts/api-types.sh` and commit
  `frontend/src/api-types.ts`.
* `scripts/smoke.sh` is the Docker end-to-end check (needs Docker).
* `git config core.hooksPath .githooks` runs `scripts/check.sh` before every push.

## Rules

* **Swiss law drives the design** ([docs/RESEARCH.md](docs/RESEARCH.md)): Art. 957a and 958f OR,
  GeBüV, Art. 70 / 61a ZGB, DSG. Bookings are never edited or deleted (corrections are reversals),
  and member data is not deleted before its retention period.
* **One change of data is one git commit** through `repo.write(msg)` (`ctx.write(msg)` in the
  API), rolled back on any error. Record files are YAML and go only through `repo.read_data()` /
  `repo.write_data()`.
* **Privacy**: plain members see only their own data. Every API route checks its permission
  (`require(...)`); the SPA only hides what the API already forbids. Secrets never go into
  `settings.yaml` or anything committed: local data lives in `.zaeme/`, instance secrets in `.env`
  or the environment.
* **API**: JSON only, same origin, cookie session (`SameSite=Strict`), `X-CSRF-Token` on every
  non-GET request, no CORS, no writes in GET handlers, money never as float. Every JSON route has a
  `response_model`, every JSON write a pydantic request model.
* **Frontend**: Solid 2 (not Solid 1) and router 2; uncontrolled HTML forms read with `FormData`;
  every write through `useSubmit` / `useAction`; no inline scripts or styles (CSP), no external
  services, CDNs or tracking; no `any` (use the generated types).
* **Translations**: German is the source. UI texts `t("…")` (catalogs in `frontend/src/locale/`),
  API texts `_()` (catalogs in `backend/src/zaeme/locale/`). German uses *du*, French *vous*,
  Italian *Lei*, all with Swiss terms (CC/CO/LPD, comité, revisore/a dei conti …). Placeholders
  are named (`t("Rechnung %(number)s", { number })`), never concatenation or f-strings inside the
  call. Never use `_` as a throwaway variable in Python. Commit messages of the data repository,
  CLI and worker output stay German.
* **Modules**: everything beyond members and bookkeeping is a module in
  `backend/src/zaeme/modules/<key>/` and `frontend/src/modules/<key>/` with its descriptor
  `module.py` and a `README.md`. A module that stores data about members writes the hooks
  `personal_data` (DSG export) and `forget_member`. Switching a module off never deletes data or
  hides it from the export. External modules: [docs/MODULES-AUTHORS.md](docs/MODULES-AUTHORS.md).
* **Tests** for every feature: core logic, API flows with the `client_for` fixture (including 403
  for wrong roles and CSRF), worker jobs in `worker/tests/`, pages with vitest in `frontend/tests/`.
* **Comments and names give the reason** for the code, in plain words.
* **Licences** follow [REUSE 3.3](https://reuse.software/spec-3.3/): [REUSE.toml](REUSE.toml)
  covers your files, so they need no header; they are AGPL-3.0-or-later, © Andere Ideen and the
  Zäme contributors, and by contributing you agree to that. A file from elsewhere (font, icon,
  copied code) needs an entry in `REUSE.toml` with holder and SPDX licence and its licence text in
  `LICENSES/` (`reuse download <id>`), and only if its licence is compatible with the AGPL.
* **Keep it simple**: small, readable modules; the standard library first; a new dependency needs
  a reason. Pin versions exactly.

## Documentation

Say each thing once, in its place, and link to it elsewhere:

* what a module does: its `README.md`; the core: `backend/src/zaeme/core/README.md`
* how to use Zäme: the guide `docs/FEATURES.md`, `.de.md`, `.fr.md` (`docs/build_docs.py` builds
  HTML and PDF and takes the screenshots; it needs Chromium)
* how it is built: `docs/ARCHITECTURE.md`; running it: `docs/HOSTING.md`
* other products: `docs/COMPARISON.md`

If the data format changes, regenerate `examples/data_dir` as described in
[examples/README.md](examples/README.md).
