# Bank import (module `bank`)

Upload a bank file from any Swiss e-banking and book its lines after a preview.

## What it does

* Reads ISO 20022 camt.053 (statement), camt.054 (credit notification) and camt.052 (intraday)
  XML files. A batch credit with many QR payments becomes one line per payment.
* Proposes per line:
  * **Invoice payment**: by QR or RF reference, invoice number in the text, or amount and name.
  * **Expense payment** (`expenses` on): by claim number from the pain.001 file, or amount and the
    member's IBAN.
  * **Wage payout** (`employment` on): by payslip number (`L2026-0001`), or amount and the
    employee's IBAN.
  * **Other booking**: to an account you pick, optionally on a project. A TWINT credit gets the
    TWINT clearing account suggested (`twint` on).
  * **Already imported** (skipped) or **not bookable** (foreign currency, closed fiscal year).
* Notes on partial payments, overpayments, invoices already paid or cancelled, claims already paid
  by hand.
* The association's own IBAN maps to *Bank* (1020); another IBAN is mapped once and can be
  remembered.

## Who can use it

`finance.write` (treasurer, admin) only.

## Settings

`bank_accounts` in `settings.yaml`: IBAN to ledger account, written when you tick *remember*.

## Data

* Ticked lines are booked in one commit. Every booking gets meta `bank_ref` (the line's id, so a
  line is never booked twice, also with overlapping exports) and `document`; invoice payments are
  `kind: payment`, claim and wage payouts the kind of their module.
* The file is stored once as the voucher of all those bookings:
  `documents/<year>/bank/<date>_<last 4 of IBAN>_<id>.xml`.
* Uploads waiting for confirmation are in `.zaeme/imports/` (never committed); *Cancel* deletes
  one, the worker's housekeeping deletes those older than a week.
* No member data of its own; nothing in the DSG export.
* Code: `backend/src/zaeme/modules/bank/` (`core.py`: parsing and matching, pure functions),
  `frontend/src/modules/bank/`.

## Needs / works with

Needs nothing. Matches invoices only while `invoices` is on; claims with `expenses`; payouts of any
module through its `bank_candidates` / `bank_pay` hooks (`employment`); `twint` for the clearing account.

## Limits

No connection to the bank (files only), no outgoing payment files (those come from `expenses` and
`employment`). An amount that differs from an approved claim is left for booking by hand.

User guide: [Bank file import](../../../../../docs/FEATURES.md#bank-file-import)
