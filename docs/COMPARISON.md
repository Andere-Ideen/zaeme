# Zäme compared with other Swiss association software

An honest, side-by-side comparison of how Zäme stands against the cloud and desktop tools Swiss associations (*Vereine*) actually use for members, fees, governance, and bookkeeping — and what makes open, plain-text software different.

**Updated Nov 2026** `10 tools compared` `19 optional modules` `AGPL-3.0 open source` `CHF 0 self-hosted`
{: .badges }

**English** · [Deutsch](COMPARISON.de.md) · [Français](COMPARISON.fr.md) · [Feature guide](FEATURES.md)
{: .lang }

> Researched 23 November 2026 from each vendor's public website, price pages and Swiss comparison lists (see [Sources](#sources)); the rows *Letters and e-mails in each member's language* and *Calendars, address books and logins on open standards*, and the vendor cells of *Address books for phones and mail programs*, were researched on 26 November 2026. The Zäme column reflects the current feature set as of 26 November 2026. Vendor pages are marketing: a feature counts as present only if the vendor says so. Prices change often — check before quoting them.
{: .note }

[TOC]

## Products compared

Two kinds of tools compete for the same treasurer:

* **All-in-one association software**: members, fees and books in one place
  (ClubDesk, Webling, DigitalMembers, Fairgate, hitobito, Membear).
* **Bookkeeping software** that associations use with a spreadsheet for members
  (Banana, CashCtrl, bexio).

