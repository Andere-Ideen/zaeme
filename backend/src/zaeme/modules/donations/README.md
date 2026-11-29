# Donations (module `donations`)

Book donations per donor, see them per year, and issue the yearly donation receipt as a PDF.

## What it does

* *Bookkeeping → Donations*: the donations of a calendar year (the tax year) per donor.
* **Book a donation**: donor, date, amount, money account, income account (default *3100*),
  optional text and project. A wrong donation is reversed; it then no longer counts.
* **Donors** are members or external donors (people or organisations, with name and address). An
  external donor's details can be deleted once the retention period (`member_retention_years`)
  has passed since the last donation; the bookings keep the name.
* **Donation receipt**: one letter per donor and year with every donation, the total, the note
  that nothing was given in return, and the tax exemption text. Without that text it is only a
  thank-you letter.
* **Issuing** gives each donor of the year without a valid receipt a number (`2026-D0001`), with
  an optional minimum amount. Before issuing, the link gives an unnumbered draft.
* **Corrections**: a donation reversed or added after issuing makes the receipt *outdated*.
  Issuing again gives a new number (`2026-D0001-2`) that *replaces* the old one; if every donation
  was reversed, the receipt is *withdrawn*. Old PDFs stay as they went out.
* **Batch print**: the receipts just issued, or all valid ones of the year, in one PDF sorted by
  postcode.
* **Supporter levels**: key, label, minimum amount, period in months, optional project. A donor's
  level and the day it ends are worked out from the donation bookings.

## Who can use it

* Donations, receipts, supporter list: `finance.read` (board, treasurer, auditors, administrator).
* Donor addresses: `members.read` (board, treasurer, administrator; not auditors).
* Book, edit donors, issue receipts, set levels: `finance.write` (treasurer, administrator).
* A member who donated sees their own receipts under *My data*.
* `GET /api/donations/supporters` works with a read-only API token (scope *read the books*); the
  e-mail address only when the token also has `members.read`.

## Settings

In `settings.yaml`: `donation_exemption` (the tax office's exemption text), `donation_signer`,
`supporter_levels`.

## Data

* `donors/D0001.yaml`: external donors.
* Bookings `kind: donation` with meta `donor` (and `member` for a member).
* Events `donation-receipt` (number, donor, year, date, the donations listed, `replaces`) and
  `donation-receipt-void`.
* Archived PDFs: `documents/<year>/donations/<number>.pdf`.
* DSG export: the member's donations and issued receipts.
* Code: `backend/src/zaeme/modules/donations/`, `frontend/src/modules/donations/`.

## Background jobs

`archive-donation-receipts`: renders each issued receipt once and commits it as a voucher;
printing it again gives that file.

## Needs / works with

Needs nothing else. Uses projects and `tokens` (the supporter list for other systems).

## Limits

* Zäme does not check the tax exemption: only the cantonal tax office grants it.
* No sending of receipts by e-mail.

User guide: [Donations](../../../../../docs/FEATURES.md#donations)
