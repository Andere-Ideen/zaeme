# E-mail (module `mail`)

Sends what Zäme otherwise prints: invoices, reminders, invitations, group messages and circulars.

## What it does

* Mails open invoices as PDF, reminders (when created with *Send by e-mail*), login invitations
  and *Forgot your password?* links.
* Carries the mails of other modules: group messages and meetings, assembly invitations, event
  confirmations, the applicant's confirmation, notices of new expense claims.
* **Circulars**: *Members → E-mail this selection* picks recipients by status, category and one
  group, shows who has no address or has unsubscribed, then sends. Deceased members are never
  mailed.
* Each mail is in the member's language; replies go to the association's address. Circulars end
  with a note on how to unsubscribe.
* The settings page shows the mail status, failed messages and *Send test e-mail*.

## Who can use it

* Circulars: `mail.send` (board, admin).
* Members opt out of circulars and automatic-group messages with *No circulars by e-mail*
  (member flag `no_group_mail`); messages of their own working groups still reach them.

## Settings

SMTP is part of the instance configuration (`ZAEME_SMTP__*`, `config/zaeme.example.yaml`), never of
the data. Without it the module cannot be switched on. `smtp.dry_run` writes each message as
`.eml` into `.zaeme/outbox/` instead of sending. See [HOSTING.md](../../../../../docs/HOSTING.md).

## Data

* No record files of its own. Message bodies are never stored.
* Event log: `mail` (recipient member ID, subject, invoice; per delivery) and `circular` (author,
  subject, filter, recipients' member IDs).
* Until committed, deliveries are noted in `.zaeme/mail-sent.jsonl`.
* DSG export: the `no_group_mail` flag and the circulars sent to the member.

Code: `backend/src/zaeme/modules/mail/` (`circulars.py` picks recipients), `frontend/src/modules/mail/`.

## Background jobs

* `mail`: renders attachments and sends one message over SMTP; retried up to six times with growing
  intervals.
* `password-reset`: makes the single-use reset link and mails it.
* `mail-log`: moves the delivery notes into the event log in one commit (also while the module is
  off, so a delivery that happened is always recorded).

## Needs / works with

Needs SMTP on the server. Used by `invoices`, `reminders`, `groups`, `assembly`, `events`,
`applications`, `expenses`. Other code asks `ctx.has("mail")`, which covers both SMTP and the
board's switch.

## Limits

Sends only (SMTP); it does not read a mailbox. Switching the module off drops queued mails. Without
it everything works by printing.

User guide: [Sending by e-mail](../../../../../docs/FEATURES.md#sending-by-e-mail)
