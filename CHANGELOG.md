# Changelog

Every release of Zäme, newest first. The version is the same for the API (`backend`), the worker
and the SPA (`frontend`).

## 0.2.1-beta

A smaller release with two themes: a workflow optimized for the integration with zaeme.io, our
upcoming hosting service for Zäme, and a first big cleanup of the documentation.

* **Integration with zaeme.io** (and any hosting service that is also the login provider): an
  association set up with OpenID Connect starts with one way in, the provider account.
* **Documentation cleaned up.** Much of it was written with AI help and said too much, too often.
  It is now about half as long and says each thing once: every module has its own README with the
  details, the guide is a short how-to per area, and the website explains in plain words why your
  data are plain files with a full history (new page *Your data*). Not every trace of the old
  style is gone yet; we keep working on it.
* **Invitations of logins linked to OpenID Connect** lead to the provider: the page says the login
  is already linked and shows "Log in with *label*" first. A Zäme password is an optional, folded
  emergency access (only for when the provider fails, and for export and moving to self-hosting),
  or, with password login off, not offered at all (the API refuses it with `409`, and the link
  ends with the first sign-in through the provider). The provisioning answer adds
  `invite_needed` and `password_login` for hosting services; `invite_link` stays.
* **Copyright and licences** follow the REUSE specification 3.3: `REUSE.toml` states copyright and
  licence for every file, `LICENSES/` holds the texts. The DejaVu Sans font now also names the
  licence of its Arev glyphs (`LICENSE-Arev.txt`), which was missing.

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
