# Budget (module `budget`)

A budget per fiscal year, shown next to the actual figures in the annual accounts.

## What it does

* *Bookkeeping → Budget*: one amount per income and expense account for a fiscal year, next to
  last year's budget and last year's actual figures. Amounts are positive, expenses too; an empty
  field counts as 0. Totals and the planned result are worked out on saving.
* The year picker also offers the coming year, so the budget can be prepared for the general
  assembly.
* *Copy last year's budget* fills a year that has none (accounts closed since are left out).
* The income statement of the annual accounts gets the columns *Budget* and *Variance* (actual
  minus budget); less income or more expense than planned is shown in red. A year in progress is
  compared with the budget for the whole year.

## Who can use it

* Read: `finance.read` (board, treasurer, auditors, administrator).
* Edit and copy: `finance.write` (treasurer, administrator).

## Data

* `budget/<year>.yaml`, one file per fiscal year: account → amount as a string, for example
  `Income:3000-Mitgliederbeitraege: '2500.00'`. A fiscal year that does not follow the calendar
  year is named after both years (`2025-26.yaml` for `2025/26`).
* Each save is one commit. The ledger stays untouched: a budget is a plan, not a booking.
* No personal data, so nothing in the DSG export.
* Code: `backend/src/zaeme/modules/budget/`, `frontend/src/modules/budget/`.

## Needs / works with

Needs nothing else. The annual accounts (`/api/finance/reports`) ask it for the budget columns
while it is on.

## Limits

* Only the income statement; no budget for balance sheet accounts.
* One budget per year, no versions or scenarios (the git history keeps earlier states).
* The budget of a closed fiscal year can no longer be changed.

User guide: [Budget](../../../../../docs/FEATURES.md#budget)
