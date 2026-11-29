# Zäme – Feature Guide

How to run a Swiss association with Zäme: members, bookkeeping, QR-bill invoices and annual accounts, for the board, the treasurer and every member.

**AGPL-3.0** `DE · FR · IT · EN` `Beancount + git` `19 optional modules` `Docker ready`
{: .badges }

**English** · [Deutsch](FEATURES.de.md) · [Français](FEATURES.fr.md) · [Software comparison](COMPARISON.md)
{: .lang }

[TOC]

## Overview

Zäme ("together" in Swiss German) is association management for Swiss *Vereine*. Members and
bookkeeping are always there; everything else is a [module](#modules) you switch on when you need
it. Everything is a text file, sorted into the folder where it belongs: no database and no structure forced on you, the data are simply yours. Zäme keeps them in git: every change is a snapshot, and each one builds on the one before. Easy to check, hard to tamper with. The logo, a **Z drawn as a chain**, stands for that.

This guide shows how to use Zäme. What each module does in detail (settings, data, permissions,
limits) is in its own README, linked at the end of each section.

| Area | What it is for |
|---|---|
| [Members](#managing-members) | member register, categories, custom fields, CSV export |
| [Self-service](#member-self-service) | members keep their own data, see their invoices, resign online |
| [Roles](#roles-and-permissions) | board, treasurer, auditor, administrator; optional two-factor login |
| [Bookkeeping](#bookkeeping) | income and expenses with receipts, double-entry underneath, projects |
| [Annual accounts](#annual-accounts-and-year-end-closing) | income statement, balance sheet, year-end closing, budget |
| [Invoices](#invoices-and-qr-bill) | membership fees with Swiss QR-bill, reminders, bank import, e-mail |
| [Application](#online-membership-application) | a public form to join |
| [Groups](#groups-and-meetings) | working groups, messages, meetings, date polls, calendar |
| [Events](#events) | events with sign-up, also for non-members |
| [Address books](#address-books) | a vCard address book per group, optionally on a CalDAV/CardDAV server |
| [General assembly](#general-assembly) | agenda, invitation, attendance, votes, minutes |
| [Expense claims](#expense-claims) | members bill expenses and work, the treasurer pays with a pain.001 file |
| [Households](#households) | one fee invoice per family |
| [Donations](#donations) | donations per donor and the yearly donation receipt |
| [TWINT](#twint) | TWINT codes per purpose, payouts booked per code |
| [Employment and pay](#employment-and-pay) | payslips with Swiss social insurance for a few employees |
| [Inventory](#inventory) | what the association owns and who has borrowed it |
| [Documents](#documents) | statutes, regulations and minutes with all versions |
| [API tokens](#api-tokens) | read-only access for other programs |
| [Data and backup](#data-backup-and-sharing) | every change a git commit, one-click backup |

The interface speaks **English, German, French and Italian** (switch DE · FR · IT · EN in the menu
bar; the Italian texts have not been reviewed by a native speaker). The screenshots come from the
demo association, so all names are fictitious.

> **Try it yourself:** `zaeme demo ~/zaeme-demo --lang en && zaeme serve ~/zaeme-demo`, then
> `npm run dev` in `frontend/` and open http://localhost:5173. Sign in as `anna` (administrator
> and board), `beat` (treasurer), `carla` (auditor), `dario` or `erika` (members of one
> household), password `demo-passwort-1`.

## Signing in

![Login page](screenshots/en/01-login.png "Members sign in with their username or e-mail address.")

* Members sign in with their **username or e-mail address**. There is no self-registration.
* **Creating a login** (administrator): on the member's page, card **Login**, pick a username and
  any extra roles. Zäme sends the invitation by e-mail or shows a personal link once, to pass on.
  The link works once, for 14 days.
* A **password** has at least 10 characters and not only lowercase letters.
* **Forgot your password?** sends a link by e-mail, valid for two hours. Without e-mail, an
  administrator creates a new reset link on the member's page.
* **Two-factor login** (optional): under *Change password*, add a code from an authenticator app.
  Print or save the eight **recovery codes**: they are shown only once. If someone loses both phone
  and codes, an administrator resets it under *Administration → Logins*.
* After repeated failed attempts, sign-in is blocked for 15 minutes. A sign-in lasts about 8 hours.
  A new password signs out every other session of that login.

Details: [Core](../backend/src/zaeme/core/README.md)

### Login with OpenID Connect

![Login with OpenID Connect](screenshots/en/49-oidc.png "The login service's address, client ID and secret, and the addresses to register at the service.")

With this module, members sign in with the account of a login service (Keycloak, Authentik,
Nextcloud, Microsoft, Google, or the hosting service that runs Zäme). Roles and permissions stay in
Zäme.

1. An administrator registers Zäme at the service (the page shows the addresses to enter) and fills
   in **Administration → Login with OpenID Connect**: the service's address, client ID and secret.
2. **Test the connection**.
3. Each member links their login once under **My data → Login with …**. From then on the sign-in
   page offers **Log in with *name***.

Optionally the first sign-in links logins by e-mail address, and linked logins can be limited to the
service (password login off).

Details: [Login with OpenID Connect](../backend/src/zaeme/modules/oidc/README.md)

### The dashboard

![Dashboard for a board member](screenshots/en/02-dashboard-admin.png "The dashboard adapts to the roles of the person signed in.")

The start page (**Overview**) shows what matters to you: your membership and open invoices; for the
board, member figures, applications and pending resignations; for the treasurer and auditors,
balances, the year's result and open receivables. Modules add their cards: your next meetings and
assembly, open expense claims, wages to pay, borrowed items, new documents.

## Member self-service

![My data](screenshots/en/03-me.png "'My data': members keep their contact details up to date and see their invoices.")

Every member with a login can, under **My data**:

* update their contact details, the **language for letters and e-mails** and, for expense refunds,
  their IBAN;
* see their membership, household and login (only the board changes these);
* open their **invoices** with the QR payment slip;
* change their password and switch on two-factor login;
* tick *No circulars by e-mail*;
* see what modules show them: groups, expense claims, borrowed items, documents, donation receipts,
  payslips;
* **export all their data** as a file (right of access, Art. 25 DSG). The export holds everything
  stored about the member, also the board's internal notes: write there only what you could show
  the member;
* **declare their resignation**.

Details: [Core](../backend/src/zaeme/core/README.md)

### Resignation according to Art. 70 ZGB

![Declaring a resignation](screenshots/en/04-resign.png "Before confirming, the member sees when the resignation takes effect.")

A member can always resign with **six months' notice to the end of the year** (Art. 70 para. 2 ZGB);
the statutes may shorten the notice, not lengthen it. Zäme shows the effective date before the member
confirms:

| Declared on | Notice | Effective |
|---|---|---|
| 30 June 2026 | 6 months | 31 Dec 2026 |
| 1 July 2026 | 6 months | 31 Dec 2027 |
| any day | 0 months | same day |

The notice and the fiscal year are set in **Settings**. On the effective date the status changes to
*Resigned* by itself.

### What a member cannot see

![Access denied](screenshots/en/19-forbidden.png "A plain member who opens the member list gets 'No access'.")

A plain member sees and changes **only their own data**. Pages without permission are not in the
menu, and opening one by its address gives **No access**: the server checks every action.

The menu shows **Overview**, **My data** and the association's pages (AGM, Documents, Groups, Dates,
Events, Address books, with their modules on). The board, treasurer, auditors and administrators get
the sections **Association**, **Members**, **Finances** and **Administration**. On a phone the menu
is behind the ☰ button.

![Mobile view](screenshots/en/18-mobile.png "On a phone the menu collapses behind the ☰ button.")

## Roles and permissions

Every login belongs to one member and has the role **Member**. Further roles add rights:

| Permission | Member | Board | Treasurer | Auditor | Administrator |
|---|:-:|:-:|:-:|:-:|:-:|
| Own data, own invoices, data export, resignation | ✓ | ✓ | ✓ | ✓ | ✓ |
| See the member list | | ✓ | ✓ | | ✓ |
| Create and edit members | | ✓ | | | ✓ |
| Read bookkeeping and reports | | ✓ | ✓ | ✓ | ✓ |
| Book, invoice, record payments, close the year | | | ✓ | | ✓ |
| Backup and git synchronisation | | | ✓ | | ✓ |
| Groups, circulars, general assembly, inventory, documents, events | | ✓ | | | ✓ |
| Address book of all members, API tokens | | ✓ | ✓ | | ✓ |
| See payroll | | | ✓ | ✓ | ✓ |
| Run payroll | | | ✓ | | ✓ |
| Logins, roles, settings, modules | | | | | ✓ |

![Logins and roles](screenshots/en/15-logins-roles.png "'Logins & roles': administrators assign roles with checkboxes.")

* The **auditor** reads all books and reports but changes nothing and does not see the member list.
* Group leaders manage their own group and its events.
* The last active administrator cannot be removed. Unticking *Active* ends a login at once.
* *Logins & roles* explains each role for the modules that are on.

Each module README lists its own permissions. Details: [Core](../backend/src/zaeme/core/README.md)

## Managing members

![Member list](screenshots/en/05-members.png "Member list with search, status and category filters, and CSV export.")

**Members** lists the current members; filter by status and category, search by name, place, e-mail
or a custom field.

* **Add a member** (board): *+ Add member*; only first and last name are required. Each e-mail
  address belongs to one member, because it is also a sign-in name.
* **Edit** on the member's page: personal details, category, status, dates, function, internal
  notes, *No reminders*.
* **CSV export** downloads all members of every status; it opens in Excel.
* **Import** many members once: whoever runs the server uses `zaeme import-members` with a CSV file
  in the columns of the export. The web app has no import.
* The member page also shows the login, invoices (and *Individual invoice* for the treasurer) and
  the last 20 changes with who made them.

![Member detail page](screenshots/en/06-member-detail.png "Member page: personal details, membership, login, invoices and change history.")

**Statuses:** Application · Member · Resignation declared · Resigned · Excluded · Deceased ·
External (not a member, see [Expense claims](#billing-work-external-people)).

**Deleting** a former member's data is possible only after the **retention period** (5 years after
the leaving date by default, Art. 61a ZGB); enter the leaving date also for excluded or deceased
members. Then *Delete personal data* appears on the member page. Bookings and vouchers stay, because
the books are kept 10 years.

Details: [Core](../backend/src/zaeme/core/README.md)

### Custom member fields

Under **Settings → Custom member fields** the administrator adds fields such as *Instrument* or
*T-shirt size* (text, number, date or a choice). Each field is *board only*, *visible* to the member,
or *visible and editable* by the member. Fields appear on the member page and in the CSV export.
Removing a field keeps the values already entered.

### Households

![Households](screenshots/en/32-households.png "Members living together receive one fee invoice addressed to their contact person.")

The **Households** module links members who live together, so the fee run sends **one invoice to
the household's contact person**.

1. On a member's page or under *Members → Households*, click *Create household*.
2. Add the other members on the household's page and choose the contact.
3. Optional: mark a category as **per household** (*Settings → Membership categories & fees*), for
   example a family membership; its fee then counts once per household.

The other members see the household invoices read-only. Taking a member out keeps the history.

Details: [Households](../backend/src/zaeme/modules/households/README.md)

### Inventory

![Inventory](screenshots/en/38-inventory.png "The association's items with category, value and who has borrowed them.")

The **Inventory** module keeps the instruments, costumes and equipment under *Members → Inventory*.

* **Add an item** with name, category, serial number, value and location.
* **Lend it** on its page: pick the member and the date. *Record return* when it comes back; earlier
  loans stay listed.
* **Retire** an item that was sold or lost, instead of deleting it.

Members see their own loans under *My data*. The inventory is not bookkeeping: book a purchase as
usual.

Details: [Inventory](../backend/src/zaeme/modules/inventory/README.md)

## Bookkeeping

![Bookkeeping overview](screenshots/en/07-finance.png "Balances of all accounts for the fiscal year and the latest bookings.")

The books are real double-entry accounting in the open [beancount](https://beancount.github.io/)
format, but day to day you only enter **income** or **expense**. Most associations only need simple
bookkeeping (Art. 957 para. 2 OR); the balance sheet and income statement follow by themselves.

Details: [Core](../backend/src/zaeme/core/README.md)

### Recording an entry

![Recording an expense](screenshots/en/08-book-expense.png "An expense: date, amount, text, the account that paid and the kind of expense, with a receipt.")

| Form | Asks for | Typical use |
|---|---|---|
| **Income** | money account + kind of income | donations, event income, subsidies |
| **Expense** | money account + kind of expense | rent, material, bank charges |
| **Transfer** | debit + credit account | opening balances, cash to the bank |

* Type amounts Swiss style: `1'234.50` or `12,30`.
* Attach the **receipt**: a PDF or a phone photo (up to 15 MB). Photos are made smaller and their
  location data removed. iPhone HEIC files are refused: upload JPG or PDF.
* **Book & next** saves and opens an empty form. A 📎 in the journal marks entries with a receipt.

### Vouchers, reversals and the account ledger

![Voucher](screenshots/en/10-voucher.png "Every entry is a numbered voucher with debit, credit and who entered it.")

* Every entry gets a **voucher number** (`2026-0001`, `2026-0002` …).
* Entries are **never edited or deleted**. Correct a mistake with **Reverse** (give a reason and a
  date), then book the entry again correctly. This keeps the books verifiable (Art. 957a OR).
* An entry that would break the books (unbalanced, unknown account, closed period) is refused.

![Account ledger](screenshots/en/09-account-ledger.png "Account ledger with opening balance and running balance.")

The **Journal** lists a year's entries; choose an account to see its ledger with running balance.
Both export as CSV.

### Chart of accounts

The default chart follows the Swiss **Kontenrahmen KMU** (1xxx assets, 2xxx liabilities and
capital, 3xxx income, 4xxx–6xxx expenses). Open new accounts under **Chart of accounts**.
Receivables are kept per member automatically. *Cash* (1000) and *Bank* (1020) are the money
accounts offered in the income and expense forms.

### Projects (cost centres)

![Projects](screenshots/en/33-projects.png "Income, expenses and result per project for the fiscal year.")

A project is anything whose result you want to see on its own: the summer party, the youth section,
a fund.

1. Create it under *Bookkeeping → Projects*.
2. Pick it in the **Project** field when booking, importing a bank line or approving an expense
   claim.
3. *Bookkeeping → Projects* and the annual accounts show income, expenses and result per project.

A wrong project is corrected on the voucher with **Change project**. A finished project is closed
(untick *active*); it stays in the reports.

## Invoices and QR-bill

![Invoices](screenshots/en/11-invoices.png "Open or all invoices, and the annual fee run.")

The **Membership fees** module invoices members with a Swiss QR-bill and follows the payments. An
invoice's status comes from the books: **open**, **overdue**, **partly paid**, **paid** or
**cancelled**.

Details: [Membership fees](../backend/src/zaeme/modules/invoices/README.md)

### Annual membership fees in one click

1. Click **Invoice membership fees**.
2. Choose the period (`2026`, or `2025/26`), invoice date, due date and categories.
3. Zäme invoices every current member of those categories at the category's fee. Running it again
   for the same period skips members already invoiced.

A category with fee 0 (honorary members) gets no invoice. For a single invoice (a trip, a course),
use *Individual invoice* on the member page. With the Households module, a household gets one
invoice to its contact.

**Cancelling:** an invoice is never deleted. Open its booking and click **Reverse** with a reason;
the invoice is then *cancelled*.

### QR payment slip

![Invoice with QR-bill](screenshots/en/12-invoice-qr.png "Invoice with Swiss QR-bill. Members see the same page for their own invoices.")

* The payment part follows the Swiss QR-bill standard, in CHF or EUR, with an IBAN or a QR-IBAN.
* It needs the association's address and IBAN in **Settings**; until then the invoice list warns.
* Members open their own invoices under **My data** and pay by scanning the code.
* **Record payment** on the invoice books an incoming payment; change the amount for a partial
  payment. With the bank import it happens by itself.

### PDF letters and batch printing

![PDF letter](screenshots/en/21-invoice-pdf.png "PDF letter for a window envelope, with the QR payment part at the bottom.")

* **PDF** on an invoice gives an A4 letter for a Swiss window envelope, with the QR part to cut off,
  in the member's language.
* **Print open invoices (PDF)** puts all open invoices into one PDF, sorted by postcode. With e-mail
  on, it holds only the letters for members without an e-mail address.
* Every invoice is also archived once as issued: **Original** opens that copy.

### Reminders

![Reminders](screenshots/en/20-reminders.png "Overdue invoices with their next level and fee.")

The **Reminders** module lists the overdue invoices under **Invoices → Reminders**.

1. Tick the invoices and pick the date.
2. Click **Create reminders**: Zäme adds any fee to the invoice, sets a new deadline and gives you
   the letters as one PDF (or sends them by e-mail where an address is known).

The levels, days and fees are set in **Settings** (by default a free payment reminder, then fees of
5.00 and 10.00). Members marked *No reminders* are skipped. Charge fees only if the statutes or the
fee regulations provide for them.

Details: [Reminders](../backend/src/zaeme/modules/reminders/README.md)

### Bank file import

![Bank file import](screenshots/en/30-bank.png "Upload a camt file from any Swiss e-banking and check the proposals before booking.")

With the **Bank import** module, the treasurer books the bank statement instead of typing it.

1. Download the statement (camt.053, camt.054 or camt.052 XML) from the e-banking.
2. Upload it under *Bookkeeping → Import bank file*.
3. Check the proposal for each line: an **invoice payment** (found by its QR reference, number or
   amount and name), the **payout** of an expense claim or payslip, or an **other booking** to the
   account you pick. Lines already imported are skipped.
4. Tick the lines and book them. The file is kept as the voucher.

Notes point out partial payments, overpayments and invoices already paid.

Details: [Bank import](../backend/src/zaeme/modules/bank/README.md)

### Sending by e-mail

When the server has a mail server set up, the **E-mail** module sends what Zäme otherwise prints:
invoices (*Send open invoices by e-mail*), reminders, login invitations and password links, group
messages, assembly invitations, event confirmations, notices of expense claims and circulars. Each
mail is in the member's language. **Settings** shows the mail status and has *Send test e-mail*.
Without e-mail, everything works by printing.

Details: [E-mail](../backend/src/zaeme/modules/mail/README.md)

### Circulars to a selection of members

![Circulars](screenshots/en/34-circular.png "Choose recipients by status, category and group, see who has no address, and send.")

1. On **Members**, click **E-mail this selection**.
2. Choose status, category and, with Groups, a group. Zäme shows who gets the mail, who has no
   address (send them a letter) and who has unsubscribed.
3. Write subject and text, and send.

Members unsubscribe with *No circulars by e-mail* under *My data*; each circular says how.

## Online membership application

![Application form](screenshots/en/22-apply.png "The public application form, with links to the statutes and privacy notice.")

With the **Online application** module, anyone can apply on a public form (the settings show its
address for your website). Spam is kept out without any outside service.

1. The application appears as a member with status *Application*.
2. On its page the board **accepts** it with the entry date; the treasurer can invoice the fee at
   the same time.
3. Or **reject** it: the record is deleted, since the person never became a member.

![Open application](screenshots/en/23-application.png "The board accepts an application, optionally with the fee invoice, or rejects it.")

Details: [Online application](../backend/src/zaeme/modules/applications/README.md)

## Groups and meetings

![Groups](screenshots/en/24-groups.png "Hand-made groups and the automatic groups for all members, the board and each category.")

With the **Groups & dates** module, working groups and committees get their own space. The board
creates a group and picks its **leaders**; leaders write to the group, plan meetings and choose
members. **Automatic groups** (all members, the board, each category) build themselves; only the
board writes to them.

![A group](screenshots/en/25-group.png "A group seen by its leader: write a message, plan a meeting or a date poll.")

* **Messages** stay in Zäme for later members too; with e-mail on, they also go to the group's
  inboxes.
* **Meetings**: members answer *yes*, *no* or *maybe*. The whole group sees the answers and notes.
  Print the attendance list; add the meeting to a calendar. A meeting can repeat (weekly, monthly …).
* **Date polls**: members tick the dates that suit them; the leader fixes the best one and the
  group is invited.

![A meeting](screenshots/en/26-meeting.png "A meeting seen by a member: details, my answer, everybody's answers.")

![Date poll](screenshots/en/27-poll.png "Each member ticks the dates that suit them; the leader fixes the date.")

**Dates** lists the coming meetings of all your groups. There you create a personal **calendar
subscription** for your phone or Outlook. It is shown once: treat it like a password.

![Dates](screenshots/en/28-dates.png "Upcoming meetings of all my groups and the personal calendar subscription.")

Details: [Groups & dates](../backend/src/zaeme/modules/groups/README.md)

## Events

![Events](screenshots/en/40-events.png "Upcoming events with free places, and the form for a new event.")

With the **Events** module (needs Groups), the board or a group's leaders announce events: a
concert, a course, the summer party.

1. Create the event under **Events**: date, place, description, number of places, optionally a
   waiting list and a sign-up deadline.
2. Members sign up while logged in. For a **public** event, share the sign-up link: guests sign up
   without a login.
3. The organiser sees the list and exports it as CSV.

![An event](screenshots/en/41-event.png "Sign-ups with CSV export, the public sign-up link, cancelling the event.")

![Public sign-up](screenshots/en/42-signup.png "Guests sign up without a login and agree to the privacy notice.")

When someone signs off, the waiting list moves up. Guests' sign-ups are deleted some days after the
event (30 by default), as data protection asks.

Details: [Events](../backend/src/zaeme/modules/events/README.md)

## Address books

![Address books](screenshots/en/43-address-books.png "One address book per group to download, and who may see your own contact details.")

With the **Address books** module (needs Groups), every group has an address book (vCard) to open
on the phone or in the mail program.

* The board sees every member. Others see only the members who chose to share.
* Each member decides on the *Address books* page who sees their details (*only the board*, *my
  groups* or *all members*) and which ones (e-mail, phone, address).
* Optionally an administrator connects a **CalDAV/CardDAV server** (Nextcloud, Radicale …) under
  *Administration → Calendars and address books*, so phones get the groups' address books and
  calendars from there. Use an app password. Zäme writes one way: correct things in Zäme.

![Calendars and address books](screenshots/en/44-dav.png "The connection to a CalDAV/CardDAV server; the password is stored encrypted.")

Details: [Address books](../backend/src/zaeme/modules/addressbooks/README.md)

## General assembly

![General assembly](screenshots/en/35-assembly.png "Agenda, attendance, votes and elections, and the minutes.")

The general assembly is the supreme body of the association (Art. 64 ZGB). With the **General
assembly** module, the board prepares it under **Association → AGM**:

1. **Plan**: date, place and agenda (information, vote, election). A new assembly can start from the
   usual agenda.
2. **Invite**: check the sample letter, then invite every member, by e-mail or letter. Zäme refuses
   an invitation after the notice period (20 days unless the settings say otherwise).
3. **Replies**: members answer *I'm coming* or *Apologies*.
4. **On the day**: print the attendance list for signing, tick who is present.
5. **Decisions**: enter yes, no and abstain; Zäme shows the result by the majority rule (by default
   the majority of members present, Art. 67 ZGB). Only items on the invitation can be decided.
6. **Minutes**: Zäme drafts them with attendance and decisions; add the discussion and approve them.
   The assembly is then closed.

Members see the invitations, agenda, decisions and approved minutes.

Details: [General assembly](../backend/src/zaeme/modules/assembly/README.md)

## Expense claims

![Expense claims](screenshots/en/36-expenses.png "Submitted and approved claims, ready for the pain.001 payment file.")

With the **Expenses** module, members get their money back without paper.

**Member:** under **Expenses**, enter date, amount, purpose and a photo of the receipt. Enter your
IBAN once under *My data*. You can withdraw a claim until it is decided.

**Treasurer** (*Bookkeeping → Expenses*; the dashboard shows new claims):

1. **Approve** with the expense account (and project), or **reject** with a reason.
2. Download the **payment file** (pain.001) with all approved claims and upload it in the
   e-banking. Zäme pays nothing itself.
3. Book the payments: import the bank statement, or tick the claims and book them by hand.

Claims a treasurer approves or pays for themselves are marked for the auditors.

Details: [Expenses](../backend/src/zaeme/modules/expenses/README.md)

### Billing work, external people

* Besides expenses, a member can bill **work**: hours × rate, or an amount. Without their own bill,
  Zäme makes a work report as the voucher. A person who is not self-employed earns a wage: the
  treasurer sees a note, and above CHF 2,500 a year it belongs in [payroll](#employment-and-pay).
* **External people** (not members, paid by the association) are entered with the status *External
  (not a member)* and get a login to bill expenses and work. They get no fee invoice, no assembly
  invitation and no circulars.

## Donations

![Donations](screenshots/en/37-donations.png "Yearly totals per donor, booking form and PDF donation receipts.")

With the **Donations** module, *Bookkeeping → Donations* shows the donations of a year per donor.

1. **Book a donation**: donor (a member or an external donor), date, amount, account.
2. At year end, **Issue receipts**: each donor gets a numbered receipt with the year's donations and
   the tax exemption text from the settings (without that text it is a thank-you letter). A minimum
   amount leaves out small donors.
3. Print them all in one PDF, sorted by postcode.

If a donation changes after issuing, the receipt is marked *outdated*: issue it again. Members find
their own receipts under *My data*.

Details: [Donations](../backend/src/zaeme/modules/donations/README.md)

### Supporters

Under *Donations → Supporters* the treasurer sets levels (for example: at least CHF 100 in 12
months). Zäme works out each donor's level from the donations and until when it holds. Other
systems can read the list with an [API token](#api-tokens).

## TWINT

With the **TWINT** module, the association shows its TWINT codes where people pay and books the
payouts. Zäme does not make TWINT codes: get them free in TWINT's portal, best one per purpose.

1. Enter the code under *Bookkeeping → TWINT*: name, payment link or picture, income account,
   optionally a group, event or project. Group leaders and event organisers add their own.
2. Print the poster (*To print (PDF)*) for the stall.
3. When TWINT pays out, enter per code the gross amount and fee from TWINT's statement, with the
   statement as voucher. The bank import then matches TWINT's credit.

Details: [TWINT](../backend/src/zaeme/modules/twint/README.md)

## Employment and pay

![Employment & pay](screenshots/en/45-employment.png "Employments, open drafts and payouts, and the deadlines.")

Many associations pay a few people a little: the conductor, a trainer, the cleaner. The
**Employment & pay** module (*Finances → Pay*) handles their pay with the Swiss rules that most
often go wrong in a spreadsheet: AHV/IV/EO, ALV, accident insurance, small wages up to CHF 2,500
a year, culture associations.

1. **Settings and rates**: kind of association, compensation office, accident insurer, the rates
   they set.
2. **Add an employment** for a member or an external person: pay per month, hour, event or year,
   AHV number, IBAN.
3. Enter **hours and events** as they happen.
4. **Pay run**: pick the month; Zäme makes a draft payslip per employment with its computation and
   warnings. Check, then book.
5. **Payout**: download the pain.001 file for the e-banking; the bank import books the payouts.
6. **The year**: the AHV wage declaration (by 30 January) and the salary certificate figures.

![A payslip](screenshots/en/46-payslip.png "Gross wage, deductions, net wage and the association's contributions.")

![The pay year](screenshots/en/47-employment-year.png "Figures per person for the wage declaration and the salary certificates.")

A booked payslip is never edited: correct it with *Correct*. Employees with a login see their
payslips under *My data*. For more than a few employees, a payroll program or a fiduciary is the
better choice.

Details: [Employment & pay](../backend/src/zaeme/modules/employment/README.md)

## Documents

![Documents](screenshots/en/39-documents.png "Statutes, regulations and minutes with their versions, for the board or for all members.")

With the **Documents** module, statutes, regulations, minutes and annual reports are in one place.

1. **Upload** a document with title, kind, date and visibility: *board only* or *all members*.
2. For a revised version, *Upload a new version*: the old ones stay.
3. **Archive** a document that no longer applies, instead of deleting it.

Under *Settings → Statutes & law* the statutes link can point to the statutes in force; the
application form links them too. With the General assembly module, invitations and minutes are
listed here as well.

Details: [Documents](../backend/src/zaeme/modules/documents/README.md)

## API tokens

![API tokens](screenshots/en/48-tokens.png "Read-only access for another program, limited to chosen areas and an expiry date.")

With the **API tokens** module, another program (a spreadsheet, a script, the website) can read the
member list or the books without a password.

1. Under **Administration → API tokens**, give a name, what it may read and an expiry date.
2. Copy the token: it is shown once.
3. *Revoke* ends it at any time; the list shows when it was last used.

A token only reads and never more than your own login. It ends when your password changes.

Details: [API tokens](../backend/src/zaeme/modules/tokens/README.md)

## Annual accounts and year-end closing

![Annual accounts](screenshots/en/13-annual-accounts.png "Income statement and balance sheet with prior-year figures and signature lines.")

**Annual accounts** shows the income statement and balance sheet of any fiscal year with the prior
year, the result per [project](#projects-cost-centres) and signature lines. **Print / PDF** for the
auditors and the general assembly. A year in progress is marked *provisional*.

![Year-end closing](screenshots/en/14-year-close.png "Year-end closing checks the books before locking the period.")

**Year-end closing**, one year at a time, oldest first:

1. Zäme checks that the books are correct, the year is over and the balance sheet balances.
2. Confirm by typing the year.
3. The year is locked: corrections go into the next year, and a git tag marks the closed books so
   any change can be detected (GeBüV).

No closing entries are needed: the result carries forward by itself. When you start with Zäme, book
the opening balances once with a *Transfer*.

Details: [Core](../backend/src/zaeme/core/README.md)

### Budget

![Budget](screenshots/en/29-budget.png "Planned income and expenses per account next to last year's budget and actuals.")

With the **Budget** module, *Bookkeeping → Budget* holds one amount per income and expense account
for a fiscal year, also the coming one.

1. *Copy last year's budget* as a start, or type the amounts.
2. Save.

The annual accounts then show the columns *Budget* and *Variance*.

Details: [Budget](../backend/src/zaeme/modules/budget/README.md)

## Modules

![Modules](screenshots/en/31-modules.png "Switch optional modules on and off; switching off deletes no data.")

Members and bookkeeping are always there. An administrator switches the other modules on under
**Administration → Modules**, so a small association sees only what it uses. The
[overview](#overview) lists them.

* **Switching off deletes nothing**: the data is back when you switch the module on again, and its
  bookings stay in the books. A member's data export still holds everything.
* A module that needs another (Reminders and Households need Membership fees; Events and Address
  books need Groups) is switched on together with it.
* The **Help** page has a card for each module that is on. *Help → About Zäme* shows the version
  and the source code.

### Extensions

An association can have a module written just for it, as an **extension**. Whoever runs Zäme
installs it; it then appears on the *Modules* page, marked *Extension*, and stays off until you
switch it on. An extension sees all data: switch it on only if you trust its source. For
developers: [MODULES-AUTHORS.md](MODULES-AUTHORS.md).

## Settings

![Settings](screenshots/en/16-settings.png "Association details, IBAN for QR-bills, statutory options, and membership categories with their fees.")

Administrators change the settings under **Administration → Settings**:

* name, address, e-mail and **IBAN** of the association (needed for QR-bills);
* default language, fiscal year start, resignation notice, retention period;
* **membership categories** and their fees;
* custom member fields, envelope window, links to the statutes and the privacy notice;
* the settings of the modules that are on (reminder levels, assembly notice and majority, donation
  receipt text, e-mail status …).

*Logins & roles*, *Modules*, *Login with OpenID Connect*, *Calendars and address books* and *Pay →
Settings and rates* have their own pages.

## Data, backup and sharing

![Data and backup](screenshots/en/17-data-backup.png "One-click backup, integrity check, private git remote and the change log.")

All data is one folder of plain text files, which is also a git repository. **Every change is a
commit** with its author and time, so the history is complete and tamper-evident.

Under **Administration → Data & backup** (treasurer and administrator):

* **Download full backup**: one file with the whole history. Restore it with `git clone`.
* **Integrity check**: checks the git data and the books. Run it regularly (GeBüV).
* **Private git remote** (administrator enters it): Zäme pushes after every save; push and pull by
  hand too. Use an SSH deploy key, never a password in the address.
* The change history, the closed years and any failed background task.

The books open in other beancount tools (Fava); members and settings are YAML files you can read in
any editor.

Some things stay on the server and are **not in the backup**: two-factor setups, API tokens,
calendar links, the calendar server and OpenID Connect connections. After a restore from the backup
file, set those up again; members, books and documents are complete.

> The data contains personal data. Store it only in **private** repositories and give access
> only to the board.
{: .warn }

Details: [Core](../backend/src/zaeme/core/README.md) and [ARCHITECTURE.md](ARCHITECTURE.md)

### What runs in the background

A second program, the **worker**, runs next to the app (Docker starts it): it sends e-mails,
archives PDFs as vouchers, pushes to the git remote, syncs the calendar server and, once an hour,
lets resignations take effect and tidies up. A failed task is retried and shown under *Data &
backup*.

### Command line (for whoever runs the server)

Most work happens in the app. `zaeme --help` lists the commands on the server, for example
`zaeme init` (a new association), `zaeme reset-password` (when the only administrator is locked
out), `zaeme import-members`, `zaeme check` and `zaeme demo`. See [HOSTING.md](HOSTING.md).

## Running Zäme

Each association has its own Zäme: its own data, logins and server. Nothing is shared.

* **Self-hosted:** `docker compose up -d` starts the app, the server and the worker.
* **With a hosting service:** the service creates the association and sends the first administrator
  an invitation link.

Installation, configuration and e-mail setup: [HOSTING.md](HOSTING.md).

## Legal background in brief

| Topic | Rule | In Zäme |
|---|---|---|
| Who keeps the books | The board, by the bookkeeping rules of the OR (Art. 69a ZGB) | Treasurer role |
| Scope | Associations not obliged to register: income, expenses and assets (Art. 957 para. 2 OR) | Income/expense forms, double-entry underneath |
| Principles | Complete, truthful, every entry backed by a voucher, verifiable (Art. 957a OR) | Numbered vouchers, receipts, reversals instead of deletion |
| Retention | Books and vouchers 10 years (Art. 958f OR), tamper-evident (GeBüV) | git history, closing tags, integrity check |
| Audit | Formal audit only for large associations (Art. 69b ZGB), otherwise as the statutes say | Read-only auditor role, printable accounts |
| Resignation | 6 months' notice to year end; statutes may shorten (Art. 70 ZGB) | Online resignation with the date |
| Fees | Only if the statutes provide for them (Art. 71 ZGB) | Categories with fees |
| General assembly | Supreme body; majority of members present, only announced items (Art. 64, 67 ZGB) | Notice period, majority rule, minutes |
| Member list | Registered associations keep it 5 years after leaving (Art. 61a ZGB) | Deletion only after the retention period |
| Pay | Written payslip (Art. 323b CO), written terms (Art. 330b CO), social insurance | Payslip PDF kept as voucher |
| Data protection | Right of access (Art. 25 DSG), data minimisation | Self-service export, own data only, guests' sign-ups deleted |

Details and sources: [RESEARCH.md](RESEARCH.md). This is not legal advice; the statutes and the
current law take precedence.

## Editing this document

This guide is Markdown in English (`FEATURES.md`), German (`FEATURES.de.md`) and French
(`FEATURES.fr.md`). After editing, rebuild the HTML and PDF:

```
.venv/bin/python docs/build_docs.py --no-shots   # HTML + PDF only
.venv/bin/python docs/build_docs.py              # also retake the screenshots (needs Chromium)
```

Images use their Markdown title as caption: `![alt](screenshots/en/file.png "Caption")`. Screenshots
come from a fresh demo in the guide's language. Interface texts are in `frontend/src/locale/`,
server messages in `backend/src/zaeme/locale/`.
