# API tokens (module `tokens`)

Lets another program (a spreadsheet, a script, the association's website) read member or
bookkeeping data without a password: read only, with an expiry date, revocable at any time.

## What it does

* A login creates a token under **Administration → API tokens**: a name, what it may read
  (*See the member list* and/or *Read bookkeeping and reports*, only what the login itself may) and
  an expiry date (90 days suggested, at most 366).
* The token is shown **once**, with an example request. The program sends it as
  `Authorization: Bearer <token>`.
* A token answers **GET requests only**, on the routes of its scope: member list and CSV export,
  journal, reports, invoices and their PDFs, documents for all members, the assemblies members see,
  the groups of its login, the supporters list. Never board-only documents, assemblies still being
  planned, own data, the dashboard or the data export. Any write is refused (`403`).
* A token never reads more than its login can **now**. It ends for good (`401`) when that login's
  password changes, two-factor login is switched on, off or reset, or the login loses
  `tokens.manage`. Inactive, deleted, expired and revoked tokens answer `401` too.
* The list shows scope, expiry and **last use**; *Revoke* ends a token at once.

## Who can use it

Permission `tokens.manage`: board, treasurer, administrator. Each manages their own tokens;
administrators see and revoke those of every login (for example when someone leaves the board).

## Data

* `.zaeme/tokens.json` on the server: only the SHA-256 hash of each token, with name, scope,
  expiry and last use. Never committed, never in a backup: after a restore on another server, the
  tokens have to be created again.
* Events `token-created` and `token-revoked` in `log/<year>.jsonl` (token number and name, never
  the token), each a commit.
* DSG export: the login's tokens with scope, expiry and last use.

## Needs / works with

Needs no other module. Reads through the permissions of core and of the modules whose GET routes
accept a token (invoices, documents, assembly, groups, donations).

## Limits

* Read only; no token can change anything.
* At most 20 working tokens per login; expired and ended ones stay listed until revoked but do not
  count.
* A program that keeps sending wrong tokens is blocked for 15 minutes (`429`).
* Switching the module off stops all tokens; they work again when it is switched on.

## Code

`backend/src/zaeme/modules/tokens/` (`core.py`, `api.py`; the bearer check in `api/deps.py`),
`frontend/src/modules/tokens/`.

User guide: [API tokens](../../../../../docs/FEATURES.md#api-tokens)
