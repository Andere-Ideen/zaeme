---
title: Frequently asked questions
menu: FAQ
description: Answers to common questions about Zäme on cost, data, data protection, bookkeeping and running it.
order: 3
hidden: false
---

## General

### Who is Zäme for?

For Swiss associations: a brass band, a sports club, a choir or a charity. Zäme is made for volunteer board members and treasurers who are not accountants or developers.

### What does it cost?

Zäme is free software under the AGPL-3.0-or-later and costs nothing. You pay only for your server, or for a hosting service that runs Zäme for you.

### Which languages are there?

German, French, Italian and English. Everyone picks the language in the menu bar, and invoices, reminders and e-mails go out in the language the member chose for letters and e-mails, otherwise in the association's.

### Does it work on a phone?

Yes. The interface fits the screen, and the menu sits behind the ☰ button.

![Zäme on a phone](/docs/screenshots/en/18-mobile.png)

### How far along is Zäme?

Zäme is young and actively developed. What it does today is in the [feature guide](/docs/FEATURES.html).

### Is there support?

Zäme is free software. The source code, questions and bug reports are in the [GitLab project](https://gitlab.com/andere-ideen/zaeme). If a hosting service runs your Zäme, ask them first.

## Data & security

### Where is our data?

In a single folder of text files, on your server or the hosting service's. The folder is also a git repository: every change is a commit with the person and the time.

### What is git, and do I need to understand it?

git is a program that keeps every version of a set of files. You do not need to understand it: Zäme records every change itself. Only whoever runs the server deals with it.

### How do backups work?

Under *Administration → Data & backup* the treasurer or an administrator downloads, in one click, a single file with the whole history. An administrator can also add a private git remote there, to which Zäme pushes every change. More in [Data, backup and sharing](/docs/FEATURES.html#data-backup-and-sharing).

### Can we take our data with us?

Yes, at any time. The books are in the open beancount format; members and settings are plain YAML files. You are not tied to any provider.

### Who sees the members' data?

A plain member sees and changes only their own data. The board, treasurer, auditor and administrator see what their role needs: the auditor, for example, sees all the books but not the member list. The server checks permissions on every request, not just the interface.

### How does Zäme handle data protection (DSG)?

Every member downloads everything stored about them under *My data* (Art. 25 DSG). Passwords are stored only as hashes, the event log holds only member numbers, and with the Events module, guests' sign-ups are deleted automatically a few days after the event. Two-factor login is available for anyone who wants it.

## Bookkeeping

### Do we need an accountant?

No. The treasurer enters income and expenses in simple forms, and Zäme books them in double entry in the background. The annual accounts can be printed, and the auditor gets read access to all the books.

### Does it follow Swiss bookkeeping rules?

Zäme is built for them: every entry with a numbered voucher (Art. 957a OR), reversals instead of deletion, 10-year retention (Art. 958f OR) and a tamper-evident history in git (GeBüV). Details are in the [legal background](/docs/FEATURES.html#legal-background-in-brief). This is not legal advice.

### Can members pay with TWINT?

Yes, with the TWINT module. The association makes the QR code or payment link for free in the TWINT portal or with TWINT's offer for clubs, best one per group, event or purpose. TWINT charges a fee per payment. Zäme shows the code on the group's or event's page and as a poster. The treasurer books TWINT's payouts per code with fee and project. Zäme cannot make TWINT codes itself.

## Running it

### Can we bring our member list from Excel?

Yes. Save the list as *CSV UTF-8* with the columns of the CSV export. Whoever runs the server reads it in with the command `zaeme import-members`. The web app has no import. See [Managing members](/docs/FEATURES.html#managing-members).

### Do we have to set up e-mail?

No. E-mail is an optional module and needs a mail server (SMTP). Without it, everything works on paper: QR invoices and reminders as PDF letters.

### Can we switch features off?

Yes. Members and bookkeeping are always there; everything else is an optional module under *Administration → Modules*. Switching one off deletes nothing: the data is back as soon as the module is switched on again. See [Modules](/docs/FEATURES.html#modules).

### Can several associations share one Zäme?

No. Each association has its own Zäme, with its own data and logins. A hosting service can run many of them side by side, though. To run Zäme yourself, see [Install](/en/install.html).
