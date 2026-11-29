# Membership fees (module `invoices`)

Invoices to members with a Swiss QR-bill: the annual fee run, single invoices, PDF letters and payments.

## What it does

* **Fee run**: one invoice per current member (on the invoice date) of the chosen categories, at
  the category's fee. A category with fee 0 gets none. Running it again for the same period skips
  members already invoiced (a cancelled invoice does not count).
* Single invoices from the member page, and the fee invoice when an application is accepted.
* QR-bill in CHF or EUR: RF creditor reference (ISO 11649) with a normal IBAN, QR reference with a
  QR-IBAN.
* A4 letter for a Swiss window envelope (window right or left), in the member's language; batch PDF
  of all open invoices sorted by postcode, with a cover page.
* Record a payment (full or partial) on the invoice.
* Cancel by reversing the invoice booking; reminder fees on it are reversed with it.
* With `households` on: one invoice per household to the contact person.

## Who can use it

* `finance.read` (board, treasurer, auditor, admin): invoice list, batch PDF, every invoice.
* `finance.write` (treasurer, admin): fee run, payments, e-mail sending.
* A member sees and prints their own invoices (*My data*); a covered household member sees the
  household's invoices read-only.

## Settings

Association address and IBAN or QR-IBAN (needed for the QR part), `envelope_window`, and the
categories with their `fee` (`household: true` for a per-household fee) in `settings.yaml`.

## Data

* Bookings only, no invoice files. The invoice: `kind: invoice`, meta `invoice` (`R2026-0001`),
  `member`, `reference`, `due`, `period` (and `household`, `covers`). Payments: `kind: payment`;
  reminder fees: `kind: charge`; cancellation: `kind: storno`. The status (open, overdue, partly
  paid, paid, cancelled) is derived from these bookings.
* The PDF as issued: `documents/<year>/invoices/R2026-0001.pdf`, and reminder letters as sent:
  `documents/<year>/reminders/R2026-0001-2.pdf`. Never overwritten; kept as vouchers.
* The DSG export lists the member's invoices.
* Code: `backend/src/zaeme/modules/invoices/`, `frontend/src/modules/invoices/`; the bookings
  themselves are in `core/ledger.py`, the QR-bill in `core/qr.py`, the letter in `core/pdf.py`.

## Background jobs

`archive-invoices`: renders and commits the PDFs of new invoices and reminders, one commit per job.
It waits (retries every 6 hours) while the address or IBAN is missing, so the original always has
its QR part. `zaeme archive-invoices <data dir>` archives older invoices afterwards, marked as such.

## Needs / works with

Needs nothing. Used by `reminders` (required), `bank` (matches payments), `mail` (*Send open
invoices by e-mail*; the batch PDF then holds only members without an address), `households`,
`applications`.

## Limits

No invoice is ever deleted or edited: cancel and invoice again. No default interest. Only CHF and EUR.

User guide: [Invoices and QR-bill](../../../../../docs/FEATURES.md#invoices-and-qr-bill)
