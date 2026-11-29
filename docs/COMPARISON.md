# Zäme compared with other Swiss association software

How Zäme compares with the cloud and desktop tools Swiss associations (*Vereine*) use for members, fees and bookkeeping.

**Updated Nov 2026** `10 tools compared` `19 optional modules` `AGPL-3.0 open source` `CHF 0 self-hosted`
{: .badges }

**English** · [Deutsch](COMPARISON.de.md) · [Français](COMPARISON.fr.md) · [Feature guide](FEATURES.md)
{: .lang }

> Researched on 23 and 26 November 2026 from the vendors' public pages (see [Sources](#sources)). A vendor feature counts only if the vendor says so. Prices change often: check before quoting them. What Zäme does is explained in the [feature guide](FEATURES.md); this page only compares.
{: .note }

[TOC]

## Products compared

* **All-in-one association software** (members, fees, books): ClubDesk, Webling, DigitalMembers, Fairgate, hitobito, Membear.
* **Bookkeeping software** used with a spreadsheet for members: Banana, CashCtrl, bexio.

| Product | Company, seat | Model | Data hosted in | Languages | CHF per year, ~100 members |
|---|---|---|---|---|---|
| **Zäme** | open source (AGPL-3.0) | web app, self-hosted or run by a hosting service | wherever you run it | DE, FR, IT, EN | **0** self-hosted (plus your server) |
| [ClubDesk](https://www.clubdesk.ch) | reeweb ag, Basel | cloud | CH | DE, FR, IT | 0 up to 50 (limited) · 156 (100) · 240 (250), incl. VAT |
| [Webling](https://www.webling.ch) | uSystems GmbH, Winterthur | cloud | CH (Zurich) | DE, FR, IT, EN | 0 up to 50 (no books) · 178.80 (100) · 310.80 (250) |
| [DigitalMembers](https://digitalmembers.ch) | Truecode Engineering GmbH, Villigen | cloud + app | Germany | DE, FR, IT, EN | 149 (100) · 269 (300), excl. VAT |
| [Fairgate](https://www.fairgate.ch) | Fairgate AG, Dübendorf | cloud, modular | not stated | DE, FR, IT, EN | contacts free up to 100; finance on quote (≈ 450 for 150) |
| [hitobito](https://hitobito.com) | Hitobito AG, Bern | open source, self-hosted or cloud | CH (cloud) | multilingual | 0 self-hosted · 1 320 cloud, excl. VAT |
| [Membear](https://www.membear.ch) | siebenberge gmbh | cloud | not stated | DE, EN | 0 · 90 with bookkeeping · 290, incl. VAT |
| [Banana](https://www.banana.ch) | Banana.ch SA, Ticino | desktop | your computer | 8 languages | 0 (70 entries) · 89 · 179 |
| [CashCtrl](https://cashctrl.com) | CashCtrl AG, Münchenstein | cloud | CH | DE, EN | 0 (1 user) · PRO price not published |
| [bexio](https://www.bexio.com/de-CH/vereinssoftware) | bexio AG | cloud + app | CH | DE, FR, IT, EN | 420 (1 user, excl. VAT) |

Left out because less used here or without Swiss bookkeeping: the other tools on the Swiss Olympic list (GestiClub, Insieme, Localclubs, Q3, VereinWeb, VVV), chat apps (BeUnity, Klubraum, Unite) and foreign products (SportMember, Vereinsplaner, easyVerein, Campai).

## Feature matrix

✓ yes · ◐ partly, or only in a higher plan · – no · ? the vendor does not say
{: .legend }

### Members and self-service

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Member register with categories, custom fields | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ✓ | ◐ | ✓ | ◐ |
| Households / family memberships | ✓ | ? | ? | ✓ | ✓ | ? | ? | – | – | – |
| Groups, teams | ◐ (no federation hierarchy) | ✓ | ✓ | ✓ | ✓ | ✓ | ? | – | – | – |
| Login for every member, edits own data | ✓ | ◐ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Members see and pay their own invoices | ✓ | ? | ? | ✓ | ? | ? | ✓ | – | – | – |
| Online membership application | ✓ | ✓ | ✓ | ✓ | ✓ | ? | ✓ | – | – | – |
| Online resignation (Art. 70 ZGB date), retention of former members | **✓** | – | – | ◐ | – | – | – | – | – | – |
| Self-service data export (Art. 25 DSG) | **✓** | – | – | ? | – | – | – | – | – | – |
| Native mobile app, membership card | – (web app for phones) | – | – | ✓ | ◐ | – | – | – | – | ◐ |
| CSV import / export | ◐ (import on the command line) | ✓ | ✓ | ◐ | ◐ | ◐ | ◐ | ◐ | ✓ | ◐ |

### Bookkeeping

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Double-entry with a simple form for volunteers | ✓ | ✓ | ✓ | ◐ | ◐ | – | ◐ | ✓ | ◐ | ? |
| Swiss KMU chart of accounts | ✓ | ◐ | ✓ | ? | ✓ | – | ? | ◐ | ✓ | ? |
| Receipt attached to each entry | ✓ | ? | ✓ | ✓ | ? | – | ✓ | ✓ | ◐ | ◐ |
| Entries only reversed, tamper-evident history (GeBüV) | **✓** | ? | ◐ | ? | ◐ | – | ? | – | ? | ◐ |
| Year-end closing locks the period | ✓ | ? | ✓ | ? | ? | – | ? | ◐ | ✓ | ? |
| Annual accounts with prior year | ✓ | ✓ | ✓ | ✓ | ✓ | – | ✓ | ✓ | ✓ | ✓ |
| Budget vs. actual, projects / cost centres | ✓ | ✓ | ✓ | ◐ | ◐ | – | ◐ | ✓ | ◐ | ◐ |
| VAT (MWST) | – | ◐ | ✓ | ? | ✓ | ◐ | ◐ | ✓ | ✓ | ✓ |
| Read-only auditor access | ✓ | ? | ✓ | ? | ? | – | ✓ | ◐ | ◐ | ◐ |
| Open file format | **✓** (beancount, YAML) | – | – | – | – | – | – | ◐ | – | – |

### Fees, invoices and payments

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Swiss QR-bill | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Annual fee run by category | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ | ? |
| Reminders with fees | ✓ | ✓ | ✓ | ✓ | ✓ | ? | ✓ | ◐ | ✓ | ? |
| Bank file import (camt) with matching | ✓ | ◐ | ✓ | ✓ | ✓ | – | ◐ | ◐ | ◐ | ◐ |
| Invoices by e-mail, batch print for the rest | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ | ? | ◐ | ◐ |
| Letters in each member's language | ✓ | ? | ◐ | ? | ◐ | ◐ | ? | ◐ | ◐ | ✓ |
| Online payment (card, TWINT gateway, eBill, LSV) | – | ◐ | ◐ | ◐ | ✓ | ◐ | ◐ | – | – | ◐ |
| TWINT codes and payouts booked | ◐ (codes from the TWINT portal, payouts entered) | ✓ | ✓ | ? | ✓ | ? | ? | ? | ? | ? |
| Donations and donation receipts | ✓ | ✓ | ◐ | ✓ | ✓ | ◐ | – | ✓ | – | – |
| Expense claims with pain.001 payout | ✓ | – | – | ✓ | – | – | ◐ | – | – | ◐ |
| Payroll for a few employees | ◐ (no ELM/Swissdec, withholding tax, BVG computation) | ? | ? | ? | ? | ? | ? | ? | ? | ? |

### Communication, events, documents

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| E-mail to filtered members | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Newsletter, SMS, push | – | – | ◐ | ✓ | ✓ | ✓ | ✓ | – | – | ◐ |
| Address books for phones (vCard, CardDAV) | ✓ | ? | ◐ | ✓ | ? | ◐ | ? | – | ◐ | ? |
| Mail-merge letters and labels | – | ✓ | ✓ | ✓ | ✓ | ✓ | – | ✓ | – | – |
| Calendar, events with sign-up | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | ◐ |
| Attendance lists | ✓ | ✓ | ✓ | ? | ? | ? | – | – | – | – |
| General assembly (invitation, votes, minutes) | ✓ | ◐ | – | ◐ | – | – | – | – | – | – |
| Inventory and lending | ✓ | ? | ? | ? | ? | ? | ? | ? | ? | ? |
| Document storage | ✓ | ✓ | ✓ | ✓ | ✓ | ? | – | – | ◐ | ◐ |
| Website builder | – | ✓ | ◐ | – | ✓ | – | – | – | – | – |

### Data, security, openness

| Feature | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Open source, self-hosting | ✓ | – | – | – | – | ✓ | – | ◐ (desktop, closed) | – | – |
| Full backup with complete history | **✓** | ? | ◐ | ✓ | ? | ✓ | ✓ | ✓ | ✓ | ◐ |
| Audit trail of every change, with author | **✓** | ? | ◐ | ? | ? | ? | ? | – | ? | ? |
| Role-based access | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ? | – | ◐ | ◐ |
| Two-factor login | ✓ | ? | ✓ | ✓ | ? | ? | ? | – | ? | ? |
| OpenID Connect login, sync to any CalDAV/CardDAV server | ✓ | ? | ◐ | ◐ | ? | ◐ | ? | – | ? | ? |
| API | ◐ (read-only tokens) | – | ✓ | ✓ | ✓ | ? | ◐ | – | ✓ | ✓ |
| Extensions | ✓ | ? | ? | ? | ? | ✓ | ? | ✓ | ? | ? |

## Where Zäme stands

**Strengths** (how each works: [feature guide](FEATURES.md)):

* **Swiss association law built in**: Art. 70 ZGB resignation dates, retention of former members, assembly notice periods and majorities, the DSG data export. No other product compared advertises all of these. See the [legal background](FEATURES.md#legal-background-in-brief).
* **Books an auditor can trust**: entries are only reversed, every change is a git commit with its author, closed years are locked and checked; every letter sent is kept as a voucher.
* **No lock-in**: plain YAML and [beancount](https://beancount.github.io/) files, a full backup in one click, open standards (iCal, vCard, CalDAV/CardDAV, OpenID Connect), AGPL licence.
* **Free at any size**: no member limits or paid plans (typical cloud plans: CHF 150–500 a year).
* **Swiss paperwork**: QR-bill letters for window envelopes in each member's language, camt import, pain.001 payouts, donation receipts, a small payroll.

**Not included**: VAT reports, online payment gateways, eBill and direct debit, newsletters and SMS, mail-merge, courses, a federation hierarchy, several sets of books, member import in the web app, writing through the API, payroll beyond a few employees, a native app.

**Left to other tools on purpose**: website builders (most clubs have a website; the application form can be linked from it), chat (Klubraum, BeUnity, Unite do it better), larger payroll (bexio, KLARA or a fiduciary).

## Sources

Vendor pages read on 23 November 2026:

* ClubDesk: [prices](https://www.clubdesk.ch/de/preise), [members](https://www.clubdesk.ch/de/mitgliederverwaltung), [bookkeeping](https://www.clubdesk.ch/de/rechnungen-und-vereinsbuchhaltung), [donations](https://www.clubdesk.ch/de/spendenverwaltung), [calendar](https://www.clubdesk.ch/de/vereinskalender), [comparison](https://www.clubdesk.ch/de/vereinssoftware-vergleich)
* Webling: [features](https://www.webling.ch/funktionen), [plans](https://www.webling.ch/angebote), [bookkeeping](https://www.webling.ch/buchfuehrung), [invoices](https://www.webling.ch/rechnungen), [communication](https://www.webling.ch/kommunikation), [calendar](https://www.webling.ch/kalenderfunktionen)
* DigitalMembers: [club software](https://digitalmembers.ch/en/club-software), [pricing](https://digitalmembers.ch/en/pricing)
* Fairgate: [offer](https://fairgate.ch/angebot/), [highlights](https://fairgate.ch/highlights/), [finance](https://fairgate.ch/finanzen/), [instant payment](https://fairgate.ch/instant-payment/)
* hitobito: [invoices](https://hitobito.com/de/produkt/key-features/rechnungen-und-zahlungen), [prices](https://hitobito.com/de/preise), [open source](https://hitobito.com/de/produkt/hitobito/open-source)
* Membear: [home](https://www.membear.ch/en), [competitors](https://www.membear.ch/en/competitors)
* Banana: [associations](https://www.banana.ch/en/node/11569), [buy](https://www.banana.ch/en/buy)
* CashCtrl: [plans](https://cashctrl.com/de/info/plans), [PRO](https://cashctrl.com/de/info/pro)
* bexio: [association software](https://www.bexio.com/de-CH/vereinssoftware), [prices](https://www.bexio.com/de-CH/pakete-preise)
* Overviews: [vereinsfinanzen.ch](https://vereinsfinanzen.ch/software/), [Swiss Olympic (July 2024)](https://academy.swissolympic.ch/asset/download/67fddc2b73faefa6800416b3), [PostFinance](https://www.postfinance.ch/en/business/company-type/associations/association-software.html)

Read on 26 November 2026 (languages, open standards, address books): ClubDesk [calendar](https://www.clubdesk.ch/de/vereinskalender) · Webling [changelog](https://support.webling.ch/hc/de/articles/360000083203-Changelog-Was-ist-neu), [FAQ](https://www.webling.ch/faq) · DigitalMembers [integrations](https://digitalmembers.ch/de/integrationen) · Fairgate [templates](https://support.fairgate.ch/de/kb/articles/vorlagen-2), [calendar](https://support.fairgate.ch/de/kb/articles/kalender) · hitobito [changelog](https://github.com/hitobito/hitobito/blob/master/CHANGELOG.md) · Membear [events](https://www.membear.ch/de/docs/veranstaltungen/uebersicht) · Banana [invoice language](https://www.banana.ch/doc/en/node/9644) · CashCtrl [people](https://cashctrl.com/de/info/free/people) · bexio [contacts](https://www.bexio.com/en-CH/contact-management), [API](https://docs.bexio.com/)

Zäme itself: [feature guide](FEATURES.md), [legal research](RESEARCH.md).
