---
title: Association management for Swiss associations
menu: Home
description: Members, QR-bills, bookkeeping and the general assembly in one free software. All data as files in a git repository.
order: 1
---

Zäme takes the paperwork off the board, whether you run a music society, a sports club, a choir or a non-profit. Members log in themselves, the treasurer books with simple forms, and everything is kept as plain text in a git repository: verifiable, safely stored and free of any vendor lock-in.

![The board's overview](/docs/screenshots/en/02-dashboard-admin.png)

## What Zäme does

* **Members** with their own login: addresses, categories, custom fields, resignation under Art. 70 ZGB, data export under Art. 25 DSG.
* **Bookkeeping** with double entry (beancount) and the Swiss SME chart of accounts. Bookings are never changed, only reversed.
* **QR-bills**, reminders and the import of bank files (camt), which matches payments to invoices.
* **General assembly** with invitation, agenda, votes and minutes under the majority rules of the ZGB.
* **Optional modules**: expense claims, donations with receipts, households, budget, groups and dates, events with sign-up, inventory, documents, payroll, login with OpenID Connect and more.
* **Four languages**: German, French, Italian and English.

The [feature guide](/docs/FEATURES.html) shows every feature with pictures. How Zäme differs from other solutions is in the [comparison](/docs/COMPARISON.html).

## Who is it for?

* [For the board](/en/board.html): members, logins, the general assembly, groups and data protection.
* [For the treasurer](/en/treasurer.html): bookings, invoices, bank import, expense claims and annual accounts.
* [For members](/en/members.html): your own login, paying invoices, dates and your own data.

More answers are in the [frequently asked questions](/en/faq.html).

## Why git?

Every change is a commit with a name and a time. The association's history stays complete and tamper-evident (GeBüV, Art. 958f OR). A backup is a `git clone`, and the association can take its data with it at any time.

## Free software

Zäme is licensed under the AGPL-3.0-or-later. You can run it yourself or have a hosting service run it. How, is under [Install](/en/install.html).
