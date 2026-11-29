# Expenses (module `expenses`)

Members and external people bill expenses and work; the treasurer approves, books and pays them
with a payment file for the e-banking.

## What it does

* A member submits a claim under *Expenses*: **expense** (date, amount, text, the receipt as PDF
  or photo) or **work** (hours × hourly rate, or an amount; their own bill attached, otherwise
  Zäme makes a work report PDF as the voucher).
* Status: *submitted*, *approved*, *paid*, *rejected* (with reason), *withdrawn*. The member can
  withdraw a claim until it is decided. Nothing is ever deleted.
* **Approve**: expense account, booking date, optionally a project. Books *expense / owed to the
  member*; the receipt is the voucher. **Reject** books nothing.
* **Payment file**: pain.001 (ISO 20022, Swiss Payment Standards) with every approved, unpaid claim
  whose person has an IBAN, one payment per claim, debited to an IBAN you choose (never a
  QR-IBAN), execution date today or later, CHF or EUR. Needs the association's address and
  country in *Settings*. Zäme pays nothing itself.
* **Book the payment** by hand (tick claims, bank account, date) or through the bank import, which
  recognises the claim number (end-to-end id) or amount and IBAN.
* Work bills: whoever bills says whether they are self-employed. If not, the treasurer sees a note
  (it is a wage; up to CHF 2,500 a year without AHV, above it belongs in *Employment & pay*) and
  what the person billed for work that year.
* A treasurer who approves or pays their own claim may; the claim is marked *self-approved* /
  *self-paid* for the auditors.

## Who can use it

* Submit and see their own claims: every login, also people with the member status *External
  (not a member)*. They enter their IBAN under *My data* (member field `iban`).
* Read all claims: `finance.read` (board, auditors). Approve, reject, pay, enter a claim for
  someone: `finance.write` (treasurer, administrator).

## Data

* `expenses/<id>.yaml` (`S2026-0001`), receipts and work reports under
  `documents/<year>/expenses/`.
* Bookings: approval `kind: claim`, payment `kind: claim-payment`, both with meta `claim: <id>`,
  against `Liabilities:2000-…:<member id>` (`Ledger.payable_account()`). The status comes from the
  ledger: a reversed payment makes the claim unpaid again; a reversed approval cancels it, refused
  while the payment stands.
* DSG export: the member's claims (`expense_claims`).
* Code: `backend/src/zaeme/modules/expenses/`, `core/pain001.py`, `frontend/src/modules/expenses/`.

## Needs / works with

Needs nothing else. Uses `mail` (the treasurers get an e-mail on each new claim, else the
association's address), `bank` (payments recognised in the statement), projects, and the
treasurer's dashboard card *Open expense claims*.

## Limits

* No sending of payments to the bank: the file is uploaded and released in the e-banking.
* No payroll: wages go to [Employment & pay](../employment/README.md).

User guide: [Expense claims](../../../../../docs/FEATURES.md#expense-claims)
