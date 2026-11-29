# Core: members and bookkeeping

What every association has and no module can switch off: members with their logins, roles,
bookkeeping, projects, annual accounts, settings and the data repository.

## What it does

* **Members**: one file per member (`M0001` …) with categories, statuses (Application, Member,
  Resignation declared, Resigned, Excluded, Deceased, External), joining and leaving dates, function,
  internal notes, *No reminders*. List with search and filters; CSV export of all members (no
  internal notes, custom fields as `custom.<key>`). One e-mail address per member (it is also a
  sign-in name). Bulk import only on the command line: `zaeme import-members <dir> members.csv`
  (all or nothing).
* **Logins**: no self-registration. An administrator creates a login on the member page; the
  invitation link (e-mail or shown once) is valid 14 days, used once. Passwords: at least 10
  characters, not only lowercase. *Forgot password* (with the `mail` module) sends a two-hour link and
  never reveals whether a login exists. Failed sign-ins block for 15 minutes; a session lasts about
  8 hours (`ZAEME_SESSION_MAX_AGE`). A new password ends all other sessions, open links and API tokens.
  Optional two-factor login (TOTP, eight recovery codes shown once).
* **Self-service** (*My data*): contact details, language for letters, member-editable custom
  fields, own invoices, password, two-factor, *No circulars by e-mail*, data export (Art. 25 DSG),
  resignation.
* **Resignation** (Art. 70 ZGB): the effective date is the end of the fiscal year after the notice
  (0–6 months, from the settings), shown before the member confirms; the status becomes *Resigned*
  on that date.
* **Retention**: personal data can be deleted only after the retention period (default 5 years
  after the leaving date, Art. 61a ZGB). Deletion removes the member file, the login, its
  two-factor setup and tokens, and what modules keep; bookings and vouchers stay 10 years (Art. 958f
  OR) with the member number. Modules can block it (an item still lent, payslips to keep).
* **Custom member fields** (`member_fields`): text, number, date or choice; board only, visible, or
  visible and editable for the member. Removing a field keeps the values.
* **Bookkeeping** in beancount: forms *Income*, *Expense*, *Transfer*; numbered vouchers
  (`2026-0001`); receipts (PDF, JPEG/PNG/WebP, TXT/XML/CSV, up to 15 MB; photos shrunk to 2000 px
  and stripped of metadata, HEIC refused). Entries are never edited or deleted: **Reverse** books the
  opposite with reason and date. Every change is validated; an invalid one is refused.
* **Chart of accounts** after the Swiss KMU chart; new accounts (3–6 digits) in the app, no renaming
  or closing there. Money accounts carry `role: "money"` in `ledger/accounts.beancount`.
* **Projects** (cost centres): tag `#projekt-<key>`, result per project; *Change project* = reversal
  plus new booking in one commit. A project with entries can only be closed.
* **Annual accounts**: income statement and balance sheet with prior year, result per project,
  printable. **Year-end closing**, oldest year first: checks the books, the year's end, the balance
  and `git fsck`; then refuses entries in that year and sets the tag `abschluss-<year>` (GeBüV).
  No closing entries are needed.
* **Settings** and the **modules switch** (*Administration → Modules*; switching off deletes
  nothing and never hides data from the DSG export).

## Who can use it

| Permission | Roles |
|---|---|
| own data, invoices, export, resignation | every login |
| `members.read` see the member list | board, treasurer, admin |
| `members.write` create and edit members | board, admin |
| `finance.read` books and reports | board, treasurer, auditor, admin |
| `finance.write` book, invoice, close the year | treasurer, admin |
| `repo.manage` backup, integrity check, push/pull | treasurer, admin |
| `users.manage` logins and roles | admin |
| `settings.manage` settings, modules, git remote | admin |

Modules add their own permissions. The last active administrator cannot be removed; deactivating
a login takes effect at once.

## Settings

`settings.yaml`, validated by `core/settings.py`: name, address, e-mail, IBAN/QR-IBAN, currency,
default language, fiscal year start month, resignation notice, retention years, commercial
register, categories and fees, custom member fields, projects, envelope window, statutes and
privacy links, git remote and auto-push, `modules:` (none = all on, for older data directories),
and each module's namespace.

## Data

* `members/M0001.yaml`, `access/users.yaml` (password hashes, roles), `settings.yaml`.
* `ledger/main.beancount`, `ledger/accounts.beancount`, `ledger/years/<year>.beancount`;
  receipts under `documents/<year>/`.
* `log/<year>.jsonl`: the event log (member IDs only).
* `.zaeme/` (never committed, not in the backup): session key, two-factor secrets, job queue,
  pending uploads.
* Every change is one git commit by the signed-in person; system changes are marked `[system]`.
  The backup is a git bundle; a private git remote can be pushed after every save.
* Records are YAML and can be edited by hand: comments stay when the app saves, a broken file is
  reported with its name and line; quote a text that looks like a number, date or yes/no
  (`postcode: '0123'`). Older `.json` records are converted once, in one commit (`zaeme migrate`).
* DSG export: member record, login (no password), bookings about the member, events about them,
  plus every module's part (also of modules switched off).

## Background jobs

Worker: git push, and hourly housekeeping (resignations take effect, unconfirmed uploads deleted
after a week, finished job records after 30 days). Failed jobs are retried six times.

## Code

`backend/src/zaeme/core/` (`members.py`, `auth.py`, `ledger.py`, `projects.py`, `repo.py`,
`settings.py`, `modules.py`), `backend/src/zaeme/api/routes/`, `frontend/src/pages/`.
Architecture: [ARCHITECTURE.md](../../../../docs/ARCHITECTURE.md).

User guide: [Managing members](../../../../docs/FEATURES.md#managing-members),
[Bookkeeping](../../../../docs/FEATURES.md#bookkeeping),
[Annual accounts](../../../../docs/FEATURES.md#annual-accounts-and-year-end-closing),
[Data, backup and sharing](../../../../docs/FEATURES.md#data-backup-and-sharing)