| Product | Company, seat | Model | Data hosted in | UI languages | CHF per year, ~100 members |
|---|---|---|---|---|---|
| **Zäme** | open source (AGPL-3.0) | web app (Docker), self-hosted or run by a hosting service | wherever you run it | DE, FR, IT, EN (IT not yet reviewed by a native speaker) | **0** self-hosted (plus your own server) |
| [ClubDesk](https://www.clubdesk.ch) | reeweb ag, Basel | cloud | CH (vendor statement) | DE, FR, IT | 0 up to 50 members (limited) · 156 (S, 100) · 240 (M, 250) · 432 (L, 500), incl. VAT |
| [Webling](https://www.webling.ch) | uSystems GmbH, Winterthur | cloud | CH, two data centres in Zurich | DE, FR, IT, EN | 0 up to 50 (no books, no email) · 178.80 (100) · 310.80 (250) · 478.80 (500) |
| [DigitalMembers](https://digitalmembers.ch) | Truecode Engineering GmbH, Villigen AG | cloud + native app | Germany (Hetzner) | DE, FR, IT, EN | 99 (30) · 149 (100) · 269 (300) · 419 (500), excl. VAT |
| [Fairgate](https://www.fairgate.ch) | Fairgate AG, Dübendorf | cloud, modular | not stated | DE, FR, IT, EN | contacts free up to 100; finance module on quote (≈ 450 for 150 members, third-party estimate) |
| [hitobito](https://hitobito.com) | Hitobito AG, Bern | open source, self-hosted or cloud | CH (cloud plan) | multilingual (used trilingually by federations) | 0 self-hosted · 1 320 cloud (CHF 110/month, excl. VAT), no member limit |
| [Membear](https://www.membear.ch) | siebenberge gmbh, CH | cloud | not stated | DE, EN (site) | 0 (no member limit) · 90 with bookkeeping · 290 "Autopilot", incl. VAT |
| [Banana Accounting](https://www.banana.ch) | Banana.ch SA, Ticino | desktop program | your computer | 8 languages | 0 (max. 70 entries) · 89 (Professional) · 179 (Advanced) |
| [CashCtrl](https://cashctrl.com) | CashCtrl AG, Münchenstein | cloud | CH | DE, EN (PDFs also FR, IT) | 0 (1 user) · PRO price not published on the page; NPO discount on request |
| [bexio](https://www.bexio.com/de-CH/vereinssoftware) | bexio AG | cloud + app | CH (ISO 27001) | DE, FR, IT, EN | 420 (Basic, 1 user, excl. VAT); 50 % first-year voucher for associations until 31.12.2026 |

The Swiss Olympic list of association software (July 2024) also names GestiClub, Insieme (Curion),
Localclubs, Q3 Vereinssoftware, VereinWeb, VVV and, for team communication only, BeUnity, Klubraum
and Unite. SportMember, Vereinsplaner, easyVerein and Campai are German/Danish/Austrian products
that also sell in Switzerland. They are left out of the tables below because they are less used
here or do not handle Swiss bookkeeping.

## Feature matrix

✓ yes · ◐ partly, or only in a higher plan · – no · ? the vendor does not say
{: .legend }

### Members and self-service

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Member register with categories and status | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ | ◐ |
| Custom member fields | ✓ | ✓ | ✓ | ✓ | ✓ | ? | ✓ | – | ✓ | ◐ |
| Households / family memberships | ✓ (one invoice per household, fee per household or per member) | ? | ? | ✓ | ✓ | ? | ? | – | – | – |
| Groups, teams, federation hierarchy | ◐ (working groups with leaders, automatic groups per category; no federation hierarchy) | ✓ | ✓ | ✓ | ✓ | ✓ | ? | – | – | – |
| Login for every member | ✓ | ◐ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Members edit their own data | ✓ | ✓ | ✓ | ✓ (board approves) | ✓ | ✓ | ✓ | – | – | – |
| Members see and pay their own invoices | ✓ (with the archived originals; household members see the household's invoice read-only; with the modules also their donation receipts, payslips and loans) | ? | ? | ✓ | ? | ? | ✓ | – | – | – |
| Online membership application form | ✓ (spam protection without third parties; consent to statutes and privacy recorded; accepted with the first fee invoice) | ✓ | ✓ | ✓ | ✓ | ? | ✓ (with payment) | – | – | – |
| Online resignation with Art. 70 ZGB notice date | **✓** | – | – | ◐ (form, no date rule) | – | – | – | – | – | – |
| Retention rule for former members (Art. 61a ZGB) | **✓** | – | – | ? | – | – | – | – | – | – |
| Self-service data export (Art. 25 DSG) | **✓** (JSON with everything every module keeps, also from switched-off modules) | – | – | ? | – | – | – | – | – | – |
| Change history per member (who, when, what) | ✓ | ? | ◐ (recent changes) | ? | ? | ? | ? | – | – | – |
| Native mobile app | – (responsive web app for phones) | – | – | ✓ | – | – | – | – | – | ✓ (for users) |
| Digital membership card | – | – | – | ✓ | ◐ | ? | – | – | – | – |
| CSV import / export | ◐ / ✓ (import only on the server's command line, `zaeme import-members`, all or nothing; no import in the web app) | ✓ / ✓ | ✓ / ✓ | ? / ✓ | ? / ✓ | ? / ✓ | ? / ✓ | ◐ | ✓ / ✓ | ? / ✓ |

### Bookkeeping

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Double-entry bookkeeping | ✓ | ✓ | ✓ | ✓ | ? | – | ◐ | ✓ | ✓ | ? |
| Simple income/expense entry for volunteers | ✓ | ✓ | ✓ | ? | ✓ | – | ✓ | ✓ | – | ? |
| Swiss KMU chart of accounts | ✓ | ◐ | ✓ | ? | ✓ (own chart) | – | ? | ◐ | ✓ (own chart) | ? |
| Receipt attached to each entry | ✓ (photos shrunk and stripped of location; issued invoices, reminders, donation receipts and payslips too) | ? | ✓ | ✓ (AI reading) | ? | – | ✓ (photo/AI) | ✓ | ◐ | ◐ |
| Entries can't be edited, only reversed | **✓** | ? | ◐ (changes archived) | ? | ✓ (storno) | – | ? | – | ? | ? |
| Year-end closing locks the period | ✓ | ? | ✓ | ? | ? | – | ? | ◐ | ✓ | ? |
| Tamper-evident history (GeBüV) | **✓** (git, closing tags `abschluss-<year>`, integrity check `git fsck` + ledger) | ? | ◐ | ? | ? | – | ? | – | ? | ◐ (archive, Optima) |
| Balance sheet + income statement with prior year | ✓ | ✓ | ✓ | ✓ | ✓ | – | ✓ | ✓ | ✓ | ✓ |
| Budget and budget vs. actual | ✓ (module) | ✓ | ✓ | ✓ | ? | – | ◐ | ✓ | ? | ? |
| Cost centres / projects | ✓ (beancount tags; result per project in the annual accounts and as CSV; also on bank import, expense claims, donations, employments) | ✓ | ✓ | ? | ✓ | – | ? | ✓ | ✓ | ◐ |
| VAT (MWST) | – | ◐ | ✓ | ? | ✓ | ◐ (rate per article) | ◐ | ✓ | ✓ | ✓ |
| Several sets of books (Mandanten) | – | ◐ | ✓ | ? | ? | – | ? | ✓ | ◐ | ? |
| Read-only auditor access | ✓ | ? | ✓ | ? | ? | – | ✓ | ◐ (PDF dossier) | ◐ | ◐ |
| Open file format, usable with other tools | **✓** (beancount, YAML) | – | – | – | – | – | – | ◐ (own file) | – | – |

### Fees, invoices and payments

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Swiss QR-bill | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| QR-IBAN with QR reference and IBAN with RF reference | ✓ | ? | ◐ (QR-IBAN) | ? | ? | ? | ? | ? | ✓ | ? |
| Annual fee run by category | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ (recurring) | ? |
| Partial payments | ✓ | ? | ✓ | ? | ✓ | ? | ? | ? | ? | ? |
| Reminders (Mahnungen) | ✓ (levels with fees, booked on the invoice) | ✓ | ✓ | ✓ (automatic) | ✓ (with fees) | ? | ✓ | ◐ | ✓ | ? |
| Bank file import (camt.053/054) | ✓ (also camt.052 intraday; batch credits split per payment; a line is booked only once across overlapping exports; the file is kept as the voucher) | ◐ | ✓ | ✓ (format ?) | ✓ | – | ◐ | ✓ | ◐ | ◐ (e-banking link) |
| Automatic matching of payments to invoices | ✓ (QR/RF reference, invoice number in the text, or amount and name; with the modules on, also the payouts of expense claims and payslips) | ✓ | ✓ | ✓ | ✓ | ? | ✓ | ◐ (rules) | ✓ | ◐ |
| Invoices sent by e-mail | ✓ (optional, SMTP, with retries) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ? | ✓ | ✓ |
| Batch print for members without e-mail | ✓ (one PDF, sorted by postcode) | ✓ | ✓ | ✓ (Swiss Post A-Mail) | ✓ | ? | ? | ? | ? | ? |
| Letters and e-mails in each member's language | ✓ (DE, FR, IT, EN chosen per member: invoices, QR payment part, reminders, assembly invitations, donation receipts, payslips, e-mails) | ? | ◐ (QR payment part language chosen) | ? | ◐ (correspondence language per contact, one template per language) | ◐ (invoices, reminders and login e-mails) | ? | ◐ (invoice texts) | ◐ (contacts multilingual; PDFs also FR, IT) | ✓ (sales documents, reminders, payslips; terms translated by the user) |
| TWINT / card payment | – | ◐ | ✓ (RaiseNow) | ✓ | ✓ | – | ✓ | – | – | ◐ (bexio Pay) |
| eBill / direct debit (LSV) | – | ? | – | – | ✓ / ✓ | ◐ (EBICS) | – | – | – | – |
| Donations and donation receipts | ✓ (per donor, members and external donors; yearly receipt PDF with tax exemption text, issued with a number and archived as a voucher, reissue after corrections, batch print) | ✓ | ◐ | ✓ | ✓ | ◐ | – | ✓ | – | – |
| Expense claims and payout file (pain.001) | ✓ (module: receipt photo, bills for work with hours × rate and an AHV note, logins for external people, approval booked as a liability to the member, pain.001 payout, the bank import books the payments, self-approval marked for the auditors) | – | – | ✓ | – | – | ◐ (payables) | – | – | ◐ |
| TWINT (codes per group and event, payouts booked with fees) | ◐ (module: codes from the TWINT portal on the group's, event's and public event page and as a poster; the payout is entered per code with fee and project from TWINT's statement, the bank import books the credit to the clearing account; no automatic import from a payment provider) | ✓ (TWINT club offer) | ✓ (TWINT club offer) | ? | ✓ (TWINT club offer) | ? | ? | ? | ? | ? |
| Payroll for a few employees (AHV/ALV/UVG, small wages, payslips, wage declaration, Lohnausweis figures) | ◐ (module: payslips with AHV/IV/EO, ALV, UVG, FAK and the small-wage and culture rules, pain.001 payout with bank matching, AHV wage declaration PDF/CSV, salary-certificate figures; no ELM/Swissdec, no cantonal withholding-tax tables, no BVG computation) | ? | ? | ? | ? | ? | ? | ? | ? | ? |

### Communication, events, documents

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Group e-mail to filtered members | ✓ (circulars filtered by status, category and group, with opt-out; plus working groups and automatic groups) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Newsletter | – | – | ◐ (Mailchimp) | ✓ | ✓ | ✓ | ✓ | – | – | ◐ |
| SMS / push / WhatsApp | – | – | ✓ (SMS) | ✓ | ✓ (SMS) | – | – | – | – | – |
| Address books for phones and mail programs | ✓ (vCard per group, module, or on any CardDAV server with the groups' calendars via CalDAV; each member chooses who sees their details) | ? | ◐ (own CardDAV server, not with 2FA) | ✓ (CardDAV) | ? | ◐ (vCard export) | ? | – | ◐ (vCard export) | ? |
| Mail-merge letters and labels | – | ✓ | ✓ | ✓ | ✓ | ✓ (labels) | – | ✓ | – | – |
| Calendar and events with sign-up | ✓ (module `events`: public events with sign-up also without login, places, waiting list, CSV list, confirmation mail, guests' data deleted after the event; group meetings with yes / no / maybe, weekly / monthly series, date polls, iCal feed, group calendars on any CalDAV server) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | ◐ |
| Attendance lists | ✓ (meetings and general assembly, PDF with signature column) | ✓ | ✓ | ? | ? | ? | – | – | – | – |
| Courses and qualifications | – | – | – | ✓ | ✓ | ✓ | – | – | – | – |
| General assembly: invitation, attendance, votes, minutes | ✓ (agenda, notice period, letter/e-mail, attendance list to sign, votes and elections, minutes in git) | ◐ (templates) | – | ◐ (wiki) | – | – | – | – | – | – |
| Inventory and lending (instruments, costumes, equipment) | ✓ (module: serial number, value, location, loans to members with history, members see their own) | ? | ? | ? | ? | ? | ? | ? | ? | ? |
| Document storage | ✓ (receipts and every letter issued: invoices, reminders, donation receipts, payslips; module: statutes, regulations, minutes with versions, for the board or all members, also on *My data*; the statutes in force linked publicly and from the application form; general assembly invitations and minutes listed) | ✓ | ✓ | ✓ (Google Drive) | ✓ | ? | – | – | ◐ | ◐ |
| Website builder | – | ✓ | ◐ (WordPress plugin) | – | ✓ | – | – | – | – | – |

### Data, security, openness

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Open source | ✓ (AGPL) | – | – | – | – | ✓ | – | – | – | – |
| Self-hosting possible | ✓ (Docker Compose, pinned images, healthchecks, smoke test; automatic HTTPS; or run by a hosting service through a provisioning interface, one instance per association) | – | – | – | – | ✓ | – | ✓ (desktop) | – | – |
| Full backup with complete history, one click | **✓** (git bundle; plus push/pull to a private git remote after every save) | ? | ◐ (year ZIP) | ✓ (full download) | ? | ✓ (self-hosted) | ✓ (export) | ✓ (file) | ✓ (backups) | ◐ (export) |
| Full audit trail of every change, with author | **✓** | ? | ◐ | ? | ? | ? | ? | – | ? | ? |
| Role-based access | ✓ (5 roles plus group leaders; a plain member sees only their own data, enforced by the API) | ✓ | ✓ (per field) | ✓ | ✓ (25 rights) | ✓ | ? | – | ◐ | ◐ |
| Two-factor login | ✓ (TOTP for every login, offered not required, recovery codes, reset by an administrator) | ? | ✓ | ✓ (+ passkeys) | ? | ? | ? | – | ? | ? |
| Single sign-on (OpenID Connect) | ✓ (module `oidc`: any standard provider or the hosting service's accounts, linked to Zäme logins, back-channel logout) | ? | ? | ? | ? | ? | ? | – | ? | ? |
| Calendars, address books and logins on open standards (iCal, vCard, CalDAV/CardDAV, OpenID Connect) | ✓ (any standard server or provider, nothing product-specific; one-way sync, Zäme stays the source) | ◐ (iCal subscription and import) | ◐ (iCal; own CardDAV server, no sync to another server) | ◐ (CardDAV, OpenID Connect login; calendar only through Google) | ◐ (.ics download and import) | ◐ (iCal, vCard export, OpenID Connect provider) | ◐ (iCal feeds) | – | ◐ (vCard import/export) | ◐ (OpenID Connect for other apps) |
| API | ◐ (typed JSON API with an OpenAPI schema; read-only API tokens with scope and expiry, module; plus the files) | – | ✓ (REST) | ✓ (REST, webhooks) | ✓ | ? | ◐ (read-only AI access) | – | ✓ | ✓ |
| Own modules (extensions) | ✓ (19 built-in optional modules switched on and off without losing data, plus extensions: Python packages with an entry point (routes, jobs, pages, translations), allowed by the operator, switched on by an administrator) | ? | ? | ? | ? | ✓ (wagons) | ? | ✓ (extensions) | ? | ? |

## Where Zäme stands

### What only Zäme does (or does best)

* **Swiss association law built in** — Resignation dates under Art. 70 ZGB, 5-year former-member retention (Art. 61a ZGB), general assembly notice periods and Art. 67 ZGB majority rules, self-service data export (Art. 25 DSG), guests' event sign-ups deleted after the event (DSG), each member deciding who sees their contact details, and for paid staff the written payslip (Art. 323b CO) and written terms of employment (Art. 330b CO). No other compared product advertises all of these.
* **Books an auditor can trust** — Entries are append-only with reversals (*Storno*), every change is a git commit authored by the user, closed fiscal years are tagged, and `zaeme check` runs an integrity check (GeBüV Art. 3 & 10).
* **Every outgoing letter kept as a voucher** — Each invoice, reminder, donation receipt and payslip is archived once as an immutable PDF exactly as issued, linked from its booking. Every general-assembly invitation is kept as sent. Alongside sits an append-only event log of deliveries (member IDs only, no message bodies).
* **Zero lock-in, open formats** — Plain YAML files (readable and editable by hand, comments kept) and [beancount](https://beancount.github.io/) files usable with Fava and `bean-query`, one-click `git bundle` backup, push/pull to any private git remote, AGPL-3.0 licence, and Docker Compose self-hosting anywhere in Switzerland.
* **Open standards, no vendor tie-in** — iCal feeds, vCard address books, one-way sync to any CalDAV/CardDAV server, sign-in through any OpenID Connect provider, a typed OpenAPI interface, and extensions as plain Python packages. Nothing is tied to one product.
* **Free at any club size** — No member caps, no paid tiers, and no per-member pricing (compared with CHF 150–500/year for typical cloud plans).
* **Swiss paperwork details nailed** — Window-envelope PDFs (left or right window) in DE/FR/IT/EN with QR payment parts, postcode-sorted batch printing, reminder fees on the same QR reference, letters in each member's language, pain.001 payouts of expense claims and wages, tax-exempt donation receipts, and the AHV wage declaration and salary-certificate figures with the small-wage and culture-association rules. The camt.052/053/054 import recognises invoice payments and also the payouts of expense claims and payslips.
{: .highlights }

### What Zäme covers

Besides members and bookkeeping, Zäme covers:

* **Finances & fees**: camt.052/053/054 bank import, window-envelope PDF letters and batch printing, reminders with fees, fiscal-year budgets with variance, projects / cost centres, expense claims with ISO 20022 `pain.001` payout files, donations with yearly PDF receipts, and a small payroll for the few people an association pays.
* **Members, communication & governance**: optional SMTP e-mail and filtered circulars with opt-out, spam-protected online applications, households with consolidated family fee runs, custom member fields, two-factor login (TOTP) and password resets, working groups with meetings, meeting series, date polls, iCal feeds and calendars and address books on any CalDAV/CardDAV server, public events with sign-up for non-members (places, waiting list, guests' data deleted after the event), the general assembly module (agenda, notice period, attendance, votes & minutes in git), an inventory with lending to members, association documents with versions, Italian UI/letters/e-mails, single sign-on with OpenID Connect (any standard provider or the hosting service, back-channel logout), read-only API tokens with scope and expiry, the 19 optional modules switched on and off without losing data, and extensions outside the source tree. A hosting service can run an instance and supply the CalDAV/CardDAV server and the OpenID Connect login.

The web interface requires JavaScript (a Solid 2 single-page app on a typed JSON API).

### Not included

Compared with larger commercial suites, Zäme does not offer:

* VAT (MWST) reports (beancount can hold VAT accounts; membership fees are exempt)
* online payment gateways (cards, TWINT at sign-up); the QR-bill covers fee collection, TWINT codes from the TWINT portal are supported
* eBill and direct debit (LSV)
* marketing newsletters and SMS, mail-merge letters and labels
* courses and qualifications, a federation hierarchy, several sets of books
* member import in the web app (it is on the command line)
* writing through the API, webhooks
* payroll beyond the small case (ELM/Swissdec, cantonal withholding-tax tables, BVG computation)
* a native mobile app

### Left to other tools on purpose

* **A website builder** or a **native mobile app**: ClubDesk and DigitalMembers have years of head
  start, and most clubs already have a website. A good mobile layout (which Zäme has) and
  embeddable links such as the application form are enough.
* **Chat and team communication**: Klubraum, BeUnity and Unite are free and better at it.
* **Payroll beyond a few employees**: ELM/Swissdec transmission, cantonal withholding-tax tables,
  pension plans and sick pay stay with bexio, KLARA or a fiduciary. The module `employment` covers
  the common small case (a conductor, a trainer, a cleaner) and says when to move on.

## Sources

Vendor pages read on 23 November 2026:

* ClubDesk: [start page](https://www.clubdesk.ch/de/startseite), [prices](https://www.clubdesk.ch/de/preise), [members](https://www.clubdesk.ch/de/mitgliederverwaltung), [invoices & bookkeeping](https://www.clubdesk.ch/de/rechnungen-und-vereinsbuchhaltung), [donations](https://www.clubdesk.ch/de/spendenverwaltung), [calendar](https://www.clubdesk.ch/de/vereinskalender), [comparison](https://www.clubdesk.ch/de/vereinssoftware-vergleich)
* Webling: [features](https://www.webling.ch/funktionen), [plans](https://www.webling.ch/angebote), [bookkeeping](https://www.webling.ch/buchfuehrung), [invoices](https://www.webling.ch/rechnungen), [communication](https://www.webling.ch/kommunikation), [calendar](https://www.webling.ch/kalenderfunktionen)
* DigitalMembers: [home](https://digitalmembers.ch/en/), [club software](https://digitalmembers.ch/en/club-software), [pricing](https://digitalmembers.ch/en/pricing)
* Fairgate: [home](https://www.fairgate.ch), [offer](https://fairgate.ch/angebot/), [highlights](https://fairgate.ch/highlights/), [finance](https://fairgate.ch/finanzen/), [instant payment](https://fairgate.ch/instant-payment/)
* hitobito: [home](https://hitobito.com/), [invoices & payments](https://hitobito.com/de/produkt/key-features/rechnungen-und-zahlungen), [prices](https://hitobito.com/de/preise), [open source](https://hitobito.com/de/produkt/hitobito/open-source)
* Membear: [home](https://www.membear.ch/en), [competitors](https://www.membear.ch/en/competitors) (vendor-made price estimates)
* Banana: [home](https://www.banana.ch), [associations](https://www.banana.ch/en/node/11569), [buy](https://www.banana.ch/en/buy)
* CashCtrl: [home](https://cashctrl.com), [plans](https://cashctrl.com/de/info/plans), [PRO](https://cashctrl.com/de/info/pro)
* bexio: [association software](https://www.bexio.com/de-CH/vereinssoftware), [packages & prices](https://www.bexio.com/de-CH/pakete-preise)
* Overviews: [vereinsfinanzen.ch – Vereinssoftware Schweiz im Vergleich 2026](https://vereinsfinanzen.ch/software/), [Swiss Olympic – Zusammenstellung Vereinssoftwares (July 2024)](https://academy.swissolympic.ch/asset/download/67fddc2b73faefa6800416b3), [PostFinance – association software partners](https://www.postfinance.ch/en/business/company-type/associations/association-software.html)
* Zäme itself: [Feature guide](FEATURES.md), [legal research](RESEARCH.md)

Read on 26 November 2026 for the rows on letters in each member's language, open standards and address books:

* ClubDesk: [calendar](https://www.clubdesk.ch/de/vereinskalender)
* Webling: [changelog](https://support.webling.ch/hc/de/articles/360000083203-Changelog-Was-ist-neu), [FAQ](https://www.webling.ch/faq)
* DigitalMembers: [integrations](https://digitalmembers.ch/de/integrationen)
* Fairgate: [templates](https://support.fairgate.ch/de/kb/articles/vorlagen-2), [calendar](https://support.fairgate.ch/de/kb/articles/kalender)
* hitobito: [changelog](https://github.com/hitobito/hitobito/blob/master/CHANGELOG.md)
* Membear: [events](https://www.membear.ch/de/docs/veranstaltungen/uebersicht)
* Banana: [invoice language](https://www.banana.ch/doc/en/node/9644), [home](https://www.banana.ch/en)
* CashCtrl: [people](https://cashctrl.com/de/info/free/people)
* bexio: [contact management](https://www.bexio.com/en-CH/contact-management), [API docs](https://docs.bexio.com/)
