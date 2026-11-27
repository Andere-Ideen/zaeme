# Writing a Zäme module

A guide for people who build a module for Zäme outside its source tree, as a Python package of
their own, and for the operators who install one. How modules fit into Zäme is in
[ARCHITECTURE.md](ARCHITECTURE.md#modules-and-the-registry); the smallest complete module is
[examples/zaeme-module-hello](../examples/zaeme-module-hello/).

[TOC]

## 1. What a module is

Members and bookkeeping are Zäme's core. Everything else is a **module**: invoices, reminders,
groups, the general assembly … Zäme ships sixteen of them (the *built-in* modules,
`backend/src/zaeme/modules/<key>/`). A module from somewhere else (an *external* module, shown as
*Erweiterung*) is a Python package that Zäme finds through an entry point. Both are described by
the same `Module` object and go through the same registry (`zaeme/core/modules.py`).

Two switches decide whether a module runs, and both have to be on:

1. **The operator** installs the package and allows it in the instance configuration
   (`ZAEME_MODULES__EXTERNAL=hello`). An installed package that is not allowed is ignored.
2. **The board** switches it on in *Einstellungen → Module*. An external module is always off
   until then, also in data directories from before modules existed.

A module is trusted code. It runs in the API and worker processes and can read everything:
member files, the ledger, `.zaeme/` and the environment. Python can't sandbox that, so the
*Module* page shows the board who wrote the module (package, version, source) and which
permissions it adds before they switch it on.

## 2. The layout

Start by copying `examples/zaeme-module-hello`:

```
zaeme-module-hello/
  pyproject.toml            # entry point, package data, dependency on a range of Zäme versions
  LICENSE                   # AGPL-3.0-or-later (see Releasing)
  src/zaeme_hello/
    __init__.py             # MODULE = Module(...): strings only
    core.py  api.py  hooks.py  tasks.py
    locale/{fr,it,en}.json  # API texts
    frontend/               # TypeScript sources, copied into Zäme's SPA before the build
      index.tsx  i18n.ts  api.ts  api-types.ts  Hello.tsx  HelloCard.tsx
      locale/{fr,it,en}.json
      tests/hello.test.tsx
  tests/conftest.py  tests/test_hello.py
```

The entry point names the descriptor; its name is the module's key:

```toml
[project.entry-points."zaeme.modules"]
hello = "zaeme_hello:MODULE"
```

### The descriptor

```python
from zaeme.module_api import Module, N_, Permission

MODULE = Module(
    key="hello",                                   # [a-z][a-z0-9]{1,23}, the same as the entry point
    api=(1, 0),                                    # the module API version it was written for
    label=N_("Gruss des Vorstands"),
    description=N_("Der Vorstand schreibt einen Gruss, die Mitglieder sehen ihn auf der Startseite."),
    source_url="https://example.org/zaeme-module-hello",   # required (AGPL §13)
    requires=(),                                   # other modules it needs (built-in or external)
    permissions={"hello.manage": Permission(roles=("board", "admin"), label=N_("Gruss verwalten"))},
    routers=("zaeme_hello.api:router",),           # FastAPI routers, all under /api/hello
    public=(),                                     # paths under /api/hello that need no login
    jobs={"hello-tick": "zaeme_hello.tasks:tick"},
    schedules={"hello-tick": "zaeme_hello.tasks:every"},
    settings="zaeme_hello.core:Settings",          # pydantic model of `hello:` in settings.yaml
    instance_config="",                            # pydantic model of `modules.hello` in the instance config
    locale="zaeme_hello:locale",
    frontend="zaeme_hello:frontend",
    hooks="zaeme_hello.hooks",
    records=("hello/*",),                          # its record files (glob without suffix)
    ledger_links=(),                               # booking meta keys a storno keeps
    member_fields_used=(),                         # e.g. ("iban",): shown to the member while it is on
)
```

Everything that is code is an **import string** (`"package.module:attribute"`), resolved when it
is first used. Reading the descriptor must import nothing heavy: the CLI and the worker read it
too. Keep `__init__.py` to the descriptor.

### What a module owns

All names derive from the key, so two modules never meet:

| What | Rule | Example |
|---|---|---|
| routes | `/api/<key>` or below | `/api/hello/read` |
| permissions | `<key>.<name>`, mapped to the fixed roles (`member`, `board`, `treasurer`, `auditor`, `admin`) | `hello.manage` |
| job kinds | `<key>-<name>` | `hello-tick` |
| settings | the `<key>:` namespace of `settings.yaml` | `hello: {greeting: …}` |
| data | `<key>/` in the data directory, vouchers under `documents/<year>/<key>/` | `hello/read.yaml` |
| bookings | `kind: <key>` or `<key>-<name>`, your link key in `ledger_links` | `kind: hello-fee` |
| events | kinds `<key>-<name>` | `hello-sent` |
| SPA pages | `/<key>` or below | `/hello` |

Keys that core or a built-in module uses (`members`, `finance`, `admin`, `invoices` …) are
reserved. A module that breaks a rule is not loaded (see 9).

## 3. The stable surface

A module imports from **`zaeme.module_api`** and nothing else in Zäme. Everything else may change
in any release. It holds:

* descriptor: `Module`, `Permission`, `N_`, `translator`, `API_VERSION`;
* API: `Ctx`, `login` (a logged-in user with a session; an API token is refused), `require(perm)`,
  `reader(...)` (a login, or an API token whose scope names one of core's read permissions),
  `ctx_dep` (no login, with the CSRF check: public routes), `Out`, `Partial`, `Open`, `MessageOut`, `file()`,
  `schemas`, `serialize`, `UserError`;
* data: `DataRepo`, `Ledger`, `members`, `events`, `projects`, `pdf`, `jobs`, `mail` (check
  `ctx.has("mail")` first);
* settings: `module_settings(ctx, key)`, `save_module_settings(ctx, key, value)`,
  `module_config(config, key)`.

In the SPA, the surface is the import **`zaeme`** (`frontend/src/plugin-api.ts`): `defineModule`,
`translator`, `N_`, `typedApi`, `fields`, `checked`, `formData`, `url`, `ApiError`, `useData`,
`useSubmit`, `useAction`, `flash`, `flashError`, `useTitle`, `has`, `can`, `session`, `user`,
`Amount`, `StatusBadge`, `fmtDate`, `fmtMoney`, `today`, the slot types and `API_VERSION`. Tests
also get `zaeme/testing`.

**Versioning.** `API_VERSION = (major, minor)`. A minor version adds names, a major version removes
or changes them and is listed in the release notes. Zäme loads a module whose `api` has the same
major and a minor not above its own. Also pin a range of Zäme versions in your package's
dependencies (`zaeme>=0.2.0b0,<0.4`: the `b0` lets pip accept the beta releases), so that pip
catches gross mismatches at install time.

## 4. The rules that bind modules too

The same rules as for Zäme itself (see [CONTRIBUTING.md](../CONTRIBUTING.md)); the ones that matter
for a module:

* **One change, one commit.** Write only inside `with ctx.write("…"):` (the message in German, it
  is the audit trail); everything is rolled back on an exception. Record files are YAML through
  `repo.read_data` / `repo.write_data` / `repo.remove_data`, never a format of your own.
* **The ledger is append-only.** Never edit or delete a booking; a correction is a reversal
  (`ledger.reverse()`). Derive states from bookings (`kind` and your link key in the meta).
* **Every route checks its permission** (`require(...)`), or at least `login`. A plain member sees
  only their own data. No writes in GET handlers.
* **Every JSON route has a `response_model`** (an `Out` subclass); file answers use `file(…)`.
  Money travels as strings (`"12.50"`), never as float; dates as ISO strings.
* **Raise `UserError`** for messages meant for the user (422); anything else is a 500 and logged.
* **Frontend:** Solid 2 (`createEffect(compute, apply)`, async `createMemo`/`useData` with
  `<Loading>`), uncontrolled HTML forms read with `FormData`, every write through `useSubmit` /
  `useAction` with `disabled={busy()}`. No inline scripts or styles, no CDNs, no external services,
  no npm packages of your own (`scripts/check-modules.mjs` refuses them).
* **Secrets** (passwords, tokens) never in `settings.yaml` or anything committed: in the instance
  configuration (`instance_config`, read with `module_config()`), environment or `.env`.

Core does a few things for you: it includes your routers behind the module gate (404 while the
module is off), hides your permissions while it is off, and translates your descriptor's labels.

The load-time checks (route prefix, CSRF on writes, login, `response_model`) catch honest
mistakes; they are not a security boundary. API tokens (module `tokens`) never get a module's
permissions: their scopes are core's read permissions (`members.read`, `finance.read`), so a token
reads one of your GET routes only when it asks for one of these (`require("finance.read")`,
`reader(…)`).

What a module cannot do: add a role (the roles are fixed; map your permissions to them, a new
role is a change to Zäme), bring npm packages of its own, be installed from the web app (the
operator installs code), or be loaded without a restart (switching it on and off is instant).

## 5. Swiss law and privacy: the hooks

If your module stores anything about a member, implement the hooks in the module named by
`hooks=`. Each is optional:

| Hook | Signature | When |
|---|---|---|
| `personal_data` | `(ctx, member_id) -> dict` | the member's export (Art. 25 DSG), under `modules.<key>`; `member_id` is `None` for a login without member record |
| `delete_blockers` | `(ctx, member_id) -> list[str]` | before a member's data is deleted: translated reasons why not yet |
| `forget_member` | `(ctx, member_id) -> None \| callable` | the deletion, inside the same commit; a returned callable (no arguments) runs only after that commit (since API 1.1) |
| `keep_until` | `(ctx, member_id) -> date \| None` | the deletion waits until after this date (Art. 958f OR: 10 years for vouchers) |
| `reverse_guard` | `(ledger, txn) -> str \| None` | a storno: return a translated refusal ("already paid") |
| `after_write` | `(repo, config) -> None` | after each commit while the module is on (e.g. queue a job) |
| `housekeeping` | `(repo, config) -> str` | the hourly `housekeeping` job while the module is on |

`personal_data`, `delete_blockers`, `forget_member`, `keep_until` and `reverse_guard` run **also
while the module is switched off**: its data is still there, so the duties stay.

Data your module keeps outside git (under `.zaeme/`, like a login link or a feed token) is not
rolled back when the deletion is: a later module's hook or the commit itself can still fail. So
`forget_member` changes only record files itself and returns the cleanup of local files as a
callable, which core runs once the deletion is committed (`lambda: forget_local(repo, member_id)`;
take `ctx.repo` into a variable first). A failure there is logged; the deletion stays.

What happens when they fail: an export is still delivered and names your module in `incomplete`
(a legal right is never blocked by a module); a deletion is refused and rolled back (half deleted
is worse than not yet); a storno is refused; `after_write` and `housekeeping` failures are logged.

Switching off never deletes data. Uninstalling doesn't either: files under `<key>/`, the settings
under `<key>:`, bookings and events stay, and retention (Art. 958f OR) doesn't depend on what is
installed. While an uninstalled or broken module has data in `<key>/`, a member deletion is
refused (its `forget_member` can't run) and the export says it is incomplete.

## 6. Settings and configuration

* **The association's settings**: the namespace `<key>:` in `settings.yaml`, versioned with
  everything else. Give the descriptor a pydantic model (`settings=`), read it with
  `module_settings(ctx, "hello")` (defaults for missing fields) and save it from your own route
  with `save_module_settings(ctx, "hello", value)` (one commit). Core never validates your
  namespace: an invalid one is a `UserError` in your routes only and never stops the board from
  saving core settings.
* **The instance configuration** (the operator's: server addresses, secrets): a pydantic model in
  `instance_config=`, read with `module_config(ctx.config, "hello")`. The operator sets it as
  `modules: {hello: {url: …}}` in `config/zaeme.yaml` or `ZAEME_MODULES__HELLO__URL=…`.

## 7. Translations

German is the source language, also for modules: **du** in German, **vous** and Swiss terms in
French (comité, caissier·ère, CO/CC/LPD), **Lei** and Swiss terms in Italian. Placeholders are named
(`_("Gruss an %(name)s", name=n)`), never string building inside the call.

* **API**: `_, N_ = translator("hello")` in your code. The lookup is your catalog
  (`locale/<lang>.json`) first, then Zäme's, then the German text: reuse Zäme's texts without
  copying them. Your catalogs are never merged into Zäme's. Check them with
  `python -m zaeme.core.i18n --module zaeme_hello` (texts Zäme translates count as translated).
* **SPA**: `export const { t, tHtml, catalogs } = translator(import.meta.glob(…))` in your
  `i18n.ts`, and pass `catalogs` to `defineModule()`: Zäme translates the labels you put into its
  menu and help with them. `npm run i18n` in Zäme checks every module under
  `src/modules/external/` against its own `locale/*.json`; `--module <dir>` checks one.

## 8. The frontend

Your `frontend/index.tsx` exports one object, and must do nothing else at load time (it is in the
app's main bundle):

```tsx
import { lazy } from "solid-js";
import { can, defineModule, N_ } from "zaeme";
import { catalogs } from "./i18n";
import { HelloCard, HelloHelp } from "./HelloCard";

export default defineModule({
  key: "hello",
  catalogs,
  routes: [{ path: "/hello", component: lazy(() => import("./Hello")) }],
  menu: [{ section: "verein", label: N_("Gruss"), href: "/hello", when: () => can("hello.manage") }],
  dashboard: [{ order: 40, component: HelloCard }],
  help: [{ title: N_("Gruss des Vorstands"), component: HelloHelp }],
  me: [], memberEdit: [], settings: [],
});
```

| Slot | Where |
|---|---|
| `routes` | pages under `/<key>`; Zäme wraps them in the module gate and an error boundary |
| `menu` | entries in the sections `verein`, `mitglieder`, `buchhaltung`, `admin` |
| `dashboard` | cards on the start page, sorted by `order`; each loads its own data (`GET /api/<key>/dashboard`) |
| `help` | cards on the help page |
| `me`, `memberEdit` | sections on *Meine Daten* and the board's member page (prop `memberId`) |
| `settings` | sections on *Einstellungen*, each with its own form and route |

Zäme renders your slots only while the module is on, each inside its own error boundary: a bug in
your card shows an error in its place, the rest of the page works. Use `lazy()` for pages, so
they become separate chunks.

**Typed calls.** Generate your own types from your routes:
`scripts/api-types.sh --module hello` (in a Zäme checkout, with your package installed) writes
`frontend/api-types.ts`. Then `const api = typedApi<import("./api-types").paths>()` gives
`api.get("/api/hello/dashboard")` with full types, no `any`.

**How it gets into the app.** Zäme builds one SPA per instance. Before the build,
`zaeme modules frontend <zaeme>/frontend` copies the frontend of every allowed module into
`frontend/src/modules/external/<key>/` (ignored by git), and Vite bundles it with the app: same
origin, same CSP, one copy of Solid. With `--link` it symlinks instead, which is what you want
while developing.

## 9. When something is wrong

Each of these makes the module **broken** instead of stopping Zäme: an import error, an invalid
descriptor, an incompatible `api`, a reserved or doubly used key (two packages with the same key
are both refused), a `requires` on a missing or broken module, a router that doesn't import, a
route outside `/api/<key>`, a write route that doesn't reach the CSRF check (use `login`,
`require(...)` or `ctx_dep`), a route without login that is not in `public`, or a JSON route
without `response_model`. The *Module* page shows the reason (switch disabled), `zaeme modules
list` too, and the log has the traceback. Its data and the board's switch stay.

A job of a module that is not installed or is broken stays in the queue and is tried again every
hour; a job of a module the board switched off is dropped.

## 10. Testing

```python
# tests/conftest.py
import pytest
from zaeme.testing import *            # noqa: F401,F403 - demo, client_for, …
from zaeme.testing import entry_point


@pytest.fixture
def external_modules():
    return [entry_point("hello", "zaeme_hello:MODULE")]
```

`client_for("anna")` is then the demo association's API logged in as anna (admin and board;
beat: treasurer, carla: auditor, dario and erika: members), with your module loaded but off:
`switch_on(demo, "hello")`. Responses are checked strictly: a key your handler returns but the
model doesn't declare fails the test. Test what Zäme tests for its own modules: 404 while off,
403 for the wrong role, 403 without the CSRF token, the export, the deletion.

Frontend tests sit in `frontend/tests/` and run inside a Zäme checkout after
`zaeme modules frontend --link`: `mount(path, { get, external: [yourModule], modules: ["hello"],
permissions })` from `zaeme/testing` renders Zäme's app with your module against a fake API.

A CI job for your module: install Zäme and your package, run your pytest and
`python -m zaeme.core.i18n --module <package>`, then in Zäme's frontend
`zaeme modules frontend --link`, `npm run typecheck && npm test && npm run i18n && npm run build`.

## 11. Releasing

* A version per release, and a `source_url` where the source of exactly that version is.
* **Licence**: a module imports `zaeme.module_api` and runs in Zäme's process, so the combination is
  a work based on Zäme. License it under AGPL-3.0-or-later or a compatible licence (GPL-3.0-or-later,
  LGPL-3.0, MIT, BSD, Apache-2.0). Under AGPL §13 the users of an instance must be offered the
  source of the modules it runs too: Zäme lists every loaded module with its `source_url` in
  *Hilfe → Über Zäme* and on `/api/instance`. This is our reading of the licence, not legal advice.
* Publish hashes (operators install with `--require-hashes`), sign your releases and keep a changelog.

## 12. For operators

* **Install** the package next to Zäme, in the API's and the worker's environment
  (`pip install zaeme-module-hello==0.1.0`). With Docker: a requirements file with hashes,
  e.g. `config/modules.txt` (`pip-compile --generate-hashes`), and in `.env`
  `ZAEME_MODULES_FILE=config/modules.txt`; `docker compose up -d --build` builds the backend,
  worker and frontend images with it (the frontend image copies the modules' sources and
  typechecks them; one that doesn't fit fails the build, not the browser). The default,
  `docker/modules.none.txt`, installs none.
* **Allow** it: `ZAEME_MODULES__EXTERNAL=hello` (comma-separated) in `.env`, or
  `modules: {external: [hello]}` in `config/zaeme.yaml`. The API and the worker must see the same
  list (in compose both read `.env` and `config/`; with systemd give both units the same environment).
* **Restart** the API and the worker after installing, upgrading or removing a package. Switching
  a module on and off on the *Module* page needs no restart.
* **Check**: `zaeme modules list` shows every module, broken ones with the reason, and installed
  ones that are not allowed. `/api/instance` lists the loaded external modules (key, version,
  source, broken or not) for a hosting service.
* **Uninstall** without losing data: remove the package and restart. Its data, settings and the
  board's switch stay in the data directory and come back when it is installed again; the
  *Module* page lists it as no longer installed. Before you uninstall a module for good, ask
  whether its data must be kept (Art. 958f OR): it stays in the repository in any case.
