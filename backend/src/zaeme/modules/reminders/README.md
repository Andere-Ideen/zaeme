# Reminders (module `reminders`)

Reminder levels with deadlines and fees for overdue invoices, and the reminder letters.

## What it does

* *Invoices → Reminders* lists the open invoices whose next level is due.
* Default levels: a payment reminder 10 days after the due date (free), then a first and second
  reminder 20 days after the previous deadline each (fees 5.00 and 10.00).
* Creating reminders records each one, books its fee onto the invoice (paid through the same QR
  reference, income *Other income*), sets a new deadline and gives the letters as one PDF.
* A level is never sent twice. An invoice without a due date counts as due 30 days after its
  invoice date. Members marked *No reminders* are skipped.
* *Sent* keeps the latest batches for printing again, with the invoices as they stand now.
* Letters in the member's language; with `mail` on, members with an address get theirs by e-mail.

## Who can use it

`finance.read` (board, treasurer, auditor, admin) sees the list and prints batches;
`finance.write` (treasurer, admin) creates reminders.

## Settings

`reminders:` in `settings.yaml`: `pay_days` (new payment period after a reminder, 1 to 90, default
20) and `levels`, each with `after_days`, `fee`, and an optional `title` and `text`.

## Data

* Each reminder is an event `reminder` in `log/<year>.jsonl` (invoice, member, level, new due date,
  batch).
* A fee is a booking `kind: charge` with meta `invoice`, `member`, `reminder_level`; reversed with
  the invoice when it is cancelled.
* Each letter is archived as sent under `documents/<year>/reminders/` (by the `archive-invoices`
  job of `invoices`).
* The member flag `no_reminders` is in the member file.
* Code: `backend/src/zaeme/modules/reminders/`, `frontend/src/modules/reminders/`.

## Needs / works with

Needs `invoices`. Uses `mail` for sending by e-mail.

## Limits

Swiss law has no statutory reminder steps: charge fees only if the statutes or fee regulations
provide for them. Default interest (Art. 104 OR) is not charged. No debt collection.

User guide: [Reminders](../../../../../docs/FEATURES.md#reminders)
