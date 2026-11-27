---
title: For the board
menu: For the board
description: What Zäme does for an association's board, from the member list to the general assembly and data protection.
order: 20
hidden: true
---

President, secretary, administrator: Zäme helps you run the association without Excel lists and folders in the basement. Every change is saved with a name and a time, so years later the board still knows who did what.

## The overview

After logging in, the **Overview** shows what matters right now: current members, new membership applications, announced resignations with their date and the members per category. With the modules, the next general assembly, the newest documents and the items on loan are added.

## Members and applications

Under **Members** you search and filter the member list and download it as CSV for Excel. The board adds and edits members, their category, their status and custom fields such as the instrument. Every member page shows the latest changes, with the person and the time.

With the optional **Online application** module, people apply through a public form. The board accepts or declines each application. When one is declined, the person's details are deleted.

## Roles and logins: who sees what

Every login belongs to one member. Extra roles give more rights: board, treasurer, auditor and administrator. A plain member sees and changes only their own data. Under **Administration → Logins**, an administrator gives out roles with checkboxes. A deactivated login is locked at once, and the last active administrator cannot be removed. Anyone who wants it can turn on two-factor login.

## General assembly

With the optional **General assembly** module, you prepare the assembly under **Association → AGM**:

* Write the agenda, if you like starting from the usual items of an ordinary assembly.
* Invite by e-mail or letter. Zäme checks the notice period set in the settings.
* See who is coming, print an attendance list to sign, record who is present.
* Enter votes and elections. Zäme shows the result by the chosen majority and only allows decisions on items that were announced (Art. 67 ZGB).
* Write the minutes from a draft with attendance and decisions, then approve them.

![The general assembly](/docs/screenshots/en/35-assembly.png)

## Groups, dates and events

With the optional **Groups & dates** module, working groups, committees or the choir get their own space with messages, meetings, date polls and attendance lists. Every member can subscribe to their dates in a calendar app. With the **Events** module you announce concerts, courses or parties, with limited places, a waiting list and sign-up for guests without a login.

## Documents and statutes

The optional **Documents** module keeps statutes, regulations, minutes and annual reports with all their versions in one place, for the board only or for all members. A document that no longer applies is archived instead of deleted. The current statutes can also be linked from the association's website.

## Circulars by e-mail

With the optional **E-mail** module, you write under **Members → E-mail this selection** to members chosen by status, category or group. Before sending, Zäme shows who has no e-mail address and needs a letter. Members can turn off circulars themselves.

## Modules as you need them

Members and bookkeeping are always there. Everything else an administrator turns on under **Administration → Modules** when you need it. Turning a module off deletes no data: it all comes back as soon as the module is on again.

## Data and backup

All data are text files in a git repository. Under **Administration → Data & backup** you download a full backup as a single file, check its integrity, or set a private git remote to which Zäme can push every change automatically.

## Data protection

* Members see only their own data. The server checks this, not just the interface.
* Every member exports everything stored about them under **My data** (Art. 25 DSG), including data of modules that are off. This includes the board's internal notes, so only write there what you could show the member.
* Data of former members can only be deleted after the retention period, by default 5 years after leaving (Art. 61a ZGB). Bookings and vouchers stay for 10 years (Art. 958f OR).
* Guests' sign-ups for an event are deleted automatically a few days after the event (adjustable, 30 days by default).

## Read on

* [For the treasurer](/en/treasurer.html)
* [For members](/en/members.html)
* [Every feature in the feature guide](/docs/FEATURES.html), for example [Roles and permissions](/docs/FEATURES.html#roles-and-permissions) and [General assembly](/docs/FEATURES.html#general-assembly)
