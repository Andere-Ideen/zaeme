# TWINT (module `twint`)

Show the association's TWINT codes where people pay, and book TWINT's payouts per code.

## What it does

* Stores codes the association got from TWINT's portal or club offer, best one per purpose: a
  payment link (Zäme draws the QR code) or TWINT's picture (PNG, JPEG, WebP or PDF).
* A code can belong to a **group** (shown on its page to the group's members) or an **event**
  (shown to every login, and on the public sign-up page while the event is public and planned).
* *To print (PDF)*: an A4 poster with the association's name, the code's name and a large QR code.
* *TWINT payouts*: per code the gross amount and fee from TWINT's statement, the statement as
  voucher.
* A code no longer used is archived, never deleted.

## Who can use it

* `twint.manage` (treasurer, admin): every code, with income account and project.
* Group leaders and event managers: add and edit their own codes, without account and project.
* `finance.read` sees all codes and payouts; `finance.write` books payouts.

## Data

* Codes in `twint/T0001.yaml` (`name`, `link` or `image`, `group`, `event`, `account`, `project`,
  `note`, `archived`); pictures under `twint/images/`.
* A payout: one booking per code, *1090 TWINT clearing (net) + 6900 fees / income account
  (gross)*, `kind: twint`, meta `twint` (the code), with the code's project tag. Both accounts are
  opened on first use (clearing by role `twint`).
* Statements under `documents/<year>/twint/`.
* The bank import then books *bank / 1090*; the clearing account is back at zero (*Not at the bank
  yet* shows the rest).
* No member data; nothing in the DSG export.
* Code: `backend/src/zaeme/modules/twint/`, `frontend/src/modules/twint/`.

## Needs / works with

Needs nothing. Uses `groups` and `events` for attaching codes, `bank` for the payout from TWINT,
projects (core) for the tag.

## Limits

Zäme does not make TWINT codes (TWINT has no public interface for it) and does not read TWINT's
statement automatically: the amounts are typed in. Off by default.

User guide: [TWINT](../../../../../docs/FEATURES.md#twint)
