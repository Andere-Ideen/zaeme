# Online application (module `applications`)

A public form where people apply to join; the board accepts or rejects them.

## What it does

* Public form at `/apply` (the settings page shows the full address for your website): name,
  address and e-mail required; house number, phone, birth date, language and a message optional.
  Each category is shown with its fee.
* Asks consent to the statutes (only when a statutes link is set) and to data processing (always,
  with the privacy notice linked when set). The time of each consent is kept.
* The application becomes a member with status *Application* (`applicant`); the dashboard counts
  them. With e-mail, the applicant gets a confirmation and the association a notice.
* **Accept** with an entry date, optionally invoicing this year's fee. **Reject** deletes the
  record: the person never became a member.
* If the e-mail already belongs to a member, the form says nothing (it must not reveal who is a
  member); the application shows a warning and cannot be accepted until that is cleared up.
* Spam protection without third parties: a hidden honeypot field, a signed form token that must be
  at least 3 seconds and at most a day old, at most 5 applications per address and hour.

## Who can use it

* Applying: anyone, no login.
* Accepting and rejecting: `members.write` (board, admin). Invoicing the fee at the same time also
  needs `finance.write` (treasurer, admin); otherwise the treasurer invoices later.

## Settings

`statutes_url` and `privacy_url` in `settings.yaml` (*Settings*). With the `documents` module,
the statutes link can point to the current statutes; the application keeps the version the
applicant saw.

## Data

* The applicant is a normal member file with status `applicant` and an `application` block (date,
  message, consents).
* Event log: `application`, `application-accepted` (entry date, invoice number),
  `application-rejected` (member number only).
* Accepting with fee books an ordinary invoice in the ledger.

Code: `backend/src/zaeme/modules/applications/`, `frontend/src/modules/applications/` (public route
`/api/apply`).

## Needs / works with

Needs nothing. Uses `mail` for confirmations, `invoices` for the fee invoice, `documents` for the
statutes link.

## Limits

No payment when applying and no extra questions besides the message; the fee is invoiced on
acceptance.

User guide: [Online membership application](../../../../../docs/FEATURES.md#online-membership-application)
