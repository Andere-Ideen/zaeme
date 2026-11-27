# Example data directory

`data_dir/` is a complete Zäme data directory for the fictional association
"Musikverein Zäme" (German). It contains six members, five logins, membership
fee invoices, payments and bookings for 2026, a working group with messages and
meetings, a budget and two custom member fields. All modules are on except the
online application. All persons are invented.

Copy it before use, so the example in this repository stays unchanged:

```bash
cp -r examples/data_dir ~/zaeme-example
.venv/bin/zaeme serve ~/zaeme-example        # API on http://127.0.0.1:8000
cd frontend && npm run dev                    # app on http://localhost:5173
```

On first start Zäme creates a git repository inside the copy (commit
"Datenverzeichnis übernommen"), so every later change is versioned there and
never ends up in the surrounding project repository.

Logins (password `demo-passwort-1` for all):

| Login | Role |
|---|---|
| `anna` | admin, board |
| `beat` | treasurer |
| `carla` | auditor |
| `dario`, `erika` | plain members |

You can also look at the files directly: `bean-check data_dir/ledger/main.beancount`
validates the books, and `members/*.yaml` shows what is stored per member.

To regenerate it (for example after a format change):

```bash
rm -rf examples/data_dir
.venv/bin/zaeme demo examples/data_dir
rm -rf examples/data_dir/.git examples/data_dir/.zaeme
```

A French or English version comes from `zaeme demo --lang fr` / `--lang en`.

# Example module

`zaeme-module-hello/` is the smallest module developed outside Zäme's source tree: a Python
package with an entry point that adds routes, a worker job, settings, translations and SPA pages
(the board writes a greeting, members see it on the start page). Start your own module from it;
the guide is [docs/MODULES-AUTHORS.md](../docs/MODULES-AUTHORS.md). Its tests run from its folder
without installing it: `cd examples/zaeme-module-hello && ../../.venv/bin/pytest`.
