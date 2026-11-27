# Changelog

Every release of Zäme, newest first. The version is the same for the API (`backend`), the worker
and the SPA (`frontend`).

## 0.2.0-beta

The first public release, a beta: try it with your association's data, and keep your current
tools until you are sure.

* **Members**: member register with its own login per member (invitation link, two-factor login,
  forgot password, optional login with OpenID Connect), custom member fields, resignation by the
  rules of Art. 70 ZGB, retention periods (Art. 61a ZGB), the personal data export (DSG), external
  people without membership.
* **Bookkeeping**: double-entry bookkeeping with beancount and a Swiss chart of accounts, vouchers,
  reversals instead of edits, projects / cost centres, annual accounts with the prior year,
  year-end closing.
* **Optional modules** (19): fee invoices with Swiss QR-bills, reminders, bank import
  (camt.052/053/054), e-mail and circulars, online membership application, groups with meetings,
  date polls and calendar feeds, budget, expense claims and work bills with pain.001 payouts,
  general assembly (Art. 64–68 ZGB), households, donations with yearly receipts and supporter
  levels, inventory and lending, association documents, address books per group (CalDAV/CardDAV),
  read-only API tokens, public events with sign-up, employment and pay, login with OpenID Connect,
  TWINT codes and payouts. Your own modules as Python packages.
* **Languages**: German, French, Italian and English (the Italian texts are not yet reviewed by a
  native speaker).
* **Running it**: three containers with Docker Compose, all data in one git repository.
