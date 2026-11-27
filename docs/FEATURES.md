# Zäme – Feature Guide

Modern, open-source association management built for Swiss *Vereine*: members, self-service, double-entry bookkeeping, Swiss QR-bills, general assemblies, expense claims, donations, and annual accounts — all stored as plain text files in one private git repository.

**AGPL-3.0** `DE · FR · IT · EN` `Beancount + git` `19 optional modules` `Docker ready`
{: .badges }

**English** · [Deutsch](FEATURES.de.md) · [Français](FEATURES.fr.md) · [Software comparison](COMPARISON.md)
{: .lang }

[TOC]

## Overview

Zäme ("together" in Swiss German) takes the paperwork out of running a Swiss association — simple forms for volunteer boards and treasurers on the surface, open standards and Swiss law underneath.

* **Built for volunteers, trusted by auditors** — Day-to-day income and expense forms backed by real double-entry [beancount](https://beancount.github.io/) bookkeeping, numbered vouchers, attached receipts, and reversals instead of silent edits.
* **Swiss law built in** — Statutory resignation dates (Art. 70 ZGB), 5-year former-member retention (Art. 61a ZGB), general assembly notice & majority rules (Art. 64–68 ZGB), self-service data export (Art. 25 DSG), and tamper-evident git history (GeBüV).
* **The chained-Z mark (*Kette*)** — The logo is a **Z drawn as a chain** of four linked points: every change in Zäme is one git commit chained to the last, and nothing is ever taken out of the chain.
* **Modular & lock-in free** — Members and bookkeeping are always on; nineteen optional modules (and extensions of your own) switch on when needed (see [Modules](#modules)). Self-host with Docker and back up with a single click.
{: .highlights }

At a glance, Zäme covers the full administration of a Swiss association:

| Area | What you get |
|---|---|
| **Members** | Member register with categories, status, joining and leaving dates, custom fields, CSV export, deletion after the retention period |
| **Self-service** | Every member can get a login, keeps their own address up to date, sees their invoices, exports their data, and can declare their resignation online |
| **Permissions** | Roles for board, treasurer, auditor and administrator. A plain member login sees and edits **only its own data**. Optional two-factor login |
| **Login with OpenID Connect** | Optional sign-in with the account of a login service (Keycloak, Authentik, Nextcloud, Microsoft, Google or the hosting service), linked to the Zäme login; roles and two-factor login stay in Zäme |
| **Bookkeeping** | Simple income/expense entry with real double-entry bookkeeping underneath ([beancount](https://beancount.github.io/)), receipts attached to vouchers, reversals instead of deletions |
| **Invoices** | Annual membership fees in one click, Swiss **QR-bill** payment slips, PDF letters, payment tracking, reminders with fees |
| **Bank import** | camt files from any Swiss e-banking: payments are matched to their invoices, payouts to their expense claims and payslips, the rest is booked to the account you pick |
| **E-mail** | Invoices, reminders, login invitations, group messages, assembly invitations and event confirmations by e-mail, and circulars to a filtered member list (optional, needs a mail server) |
| **Online application** | A public form at `/apply`; the board accepts or rejects each application |
| **Groups** | Working groups with leaders, messages (kept and by e-mail), meetings with yes / no / maybe, date polls, attendance lists and a personal calendar subscription |
| **General assembly** | Agenda, invitation by letter or e-mail within the notice period, replies, attendance, votes and elections, minutes kept in git |
| **Annual accounts** | Income statement and balance sheet with prior-year figures, ready to print for the auditors and the general assembly. Year-end closing locks the period |
| **Projects** | Cost centres (an event, a section, a fund) chosen when booking; income, expenses and result per project in the annual accounts and as CSV |
| **Budget** | Budget per fiscal year and account, copied from last year if you like; budget and variance in the annual accounts |
| **Expense claims** | Members and external people submit expenses with a photo of the receipt and bills for work; the treasurer approves, books and pays them with a pain.001 file for e-banking |
| **Households** | Members who live together (a family, a couple) get one fee invoice to a contact person; a family category counts once per household |
| **Donations** | Donations per donor (members and external donors), the year at a glance, a yearly donation receipt as PDF for tax-exempt associations, all receipts in one print run |
| **TWINT** | TWINT codes from the TWINT portal per group, event or purpose: the QR code on the page and as a poster, payouts booked per code with fee and project |
| **Employment & pay** | For associations that pay a few people (conductor, coach, cleaning): employments, hours and events, payslips with AHV/IV/EO, ALV, accident insurance and the small-wage rules, booking, payout with a pain.001 file, the AHV wage declaration and the salary certificate figures |
| **Inventory** | Instruments, costumes and equipment with serial number, value and location; who has borrowed what since when, with the history of earlier loans |
| **Documents** | Statutes, regulations, minutes and annual reports with all their versions, for the board only or for all members; the settings can link the statutes in force |
| **Address books** | One address book per group to download (vCard) for phone and mail program, or on your CalDAV/CardDAV server together with the groups' calendars; each member decides who besides the board sees their contact details |
| **Events** | Public events (a concert, a course, the summer party) with sign-up also for non-members, limited places and a waiting list, the list as CSV; guests' data is deleted after the event |
| **API tokens** | Read-only access for other programs (a spreadsheet, a script, the website), limited to chosen permissions and an expiry date, revocable at any time |
| **Data & backup** | Every change is a git commit with author and timestamp. Back up with `git clone` or a one-file download. Share through any private git remote. A background worker sends, archives and tidies up |
| **Running it** | One instance per association: self-hosted with Docker, or run by a hosting service |

The interface speaks **English, German, French and Italian**. Every person picks their language with
the switch in the menu bar (DE · FR · IT · EN), and the choice is remembered in the browser. The
Italian texts have not yet been reviewed by a native speaker. Without a choice,
Zäme follows the browser's language, then the association's default language. Screenshots in this
guide come from the built-in demo association (`zaeme demo --lang en`), so all names are fictitious.

> **Try it yourself:** `zaeme demo ~/zaeme-demo --lang en && zaeme serve ~/zaeme-demo` starts the
> demo's server; `npm run dev` in the folder `frontend/` then serves the app at
> http://localhost:5173. Sign in with `anna` (administrator and board), `beat` (treasurer), `carla`
> (auditor), `dario` or `erika` (members; they share a household, whose fee invoice goes to dario),
> password `demo-passwort-1`.

## Signing in

![Login page](screenshots/en/01-login.png "Sign-in page. Members can use their username or e-mail address.")

* Members sign in with their **username or e-mail address**.
* There is no self-registration. An **administrator** creates the login on the member's page, in
  the **Login** card: a username (suggested from the name; 2–40 characters, only a–z, 0–9, dot,
  hyphen and underscore) and any **additional roles**. With e-mail set up and an address on file,
  tick *Send the invitation by e-mail*; otherwise the page shows the **personal invitation link**
  once, to pass on in person. The link is valid for 14 days and works once. Until the member has
  chosen a password, the login is marked *Invitation pending*. For an existing login the same card
  offers *Create new invitation/reset link* (by e-mail or shown) and *Edit roles*.
* A password needs **at least 10 characters** and must not consist only of lowercase letters: add
  a digit or a capital letter.
* **Forgot your password?** on the sign-in page sends a one-time link by e-mail, valid for two
  hours. The page doesn't reveal whether a login exists: the answer and the steps behind it are the
  same for a known and an unknown login (the link arrives a few seconds later). At most five
  requests an hour are sent; further ones get the same answer, but nothing goes out. A link you
  requested yourself does not cancel an invitation from the board; once a password is set with
  either, both stop working. Without e-mail, the page asks the member to contact the board, and an
  administrator creates a new reset link. The sign-in page shows *Forgot your password?* only where
  the link can be sent (e-mail on and a public address).
* Links in e-mails (reset, invitations, circulars, group messages, expense claims) always use the
  instance's public address `ZAEME_BASE_URL`, never the address a request names; without it, only
  on the server's own computer (`localhost`), otherwise the request is refused with a note to set it.
* **Two-factor login** (offered, never required): under *Change password*, anyone can add a code
  from an authenticator app (Aegis, FreeOTP, Google or Microsoft Authenticator …). Setup shows a QR
  code and eight one-time **recovery codes**, shown **only once**: print or save them. The page then
  says how many are left; for new ones, switch two-factor login off and on again. Switching it off
  needs your password and a current code (or a recovery code). While it is on, saving sensitive settings asks for the current code too (for
  example *Login with OpenID Connect* or *Calendars and address books*). The secrets stay on the
  server, never in git or the backup: after a restore on another server everyone signs in with the
  password alone and sets up the app again. Switching on and off is recorded in the event log. If
  somebody loses both phone and recovery codes, an administrator resets it under **Administration →
  Logins** (page *Logins & roles*, *Reset 2FA*); not their own, which goes off only as above.
* After repeated failed attempts, sign-in is blocked for 15 minutes.
* A sign-in lasts about **8 hours**; then Zäme shows the sign-in page again (the operator can
  change this with `ZAEME_SESSION_MAX_AGE`, in seconds).
* Changing the password, also with an invitation or reset link, signs out every other session of
  that login; any invitation or reset link still open stops working, and the login's API tokens end.

### Login with OpenID Connect

With the **Login with OpenID Connect** module (off by default) members sign in with the account of
a login service that speaks OpenID Connect: Keycloak, Authentik, Zitadel, Nextcloud, Microsoft
Entra, Google, or the account of the hosting service that runs the instance. Zäme is a plain,
generic client; nothing is specific to one product.

![Login with OpenID Connect](screenshots/en/49-oidc.png "'Login with OpenID Connect': the login service's address, client ID and secret, and the addresses to register at the service.")

* The sign-in page shows **Log in with <name>** (the button label set on the settings page, otherwise
  the service's name). Zäme never creates a login from it: a login is
  *linked* to one account at the service. A member links it once under **My data → Login with …**
  (own password and, if on, the code from the app first, then the service's sign-in page) and can
  remove the link there again. A hosting service links the logins of its instances itself.
* Roles, permissions and the member record stay in Zäme. With two-factor login on, Zäme still
  asks for the code after the service. An inactive login or a member who has left cannot sign in
  this way either; an unknown account gets one neutral answer.
* Optionally (**link by e-mail**, off by default) the first sign-in links the login automatically,
  but only if the service confirms the e-mail address and exactly one active login has it.
* Optionally **password login off for linked logins**: they then sign in only through the service,
  and the password form is folded on the sign-in page. Logins without a link keep their password,
  so nobody is locked out.
* Signing out of Zäme also signs out at the service when it offers that (RP-initiated logout); a
  service that supports back-channel logout ends the Zäme session when the person signs out there.
* Set up by an administrator under **Administration → Login with OpenID Connect** (saving needs the own
  password and second factor), by the operator in the instance configuration (`ZAEME_OIDC__ISSUER`,
  `__CLIENT_ID`, `__CLIENT_SECRET` …), or by a hosting service through `PUT /api/instance/oidc`
  ([HOSTING.md](HOSTING.md)); the last two are shown read-only, and the module can then not be
  switched off on the *Modules* page.
* The page asks for the service's address (**issuer**), the **client ID** and the **client secret**;
  leave the secret empty for a **public client** (PKCE only, client authentication *none*). It also
  sets the **button label**, the scopes (default `openid email profile`) and how Zäme authenticates at
  the token endpoint (`client_secret_basic`, `client_secret_post` or none). When you switch to another
  service or client, enter the secret again. The secret is stored encrypted on the server and never
  shown again.
* **Test the connection** checks that the service answers, that its signing keys can be read and
  that the stored secret can still be decrypted. The page also shows how many logins are linked.
* **Remove the login service**: everyone signs in with username and password again. The links are
  kept in case the service is set up again later.
* A login without a password (one a hosting service created) cannot link or unlink itself under
  *My data*, because that asks for the password; an administrator creates a reset link so it gets one.
* Linking and unlinking are events in the log; the personal data export shows the linked account.

**Registering Zäme at the service** (the settings page shows these addresses): a client with
*Authorization Code* and PKCE (S256), normally confidential (with a client secret), or public without
one; scopes `openid email profile`,

* redirect URI `https://<instance>/login/oidc`,
* post-logout redirect URI `https://<instance>/`,
* optional back-channel logout URI `https://<instance>/api/auth/oidc/backchannel-logout`.

The instance needs its public address (`ZAEME_BASE_URL`). The issuer must be entered exactly as the
service names it in `/.well-known/openid-configuration` (in Keycloak the realm's address). Zäme
accepts only ID tokens signed with RS256, PS256 or ES256, reaches the service only over https and
never in a private network (unless the operator allows it). Details: [ARCHITECTURE.md](ARCHITECTURE.md) and, for a hosting service, [HOSTING.md](HOSTING.md).

### The dashboard

![Dashboard for a board member](screenshots/en/02-dashboard-admin.png "The dashboard adapts to the roles of the person signed in. Board and treasurer see member and finance figures.")

The start page (**Overview**) shows what matters to the person signed in:

* **Everyone:** their own membership card (with a declared leaving date) and any open invoices;
  with the Groups module, the next meetings and open date polls of their groups.
* **Board, treasurer, administrator** (whoever sees the member list): current members, applications
  and declared resignations, members per category, and the pending resignations with their dates.
* **Treasurer / board / auditor:** cash and bank balances, the result for the current year, and
  open receivables. If someone edited the books by hand and broke them, a warning shows here.
* **With the General assembly module:** the next assembly you are invited to, with date, place and
  your answer (or a reminder to reply), and a link to the invitation and agenda.
* **With the Households module:** the open household invoices that cover you, marked as going to
  the household's contact person (read-only).
* **With the Expenses module** (treasurer, administrator): *Open expense claims*, the oldest claims
  still to check with how many and how much, and the approved claims not yet paid.
* **With the Employment & pay module:** for treasurer, auditor and administrator a *Pay* card with
  the main warnings, the drafts and the wages not paid yet; employees with a login see their newest
  payslip.
* **With the Inventory module:** what you have borrowed; for those who read the member list, what
  is lent out now, the longest first, with links to the items.
* **With the Documents module:** the newest documents you may see, with a link to the file.

## Member self-service

Every member, even with no extra role, can do the following under **My data**:

![My data](screenshots/en/03-me.png "'My data': members keep their contact details up to date and see their invoices.")

* **Update their contact details**: name, address (the country as a two-letter code such as CH),
  e-mail, phone, date of birth, the **language for letters and e-mails** (invoices, reminders and
  invitations then come in that language, otherwise in the association's), with the Expenses module
  the **IBAN for expense refunds** (Zäme checks it), and the custom fields the board made editable
  for members (for example their instrument).
* **See their membership**: number, category, status, joining and leaving dates, function, the
  custom fields that are only visible, their **household** (and who receives its invoices) and their
  login with its roles. These fields are **read-only** for members; only the board changes them, and
  the server enforces this, not just the form. The board's internal notes and the *No reminders*
  flag are not shown in the app (but they are part of the data export, see below).
* **See their invoices** and open each one with its QR payment slip, to print or scan in e-banking;
  with the Households module also the invoices to their household that cover them, read-only.
* **Change their password** and switch on **two-factor login**.
* **Turn off circulars** (*No circulars by e-mail*), the e-mails the board sends to many members.
* **With the modules on:** *My groups* with links to *My dates* and to *Address books and who sees
  my contact details*; their expense claims (see *Expense claims*); *Borrowed by me* (Inventory);
  the association's documents for all members (Documents); *My donations* per year with the
  donation receipt as PDF for the tax return (Donations); their payslips and yearly figures
  (Employment & pay); linking their login to the login service (Login with OpenID Connect).
* **Export all their data** (*Export my data*) as a JSON file. It contains the complete member
  record, the login (roles and creation date, never the password), all bookings that concern them,
  the event-log entries about them (reminders, e-mails, two-factor on/off …), the circulars they were
  sent, and what every module keeps about them, also modules that are switched off: groups with their
  messages, answers and poll votes, the calendar subscription, assembly invitations with reply and
  attendance, event sign-ups, expense claims, household, loans, donations and receipts, API tokens,
  the linked OpenID account and payroll. If a module's part cannot be read, the export still comes
  and names the module that is missing. This implements the right of access under Art. 25 of the Data
  Protection Act (DSG). **Note for the board:** the export contains everything in the member file,
  including the *internal notes* and board-only custom fields. Write there only what you could show
  the member.
* **Declare their resignation** online, while the membership is active; the leaving date then
  shows under *Membership* and on the dashboard.

### Resignation according to Art. 70 ZGB

![Declaring a resignation](screenshots/en/04-resign.png "Before confirming, the member sees exactly when the resignation takes effect.")

By law, a member can always resign with **six months' notice to the end of the calendar year**,
or of the administrative period (Art. 70 para. 2 ZGB). The statutes may shorten this notice but
not lengthen it. Zäme calculates the effective date automatically and shows it before the member
confirms. For example:

| Declared on | Notice | Effective |
|---|---|---|
| 30 June 2026 | 6 months | 31 Dec 2026 |
| 1 July 2026 | 6 months | 31 Dec 2027 |
| any day | 0 months (statutes allow leaving at any time) | same day |

The notice period and the fiscal year are set in **Settings**. The board sees
pending resignations on the dashboard. Once the date has passed, the member's status changes
automatically to "Resigned".

### What a member cannot see

![Access denied](screenshots/en/19-forbidden.png "A plain member who tries to open the member list gets 'No access'.")

Pages a member has no right to are not shown in their navigation. Opening one by URL anyway
returns **"No access"**. The same check applies to every action, including invoices
and QR slips of other members.

The menu bar at the top shows **Overview**, **My data** and, with its module on, **Expenses** to
everyone. A member without a board role finds the association's pages right next to them: *AGM*,
*Documents*, *Groups*, *Dates*, *Events* and *Address books* (each only with its module on). The
board, the treasurer, the auditors and the administrators get drop-down sections instead:

* **Association**: AGM, Documents, Groups, Dates, Events, Address books
* **Members**: Members, Inventory
* **Finances**: Bookkeeping, Invoices, Annual accounts, Pay
* **Administration**: Logins, Settings, Modules, Calendars and address books, Login with OpenID
  Connect, Data & backup, API tokens

Everyone sees only the entries they may open; a section with a single entry is a plain link. One
section opens at a time and closes when you pick a page, click elsewhere or press Escape. On a phone
everything is behind the ☰ button, and the sections open in place.

![Mobile view](screenshots/en/18-mobile.png "The interface works on phones. The menu collapses behind the ☰ button.")

## Roles and permissions

Every login is linked to exactly one member record and always has the role **Member**.
Further roles add rights:

| Permission | Member | Board | Treasurer | Auditor | Administrator |
|---|:-:|:-:|:-:|:-:|:-:|
| Own data, own invoices, data export, resignation | ✓ | ✓ | ✓ | ✓ | ✓ |
| See the member list | | ✓ | ✓ | | ✓ |
| Create and edit members | | ✓ | | | ✓ |
| Read bookkeeping and reports | | ✓ | ✓ | ✓ | ✓ |
| Book entries, issue invoices, record payments, close the year | | | ✓ | | ✓ |
| Backup and git synchronisation | | | ✓ | | ✓ |
| Create groups, choose their leaders, write to the automatic groups (module *Groups*) | | ✓ | | | ✓ |
| Send circulars by e-mail (module *E-mail*) | | ✓ | | | ✓ |
| Prepare general assemblies, invite, record attendance, decisions and minutes (module *General assembly*) | | ✓ | | | ✓ |
| Keep the inventory and lend items (module *Inventory*) | | ✓ | | | ✓ |
| File association documents and read the board's (module *Documents*) | | ✓ | | | ✓ |
| Download every member's address book (module *Address books*) | | ✓ | ✓ | | ✓ |
| Create read-only API tokens for other programs (module *API tokens*) | | ✓ | ✓ | | ✓ |
| Announce events and see every sign-up list (module *Events*; group leaders for their group's events) | | ✓ | | | ✓ |
| See employments and payslips (module *Employment & pay*; employees see their own) | | | ✓ | ✓ | ✓ |
| Add employments, run and book payroll (module *Employment & pay*) | | | ✓ | | ✓ |
| Manage logins and roles, change settings | | | | | ✓ |

![Logins and roles](screenshots/en/15-logins-roles.png "'Logins & roles': administrators assign roles with checkboxes. The table below explains each role.")

* *Manage logins and roles, change settings* also covers switching modules on and off, the pages
  *Login with OpenID Connect* and *Calendars and address books*, and setting the git remote.
* The **auditor** can read all books and reports but cannot change anything and does not see the
  member list. What the audit needs stays visible: the names on bookings, expense claims and
  donations, and with Employment & pay the employees' details (address, birth date, AHV number, IBAN).
* The table *What can each role do?* on *Logins & roles* lists only the permissions of the modules
  that are on. The badge *2FA* marks logins with two-factor login, *Invitation pending* those whose
  password has not been set yet.
* The last active administrator cannot be removed, so you cannot lock yourself out.
* Deactivating a login (untick *Active*) takes effect immediately, even for sessions that are already
  open. Its personal calendar link stops working and its API tokens end for good.

## Managing members

![Member list](screenshots/en/05-members.png "Member list with search, status and category filters, and CSV export.")

The member list (**Members**) shows the **current members** (status *Member* and *Resignation
declared*) unless you pick another status or *All*, and can be filtered by category. The search
looks at number, name, place, e-mail, phone and the values of the custom fields (for example every
*Trumpet*). Each row shows the category, the status (with the leaving date), the function and the
login name, if there is one. With the E-mail module, **E-mail this selection** opens a circular to
the members of the chosen status and category.

**CSV export** downloads **all** members of every status (not only the filtered list), with all
fields except the internal notes and with the custom fields as columns `custom.<key>`. It opens
directly in Excel; filter by the status column there, for example for invitations or attendance and
voting lists.

**+ Add member** (board, administrator) opens an empty member form. Only first and last name are
required; a new member starts as *Member* in the first category, with today as joining date and the
country CH, and gets the next free number (`M0001`, `M0002` …). An e-mail address can belong to only
one member, also within a family, because it is also used to sign in.

![Member detail page](screenshots/en/06-member-detail.png "Member page: personal details, membership, login, invoices and a full change history.")

On a member's page:

* the **board** edits personal details and membership data (category, status, joining and leaving
  dates, function such as "President", internal notes, *No reminders*) and the **custom fields**,
* an **administrator** creates the **login** (see *Signing in*): a suggested username, optional
  extra roles, and the invitation by e-mail or as a link shown once; *Create new invitation/reset
  link* and *Edit roles* for an existing login,
* the **treasurer** (or an administrator) issues an **individual invoice** (text, amount, date, due
  date), for example for a trip registration, with the Membership fees module. It gets a QR-bill, is
  archived and reminded like a fee invoice; its income is booked to *Membership fees* (book a
  transfer to show it elsewhere),
* everyone who sees the member list sees the **change history**: the last 20 changes to this record,
  with who made them and when, taken from git (the full history stays in the data repository).

**Statuses:** Application · Member · Resignation declared · Resigned · Excluded · Deceased · External (not a member, see *Expense claims*).

**Retention:** former members' data can only be deleted once the retention period has passed.
By default that is 5 years after leaving, matching Art. 61a ZGB for registered associations. The
period counts from the **leaving date**: for an excluded or deceased member, enter it on the member
page, otherwise it never starts. Once it is over, the member's page shows **Delete personal data**
(board, administrator). In one commit it removes the member file, the login with its two-factor
setup and API tokens, and what the modules keep about the person (group memberships, household
links, returned loans, calendar link, OpenID Connect link). The deletion is refused, with the reason,
while the person still has an item of the association (module *Inventory*: the loan is the record
of who holds it), has a running employment or payslips that must be kept 10 years (module
*Employment & pay*), or while a module that holds data about them is missing. Their bookings and
vouchers remain, including the archived invoice PDFs with name and address, because books and
vouchers must be kept for 10 years (Art. 958f OR); bookings keep the member number. Earlier versions
of the record stay in the git history, the tamper-evident record of the books, and in existing
backups, which is why access to the repository must stay limited to the board.

**Importing members** in bulk is done once, by whoever runs the server, on the command line:
`zaeme import-members <data directory> members.csv`. The file is UTF-8 (as Excel saves *CSV UTF-8*),
separated by semicolons, commas or tabs, with a header row using the column names of the CSV export
(`first_name`, `last_name`, `street`, `postcode`, `city`, `email`, `category`, `joined` …, and
`custom.<key>`). Unknown columns and `id` are ignored: every member gets a new number. Dates may be
written `2026-03-01` or `01.03.2026`. The import is all or nothing: if one row is invalid (an unknown
category, a wrong date, an e-mail address already used), nothing is imported and the error names the
problem. There is no import in the web app.

### Custom member fields

Under **Settings → Custom member fields** the administrator adds the fields the association needs,
for example *Instrument*, *Licence number* or *T-shirt size*. Each field has a label, a type
(text, number, date, or a choice from a list separated by commas) and says what the member gets:

| For the member | Board | Member |
|---|---|---|
| board only | sees and edits | does not see it in the app |
| visible | sees and edits | sees it under *Membership* |
| visible and editable | sees and edits | changes it under *My data* |

The fields appear on the member page and as columns `custom.<key>` in the **CSV export**; the same
columns are read by `zaeme import-members`. A member's personal data export (Art. 25 DSG) always
contains every value, also those of board-only fields. To remove a field, clear its label: the
values already entered stay in the member files, in the CSV export and in the data export, and the
member page lists them as values of removed fields. If the options of a choice or the type of a
field change, a value entered before stays until someone changes it.

### Households

![Households](screenshots/en/32-households.png "'Households': members living together receive one consolidated fee invoice addressed to their contact person.")

With the **Households** module on, the board links members who live together, such as a family or
a couple, into a **household** (*Members → Households*). Each household has a name and a
**contact person** who gets the household's invoice; the board can change both at any time.

* A member belongs to **one household at a time**. *Create household* on a member's page or on the
  households page starts one with that member as contact; further members are added on the
  household's page.
* **Taking a member out** (*Remove*) keeps the link with an end date: the household's page lists
  former members with *since* and *until*, and the change log shows every step. If the contact
  leaves, the next member becomes the contact.
* The member page shows the household and its members, and the invoices that went to the household
  for this member. The member sees their household under *Membership* and in the personal data
  export. A member who is not the contact also sees the household invoices that cover them, under
  *My invoices* and, while open, on the *Overview*: read-only, with the contact as addressee (the
  invoice itself, its QR code and PDF stay with the contact, who pays it).
* Under **Settings → Membership categories & fees** a category can be marked **per household** (for
  example a *Family membership*): its fee is invoiced once per household instead of once per member
  (how the household invoice is made up: see *Annual membership fees in one click*).
* The household's page lists the **invoices to the household** (for those who see the books) and its
  last 20 changes. Households nobody belongs to any more are listed apart as *Dissolved households*.
* When a former member's data is deleted after the retention period, their links go too; a
  household left without anybody is removed.

### Inventory

With the **Inventory** module on, the board keeps a list of what the association owns
(*Members → Inventory* in the menu): instruments, costumes, uniforms, equipment. Each item has a number
(`I0001`), a name, a category, a serial number, a value (for example for the insurance), a location
and notes. The list can be searched and filtered by category and by *lent out*, *available* or
*retired*; it shows the total value and can be exported as CSV.

![Inventory](screenshots/en/38-inventory.png "'Inventory': the association's items with category, value and who has borrowed them.")

* **Lending**: on an item's page choose the member and the start date (and a note such as *with
  case*). An item is lent to one member at a time, only to current members, and never with dates in
  the future.
* **Taking back**: *Record return* with the date. The loan stays on the item's page with *since*
  and *until*, so the page shows who had it before; every step is also a commit.
* **Retiring** instead of deleting: an item that was sold, broken or lost is *retired* (only once it
  is back). It keeps its page and history and can be taken back into the inventory.
* The **member page** lists what the member has borrowed and had borrowed. The member sees their
  own loans under **My data** (item, serial number, since, until; not the value or the board's
  notes) and in the personal data export, also while the module is off.
* Reading the inventory needs the member list (board, treasurer); changing it needs the permission
  *Keep the inventory and lend items* (board, administrator). The inventory is not part of the
  bookkeeping: a purchase is booked as usual, the value here is for information.

## Bookkeeping

![Bookkeeping overview](screenshots/en/07-finance.png "'Bookkeeping': balances of all accounts for the selected fiscal year and the latest bookings.")

The bookkeeping is **real double-entry accounting** stored in the open
[beancount](https://beancount.github.io/) format. Most associations only need simple bookkeeping
(Art. 957 para. 2 OR), so day-to-day entry is just **Income** or **Expense**.
The balance sheet and income statement then follow automatically.

### Recording an entry

![Recording an expense](screenshots/en/08-book-expense.png "Recording an expense: date, amount, text, which account paid it, and the kind of expense. A receipt can be attached.")

| Form | Asks for | Typical use |
|---|---|---|
| **Income** | money account received into + kind of income | donations, event income, subsidies |
| **Expense** | money account paid from + kind of expense | rent, material, bank charges |
| **Transfer (debit/credit)** | debit account + credit account | opening balances, cash deposited at the bank, accruals |

* Amounts can be typed Swiss-style, for example `1'234.50` or `12,30`.
* Attach a **receipt**: a PDF, a photo (JPEG, PNG, WebP) or a text file (TXT, XML, CSV), up to
  15 MB. It is stored with the voucher under `documents/<year>/` and versioned in git. Photos (JPEG, PNG, WebP) are turned upright and scaled down to at most
  2000 pixels, so ten years of retention don't bloat the archive; PDFs are kept as uploaded.
  Location, camera and other metadata are removed. HEIC photos (the iPhone's own format) are
  refused with a hint to upload JPG or PDF: Zäme could neither shrink them nor remove the location.
  An iPhone sends a photo picked in the browser as JPEG anyway.
* **Partner (optional)** names the other party (the municipality, a supplier); the journal shows it
  next to the text.
* **Book & next** saves and opens an empty form for the next entry.
* The voucher page shows a photo receipt directly and has **Open** and **Download** for any receipt.
  In the journal, a 📎 marks entries with a receipt.

### Vouchers, reversals and the account ledger

![Voucher](screenshots/en/10-voucher.png "Every entry is a numbered voucher showing debit and credit, who entered it, and where it is stored in the ledger.")

* Every entry gets a **sequential voucher number** (`2026-0001`, `2026-0002`, …).
* Entries are **never edited or deleted**. A mistake is corrected with **Reverse**,
  which books the exact opposite entry, and then the entry is made again correctly. This keeps
  the books verifiable, as the principles of proper bookkeeping require (Art. 957a OR).
* **Reverse** asks for a **reason** (it becomes part of the reversal's text) and a **date** (today by
  default; it must lie in an open period). The voucher and its reversal link to each other, and the
  journal shows reversed entries struck through. A reversal itself can't be reversed: book the entry
  again instead. Some entries made by a module refuse to be reversed while something depends on
  them, for example the approval of an expense claim or a payslip already paid out (reverse the
  payout first).
* Before any change is saved, beancount checks it. If an entry would make the books invalid
  (unbalanced, unknown account, period already closed), it is refused and nothing is stored.

![Account ledger](screenshots/en/09-account-ledger.png "Account ledger of the bank account with opening balance and running balance.")

The **Journal** lists all entries of a fiscal year. Choosing an account shows its ledger with
opening balance and running balance. Both can be exported as CSV. With a project chosen as well,
the ledger lists only that project's entries and therefore shows no balance.

### Chart of accounts

The default chart of accounts follows the numbering of the Swiss **Kontenrahmen KMU**, which
treasurers and auditors know: 1xxx assets, 2xxx liabilities and association capital,
3xxx income, 4xxx–6xxx expenses (except 6950 *Financial income*, which is income, as in the KMU
chart), 8xxx taxes and extraordinary items. New accounts (a number of 3 to 6 digits, not yet used)
can be opened at any time under **Chart of accounts**; renaming or closing an account is not
possible in the app. Receivables are tracked per member automatically.

The forms *Received into* / *Paid from*, recording a payment, the bank import and paying out expense
claims offer only the association's **money accounts**: 1000 *Cash* and 1020 *Bank* in the default
chart. A second bank or savings account opened under *Chart of accounts* is available in the
**Transfer** form but is not a money account. To make it one, whoever looks after the data directory
adds the line `role: "money"` under its `open` entry in `ledger/accounts.beancount`.

### Projects (cost centres)

![Projects](screenshots/en/33-projects.png "'Projects': income, expenses and result per project or cost centre for the fiscal year, plus CSV export.")

A project is anything whose result the board wants to see on its own: the summer party, the
annual concert, the youth section, a fund for new uniforms. The treasurer lists them under
*Bookkeeping → Projects* (a name; the key, e.g. `summer-party`, is made from it) and then picks
one in the **Project** field when recording an income or expense, when booking a line of the bank
import or when approving an expense claim. The field only appears once there are projects.

* The project is stored in the ledger as the beancount tag **`#projekt-<key>`** on the entry, so
  other beancount tools (Fava, `bean-query`) can filter by it as well.
* *Bookkeeping → Projects* and the **annual accounts** show **income, expenses and result per
  project** for the fiscal year, then the line *No project* and the total, which equals the income
  statement. **CSV** exports the same table; a click on a project opens its entries in the journal,
  which can also be filtered by project (and its CSV export has a project column).
* Entries are never changed, so the project isn't either. A wrong project is corrected on the
  voucher with **Change project**: the entry is reversed (the reversal keeps the old project, so it
  nets to zero there) and booked again with the new project, in one commit. Within an open period
  both carry the date of the original entry; in a closed one they are booked today. Invoices,
  payments and other entries made by a module are corrected by reversing and booking again by hand.
* A project that is over is **closed** (untick *active*): it is no longer offered when booking but
  stays in the reports of the years it has entries in. A project with entries can't be removed.
* Board and auditors read the results; only the treasurer (and the administrator) edits the list
  and books.

## Invoices and QR-bill

![Invoices](screenshots/en/11-invoices.png "'Invoices': open or all invoices, and the annual fee run.")

### Annual membership fees in one click

Under **Invoice membership fees** the treasurer picks the period, invoice date, due date
and member categories. Zäme then creates an invoice for every member of those categories who is a
current member on the **invoice date**, using the fee defined for each category. Running it twice for the same period does
nothing for members who were already invoiced.

* The **period** is free text (`2026`, or `2025/26` for a fiscal year that doesn't follow the
  calendar year); it is what *already invoiced* refers to.
* The categories with a fee are ticked in advance. A category with fee 0 (honorary members, for
  example) never gets an invoice.
* The text is *Membership fee <period>* unless you write your own. Without a due date, reminders
  count from 30 days after the invoice date.
* Single invoices are made elsewhere: an **individual invoice** on the member page, or the fee
  invoice when an online application is accepted.

With the **Households** module on, the members of a household get **one invoice to the contact
person**, listing their names. A category marked *per household* counts once (the highest such fee
if members are in different household categories), any other category once per member, all on the
same invoice. A member who joins a household later in the year in a *per household* category is
already covered. Members in no household get their own invoice as before.

Each invoice is a booking (receivable from the member, income "membership fees"). Its status is
always derived from the books: **open** · **overdue** · **partly paid** · **paid** · **cancelled**.

**Cancelling an invoice:** an invoice is never deleted. Open its booking (the voucher number on the
invoice page) and click **Reverse**, with a reason. The invoice is then *cancelled*, and any reminder
fees on it are reversed in the same step. A cancelled invoice is no longer in the open list, the
batch print or the reminders, and the bank import no longer matches its reference. The next fee run
for the same period invoices that member again.

### QR payment slip

![Invoice with QR-bill](screenshots/en/12-invoice-qr.png "Invoice with Swiss QR-bill. Members see the same page for their own invoices and can print it or scan the code in e-banking.")

* The payment part follows the Swiss QR-bill standard and is labelled in the reader's language. With a normal IBAN it carries an
  **RF creditor reference (ISO 11649)**. With a **QR-IBAN** it carries a **QR reference**.
* Members open their own invoices under **My data** and can pay by scanning the code.
* **PDF** on the invoice gives the A4 letter with the payment part at the bottom, **Original** the
  copy archived when it was issued, and **Print** prints the page as shown.
* QR-bills need the association's address and a valid IBAN or QR-IBAN in *Settings*, and work in
  CHF or EUR. Until then the invoice list shows a warning with a link to the settings, and invoices
  are not archived.
* Next to the letter, the invoice page shows the reference, the booking, the reminders sent (each
  with its *Original*), the e-mails sent and the payments, each linked to its voucher.
* The treasurer records incoming payments on the invoice: **Record payment** suggests the open
  amount and the *Bank* account; change the amount for a partial payment.

### PDF letters and batch printing

* **PDF** on an invoice gives an A4 letter: sender, the recipient's address placed for a Swiss
  window envelope (window right or left, see *Settings*), the amounts, and the QR payment part at
  the bottom, ready to cut off. The letter uses the DejaVu Sans font, so names like *Čapek* or
  *Łukasz* print correctly; the payment part uses Liberation Sans, as the QR-bill rules require.
  Long addresses are set smaller so they stay inside the window.
* **Print open invoices (PDF)** on the invoice list puts all open invoices into one PDF, sorted by
  postcode and name, with a cover page giving the count and total. When e-mail is set up, this
  button prints only the letters for members without an e-mail address.
* Each letter is written in the member's language (*Language for letters and e-mails* on the
  member page), else in the association's language.
* Printing and e-mail always produce the letter fresh from the books (with any reminder fees and
  payments). In addition, every new invoice is **archived once as issued**: the worker stores its
  PDF as a voucher under `documents/<year>/invoices/` (committed, kept 10 years like all vouchers).
  **Original** on the invoice opens it, and the invoice booking shows it as its voucher. For
  invoices from before this feature, `zaeme archive-invoices <data dir>` creates the missing PDFs,
  marked on the page as archived later (reminder letters too). While the IBAN or the association's address is missing,
  the worker waits, so the original always has its QR payment part.

![PDF letter](screenshots/en/21-invoice-pdf.png "PDF letter for a window envelope, with the QR payment part at the bottom.")

### Reminders

**Invoices → Reminders** lists the open invoices whose next reminder level is due. The default
levels are a *payment reminder* 10 days after the due date (free), then a *first* and *second
reminder* 20 days after the previous deadline each, with fees of 5.00 and 10.00. Levels, days and
fees are set under *Settings*.

* Tick the invoices, pick the date and click **Create reminders**. Zäme records each reminder,
  books any fee onto the invoice (it is part of the open amount and is paid through the same QR
  reference; the income goes to *Other income*), sets a new deadline and offers the letters as one
  PDF (**Open the reminder letters**).
* The invoice page shows the reminders sent; a level is never sent twice. Each reminder letter is
  archived as sent (`documents/<year>/reminders/`, **Original** next to it), and a reminder fee
  booking shows it as its voucher.
* After a reminder the member has a **new payment period** of 20 days by default (*Settings*, 1–90
  days); the next level counts from that deadline. An invoice without a due date counts as due 30
  days after its invoice date.
* Each level can have its own **name** in *Settings*, and a further level can be added in the empty
  row.
* Each letter is in the member's language. With *Send by e-mail where an address is known* ticked
  (E-mail module), members with an address get it by e-mail, and the PDF holds only the letters to
  post.
* The list **Sent** on the reminders page keeps the latest batches: a click prints a batch again,
  with the invoices as they stand now (payments since then included). The archived **Original** on
  the invoice shows the letter as it went out.
* Members marked **No reminders** (member page) are skipped.
* Swiss law has no statutory reminder steps. Charge reminder fees only if the statutes or the
  fee regulations provide for them.

![Reminders](screenshots/en/20-reminders.png "'Reminders' lists the overdue invoices with their next level and fee.")

### Bank file import

![Bank file import](screenshots/en/30-bank.png "'Import bank file': upload camt.052/053/054 XML files from any Swiss e-banking and preview matched invoice payments before booking.")

With the **Bank import** module on, the treasurer downloads the account statement (camt.053), the
credit notification (camt.054) or the intraday report (camt.052) as an XML file from any Swiss
e-banking and uploads it under *Bookkeeping → Import bank file*. Before anything is booked, Zäme
shows every line with a proposal:

* **Invoice payment**: recognised by its QR or RF reference, by the invoice number in the text, or
  by amount and name; the page says which. A batch credit with many QR payments becomes one line
  per payment.
* **Expense payment** (with the Expenses module on): money paid out for an approved expense
  claim, recognised by the claim number that the pain.001 payment file gave the bank as its
  reference (or found in the text), or by the amount and the member's IBAN. It is booked as the
  payment of the claim, which is then *paid*. A claim whose payment was already booked by hand is
  pointed out, so the line isn't booked twice. An amount that differs from the approved claim is
  left for you to book by hand.
* **Wage payout** (with the Employment & pay module on): the payout of a booked payslip, recognised
  by the payslip number (`L2026-0001`) that the pain.001 file gave as its reference, or by amount and
  the employee's IBAN. It is booked as the payout, and the payslip is then *paid*.
* **Other booking**: booked to the account you pick, an income or expense account or a balance sheet
  account (a transfer from savings, for example), optionally on a project.
* **Already imported**: skipped. Each bank line is booked only once, also when weekly and monthly
  exports overlap.
* **Not bookable**: for example a foreign currency, or a date in a closed fiscal year.

Notes on a line say what needs a look: a **partial payment** (what stays open), an **overpayment**
(the difference is credited to the member), an invoice that is **already paid** (left unticked:
paid twice, or recorded by hand?) or **cancelled** (book the money as income or pay it back).

For the association's own IBAN from the settings, *Bank* (1020) is selected already. The first time
a file comes from another IBAN, you pick the bank account in the books and can let Zäme remember it.
Tick the lines and book them: all in one commit, and the bank file is stored once as the **voucher**
of all those bookings under `documents/<year>/bank/`, so each booking opens its statement. Invoices
are only matched while the Membership fees module is on. **Cancel** deletes an upload you don't want
to book; an upload that is never confirmed is deleted after a week and never committed. The upload
page lists the latest imported bookings.

### Sending by e-mail

When the server operator has configured SMTP (see `config/zaeme.example.yaml`), Zäme can send:

* **invoices**: *Send open invoices by e-mail* mails each open invoice as a PDF to the member's address,
* **reminders**: tick *Send by e-mail where an address is known* when creating them,
* **invitations** for a new login, with the link to set a password, and the links from
  *Forgot your password?*,
* **circulars** to a selection of members (see below),
* **group messages, meetings and date polls** (see *Groups and meetings*),
* **general assembly** invitations with the calendar file, and cancellations,
* **event** confirmations, waiting-list notes, moving up and cancellations,
* the confirmation to an **applicant** and a notice to the association's address,
* a notice of each new **expense claim** to the treasurers.

Each e-mail is written in the member's language (*Language for letters and e-mails*). The background
worker sends the mails and retries if the mail server is unavailable. The settings page shows the
mail status, failed messages and a **Send test e-mail** button. Which member got which mail (no
message bodies) is recorded in the history. Without SMTP everything works by printing.

### Circulars to a selection of members

![Circulars](screenshots/en/34-circular.png "'Circulars': filter recipients by status, category and group, preview who gets the mail or has no address, and send.")

**Members → E-mail this selection** (board and administrator, with the E-mail module) opens the
circular page with the member list's filter. Pick the recipients by **status** (current members by
default), **membership category** and, with the Groups module, one **group**. Before anything is
sent, the page shows how many members get the e-mail, who matches but has **no e-mail address**
(they need a letter) and who has **unsubscribed**. Then write the subject and text and send. You
can tick several statuses and categories; deceased members are never mailed. The button on the
member list takes over its status and category filter (not a text search).

* Every e-mail ends with a short note, in the member's language, on how to unsubscribe under
  *My data*. Replies go to the association's address.
* Members opt out themselves with *No circulars by e-mail* under *My data*. The same tick keeps
  them out of messages to the automatic groups. The choice, and the circulars they were sent, are part of
  their data export.
* The worker sends the mails like invoices. The history records each circular (author, subject,
  filter and the member numbers of the recipients, not the text) and each delivery, and the page
  lists the circulars sent so far with how many were delivered.

## Online membership application

When the **Online application** module is switched on, anyone can apply at `/apply` (the settings
page shows the full address to put on your website). The form asks for first and last name, street,
postcode, place and e-mail (required), and optionally house number, phone, date of birth and the
language for letters and e-mails; each category is shown with its fee, and there is room for a
message to the board. The consent to the statutes is asked only when a statutes link is set, the
consent to data processing always (with your privacy notice linked when you set one); the time of
each consent is kept with the application. Spam is kept out by a hidden field, a minimum filling
time and a limit per address, with no third-party service.

![Application form](screenshots/en/22-apply.png "The public application form at /apply, with links to the statutes and privacy notice.")

* The application appears as a member with status *Application* (the dashboard counts them). If
  e-mail is set up, the applicant gets a confirmation and the association's address a notice.
* On their page the board **accepts** it with the entry date. The treasurer or an administrator can
  at the same time invoice this year's fee (only when the category has one); a board member without
  the treasurer role accepts without it, and the treasurer invoices later.
* If the e-mail address already belongs to a member, the public form says nothing (it must not
  reveal who is a member), but the application shows a warning and can only be accepted once that
  is cleared up.
* **Rejecting** deletes the applicant's record (they never became a member, so there is nothing to
  keep); the event log notes the rejection with the number only.

![Open application](screenshots/en/23-application.png "An application on the member page: the board accepts it, optionally with the fee invoice, or rejects it.")

## Groups and meetings

Working groups, teams and committees (the choir, the juniors, the summer-party committee) get their
own space under **Groups**. The board creates a group and picks one or more **leaders**; the board
or the leaders choose its members (leaders are always members). Leaders write to their group, plan
its meetings and keep its member list; only the board renames a group, picks its leaders, sets its
list address and deletes it. Members read the messages, answer the meetings and vote in date polls.
Every member sees the groups they belong to; the group page shows the last 50 messages and the 20
most recent past meetings.

![Groups](screenshots/en/24-groups.png "'Groups': the hand-made groups and the automatic groups for all members, the board and each category.")

Besides the hand-made groups there are **automatic groups** that build themselves from the member
list: *all members*, *the board* and one per membership category. Only the board writes to them.
*The board* contains the current members whose login has the role **Board**; a treasurer or
administrator without that role is not in it.
Members who don't want circulars tick *No circulars by e-mail* under *My data*; messages from
their own working groups always reach them.

![A group](screenshots/en/25-group.png "A group seen by its leader: write a message, plan a meeting or a date poll, choose the members.")

* **Messages** are kept in Zäme, so members who joined later can read them too. With the E-mail
  module, the box *Also send to the group by e-mail* (ticked by default) mails a message, a new
  meeting or date poll, a change, the date fixed from a poll and a cancellation to everyone in the
  group with an address except the author, with the author's address as *Reply-To*. Untick it to
  keep the message only in Zäme. The author of a message, or the board, can delete it; deleting a
  group removes its messages and meetings from the app (the git history keeps them).
* A **meeting** has a title, date, start and end time, place and agenda. Members answer *yes*, *no*
  or *maybe*, with a note if they like. **Everyone in the group sees who answered what, with the
  notes**, so write in a note only what the group may read. Anyone in the group can print the
  **attendance list** (*Print attendance list*): name, answer and a signature column, with three
  empty lines for people who come unannounced. Every meeting can be added to a calendar app (`.ics`
  file); invitations, changes and cancellations by e-mail carry the calendar file too.
* A **date poll** offers up to 20 dates. Everybody ticks the dates that suit them, the best date is
  highlighted, and the leader fixes it with one click: the poll becomes a meeting and the group is
  invited.
* A meeting can be a **series**: *weekly*, *every two weeks*, *monthly on the same date* or
  *monthly on the same weekday* (the second Tuesday, the last Friday) until a date you choose, at
  most 104 dates. Dates that don't take place (holidays) go into *Not on*. The group page shows the
  next date, the calendar subscription lists every date, and the downloaded calendar file carries
  the series as a repeat rule. Answers apply to the whole series; for a single changed date plan a
  separate meeting.

![A meeting](screenshots/en/26-meeting.png "A meeting seen by a member: details, add to calendar, my answer, everybody's answers.")

![Date poll](screenshots/en/27-poll.png "A date poll: each member ticks the dates that suit them; the leader fixes the date.")

**Dates** lists the upcoming meetings and open polls of all your groups. There you create a personal
**calendar subscription**: a private link that your phone, Outlook or Thunderbird subscribes to. It
shows the meetings of all your groups (from three months back; date polls once a date is fixed), the
**general assemblies** you were invited to and the **events** you signed up for, in your language,
and stays up to date. The link is shown **only once**, when you create it: copy it or use *Subscribe
in calendar*, and treat it like a password. *Create new link* stops the old one; the link also
stops working when your login is deactivated.

![Dates](screenshots/en/28-dates.png "'Dates': upcoming meetings of all my groups and the personal calendar subscription.")

Groups, messages and meetings are plain YAML files in the data repository (`groups/<key>/`), and
every change is a commit with its author, like everything else in Zäme.

## Events

With the **Events** module on (it needs *Groups*, and is off until an administrator switches it
on) the association announces its events (*Anlässe*): the annual concert, an open rehearsal, a
course, the summer party. **Events** in the menu bar (for the board under *Association*) lists the upcoming events for every member, also
those for members only; whoever manages events also sees the past ones.

![Events](screenshots/en/40-events.png "'Events': upcoming events with free places, and the form for a new event.")

![An event](screenshots/en/41-event.png "An event: sign-ups with CSV export, your own reply, the public sign-up link, and cancelling or deleting the event.")

![Public sign-up](screenshots/en/42-signup.png "The public sign-up page: guests sign up without a login and agree to the privacy notice.")

* An event has a title, date, start and end time, place, description and a number of **places**
  (counted in people; 0 is no limit). With the **waiting list** on, sign-ups beyond the places wait
  and move up first come, first served as soon as someone signs off, signs up fewer people or the event
  gets more places. An optional **sign-up deadline** closes the list earlier than the start.
* Each event is organised by the **association (board)** or by one **group** (*Organised by*); the
  board announces events for the association, the **leaders of a group** for the groups they lead.
  Both see the **sign-up list** (name, e-mail, people, note, status), remove a sign-up and **export
  the list as CSV** (for the caterer or the door).
* The event's page shows the **public sign-up link** to put on the website, a flyer or an e-mail.
* **Cancel event** keeps the event and its list and can mail the cancellation to everyone signed up;
  **Delete event** removes it with all sign-ups (git keeps the history).
* **Members** sign up while logged in (with the number of people and a note), change the number
  or sign off on the event's page. One sign-up is for 1 to 10 people; a member who wants more places
  while others are on the waiting list waits their turn too. Their sign-ups appear in their calendar
  subscription and in their data export.
* A **public** event also has a sign-up page **without login** at `/signup/<event>` (all public
  events: `/signup`): guests give name, e-mail and the number of people and confirm the privacy
  note. It is protected like the online application: a hidden field that only bots fill in, a form
  that must be a few seconds old, and at most 10 sign-ups per address and hour. Members find a link
  there to sign up with their login instead.
* With **e-mail** on, every sign-up gets a confirmation (with the event as calendar file) or the
  note that it is on the waiting list; moving up and a cancellation of the event are mailed too.
  Guests' mails carry a link to **sign off** themselves.
* **Privacy (DSG):** the sign-ups of non-members are **deleted automatically** a number of days
  after the event (*Settings*, default 30). The worker does this; the event keeps only how many
  sign-ups there were, and the event log records the deletion (without names). Members' sign-ups
  stay with the event, like their answers to meetings.

## Address books

With the **Address books** module on (it needs *Groups*), every group has an **address book** to
download as a vCard file (`.vcf`, vCard 4.0): open it on the phone, in Thunderbird or Outlook and
the group's contacts are there. **Address books** in the menu bar (for the board under *Association*) lists the books you may download;
a group's page links its own.

![Address books](screenshots/en/43-address-books.png "'Address books': one vCard address book per group to download, and who may see your own contact details.")

![Calendars and address books](screenshots/en/44-dav.png "'Calendars and address books': the connection to a CalDAV/CardDAV server; the password is stored encrypted and never shown again.")

* **Who sees whom.** The board (everyone who sees the member list) gets every member of a group
  with name, e-mail, phone and address, and one address book of all current members. Other
  members of a group see only those who chose to share, and only what they chose.
* **Your choice, on the page *Address books*** (*Who sees my contact details?*): *only the board*
  (the default), *my groups* (the working groups you are in, and the board) or *all members* (also
  the automatic groups: all members, categories), and which details: e-mail, phone, address. When
  you share, e-mail and phone are ticked by default, the address only if you add it; at least one
  detail must be ticked. Only you can change it; the board cannot. Each change is a commit.
* Address books contain only what they need: never the birth date, notes, IBAN or anything
  financial. A member who leaves disappears from all address books at once.
* The files are generated from the member list and read-only: corrections are made in Zäme, so
  every change keeps its author.
* A group can have a **list address** (the part before the @, for example `festkomitee`), set on
  the group's page by the board. Zäme does not deliver mail to it itself: it is handed to the
  mail server together with the group's members.

**Calendars and address books on a server (CalDAV/CardDAV).** Instead of downloading files, the
address books and the groups' calendars can go to a **CalDAV and CardDAV server** your
association already has or likes: Nextcloud, Radicale, Baïkal, Stalwart, mailbox.org or any other
standard one. Phones (iOS, Android with DAVx⁵) and mail programs (Thunderbird, Outlook with a
plugin) then fetch them from there and stay up to date. An administrator sets it up under
**Administration → Calendars and address books** (also linked from the *Address books* page):

* **Server address** (the server or your account on it, for example
  `https://cloud.example.ch/remote.php/dav`; a separate address for address books only if your
  server has one), **username** and **password**. Use an **app password** that only works for
  Zäme (in Nextcloud: Settings → Security): your main password then never sits in Zäme, and you
  can revoke the access on the server at any time. Only `https://` addresses are accepted.
* The password is **write-only**: the page shows only *set on …*, never the password. Zäme stores
  it encrypted, outside git and the backups, and never writes it into the event log or an error
  message. Saving or removing the connection asks for **your own Zäme password** (and the code
  of your authenticator app, if two-factor login is on). Leave the password field empty to keep the
  stored one (same server and user only). If the server's key changed (after a move), the page asks
  you to enter the password again.
* **Test the connection** runs in the background: Zäme finds your calendars and address books by
  itself (the standard discovery) and lists them. Then choose **per group** an existing
  address book and calendar, **create new**, or *don't sync*; with *create one per group*, every
  group without a choice gets its own. Each collection belongs to one group only (two groups
  in one book would keep overwriting each other). The board's book *All members (board)* has everything;
  a group's book only those members who share their details with the group (above).
* A group's **calendar** has its meetings from one year back (date polls once a date is fixed); the
  calendar of *All members* also has the general assemblies the members were invited to and the
  events.
* **One way only:** Zäme writes and keeps what it writes up to date (shortly after each change,
  and once a day in full). Something changed or deleted on the server is put back on the next
  sync; corrections belong in Zäme. Zäme never touches entries it did not write, and when a
  member leaves, their cards disappear. The page shows per group how many entries were written
  and any error.
* Zäme writes with **one account**. Who may see the collections is set on the server with its
  sharing settings: share *All members (board)* with the board only.
* *Sync switched on* pauses and resumes the sync without removing the connection. **Remove the
  connection**: Zäme stops syncing and forgets the password; what it wrote stays on the server.
  Setting and removing the connection are recorded in the event log (the server's host, never the
  password).
* **Hosted:** if your hosting service provides the server, the connection is already set up and
  shown read-only; you still choose the groups.

**For operators.** The network rules are yours: only the worker connects; https only; servers in
a private network or on the same machine (a Radicale on the LAN) need `dav.allow_private`,
plain http `dav.allow_http`; no redirects to other hosts. Instead of the page,
`ZAEME_DAV__URL`, `ZAEME_DAV__USERNAME`, `ZAEME_DAV__PASSWORD` or the hosting call
`PUT /api/instance/dav` set the connection ([HOSTING.md](HOSTING.md)). `provider.kind: files`
writes the same state (groups, accounts, list addresses, address books, calendars) into a folder
instead, for a script of yours; administrators see the last sync on the *Address books* page and
can start one. Background: [ARCHITECTURE.md](ARCHITECTURE.md).

## General assembly

![General assembly](screenshots/en/35-assembly.png "'General assembly': agenda, attendance, votes and elections under Art. 67 ZGB, and approved minutes archived in git.")

The general assembly is the supreme body of the association (Art. 64 ZGB). With the **General
assembly** module on, the board prepares it under **Association → AGM**:

* **Plan**: title, ordinary or extraordinary, date and time, place and notes for the invitation.
  A new assembly can start with the usual agenda of an ordinary general assembly (minutes, annual
  report, accounts and auditors' report, discharge, budget and fees, elections, motions, any other
  business). Items (up to 40) are *information*, *vote* or *election*, can be moved up and down and
  can carry a text, for example the wording of a motion or of a change to the statutes; each vote
  can have its own majority. Members see an assembly only once they are invited; until then it stays
  with the board.
* **Invite**: *Sample invitation (PDF)* shows the letter first. One click then invites every current
  member (active or resigning: they have a vote), by e-mail to everyone with an address (with the
  E-mail module, the calendar file attached, in each member's language). The invitation is not a
  circular: it also reaches members who ticked *No circulars by e-mail*. Afterwards print *Letters
  for members without e-mail* or *Letters for everyone*, sorted by postcode. Zäme checks the
  **notice period** (20 days unless the settings say otherwise, 0–180) and refuses a late invitation.
  Each invitation, also a repeated one, is kept as its own document, exactly as sent. If the date,
  place or agenda change afterwards, Zäme asks you to invite again.
* **Replies**: members open the assembly, read the agenda and answer *I'm coming* or *Apologies*,
  with a note if they like, until the day of the assembly. The board sees the answers and how many
  are expected. Once invited, members see the next assembly on their **Overview** and in their
  personal **calendar subscription**; a cancellation shows there too.
* **Attendance list**: once invited, *Attendance list for signing (PDF)* prints every member with
  a vote, numbered, with place, answer and an empty **signature column**, and lines for the number
  present and the guests at the end, to lay out at the door.
* **Attendance**: on the day, tick who is present (the answers are filled in) and count the guests
  without voting rights.
* **Decisions**: for each vote or election, enter the yes, no and abstain counts; Zäme refuses more
  votes than voting members present and shows the result the majority rule gives:
  *majority of the members present* (the default, Art. 67 ZGB: more than half of those present must
  say yes, so abstentions count like no), *majority of votes cast* (more yes than no, abstentions
  don't count) or *two thirds* (of the yes and no votes). A different result, for example a casting
  vote, needs a note. Only items that were on the invitation can be decided (Art. 67 para. 3 ZGB); an
  item renamed afterwards counts as new, and after a change of date or time nothing can be recorded
  until the members are invited again. Until the minutes are approved, a decision can be **changed or
  removed**; once decisions are recorded, the date can no longer change.
* **Cancel the assembly** while no decision is recorded; the invited members get the cancellation
  by e-mail if you like. A cancelled assembly stays in the list with its invitations.
* **Minutes**: Zäme prepares a draft with attendance and all decisions; add the chair, the
  minute-taker and the discussion. When approving them, enter the date they were approved (by the
  board or the next assembly, as your statutes say). Once the minutes are **approved**, the assembly
  is closed and can no longer be changed.

Members see the invitations, the agenda, the decisions and the approved minutes (also as PDF);
the minutes draft stays with the board. Invitation and minutes are Markdown files under
`documents/<year>/assembly/`, the assembly itself `assembly/<id>.yaml`, each change a commit.

## Expense claims

![Expense claims](screenshots/en/36-expenses.png "'Expense claims': submitted and approved claims with receipts, ready to export as an ISO 20022 pain.001 payment file.")

With the **Expenses** module on, every member finds **Expenses** in the menu: date, amount,
what it was for and the receipt (a PDF or a phone photo, made small like every receipt). Members
see only their own claims, with their status (*submitted*, *approved*, *paid*, *rejected* with the
reason, *withdrawn*). For the payment, the member enters their **IBAN** under *My data*; Zäme checks it.
As long as a claim is not decided, the member can **withdraw** it (a typo, a receipt that belongs
elsewhere); nothing is booked, the claim keeps its number and stays on file as *withdrawn*.

Every new claim shows on the treasurer's **dashboard** in the card *Open expense claims* (the
claims to check, with links, and the approved ones still to pay). With the E-mail module on, the
treasurers also get a short **e-mail** with a link to the claim (in their own language; when no
treasurer login has an e-mail address, the association's address gets it).

The treasurer opens *Bookkeeping → Expenses* (board and auditors can read along):

* **Approve**: pick the expense account, the booking date and, if there are projects, the
  project. Zäme books *expense to liabilities
  towards the member* (`Liabilities:2000-…:<member number>`), with the receipt as the voucher of
  the booking. Until it is paid, the amount shows as a liability in the balance sheet.
* **Reject** with a reason, which the member sees. Nothing is booked; the receipt stays on file.
* **Payment file**: one click downloads a **pain.001** file (ISO 20022, Swiss Payment Standards)
  with every approved, unpaid claim whose member has an IBAN, debited to the association's
  account (not the QR-IBAN). Upload it in the e-banking and release the payments there; Zäme pays
  nothing by itself. The file asks the bank for one booking per claim, so each payment shows up
  on its own in the statement. You choose the **IBAN to debit** (offered: the association's IBAN and
  those the bank import remembered; a QR-IBAN is refused because it can only receive) and the
  **execution date** (today or later). Approved claims whose member has no IBAN are listed and left
  out of the file. The file needs the association's address and a two-letter country code (CH) in
  *Settings*, and works in CHF or EUR.
* **Book the payments** once the bank has made them: with the Bank import module, simply import
  the statement; Zäme recognises each payment by its claim number (or amount and IBAN) and books
  it. Or by hand: tick the claims, pick the bank account and the date. One booking per claim; the
  claim is then *paid*.

Like invoices, the status comes from the bookings: reversing the payment makes a claim unpaid
again. Reversing the approval cancels it, but only while it is unpaid: for a claim already paid out,
reverse the payment first. A treasurer who approves or pays their own claim may
do so (often one person keeps the books), but for the auditors the claim is marked *self-approved*
or *self-paid* in the list and on the claim. A treasurer can also enter a claim for a member. The
claims are stored as `expenses/<number>.yaml`, the receipts under `documents/<year>/expenses/`.

### Billing work, external people

Under *Expenses* you choose what you bill: **expenses** (money spent, with the receipt) or
**work**: the date, what work, the **hours** and an **hourly rate** (the amount is then hours ×
rate) or an amount directly. Your own bill (PDF or photo) can be attached; without one, Zäme makes
a **work report** PDF from the details, which is the voucher of the booking (Art. 957a OR). The
bill goes the same way as expenses: approve (any expense account, e.g. fees), payment file,
payout. The booking and the transfer say *work* instead of *expenses*.

Whoever bills says whether they are **self-employed** (registered with the AHV). If not, Zäme
shows the treasurer a note before approving: the payment is then a wage. Up to CHF 2,500 a year,
AHV contributions are only settled at the person's request; above that it belongs in payroll
(module *Employment & pay*). The limit does not apply to associations with dance or theatre
productions, orchestras or schools in the arts. Next to the note is what the person has already
billed for work in the same year.

**External people.** Someone who works for the association, lent it money or is otherwise paid by
it without being a member is entered by the board as a member record with the status **External
(not a member)** and gets a login like any member. External people see *My data* (with the IBAN
for payouts) and *Expenses*, and bill expenses and work there. They do not count as members: no
fee invoice, no general assembly (no invitation, agenda or minutes), no documents for members
(only the statutes in force), no circulars (unless the filter *External* is chosen), not in the
automatic groups *All members* and the categories. The member list shows them with the filter
*External* or *All*. The board can add them to other groups, and an external person with the board
role (a board member who is not a member of the association) is in the group *Board*. When the work ends, the board enters the **leaving
date**; the retention period then counts from it as for former members.

## Donations

![Donations](screenshots/en/37-donations.png "'Donations': yearly totals per donor (members and external donors), booking form and PDF donation receipts.")

With the **Donations** module on, *Bookkeeping → Donations* shows the donations of a calendar year
(the tax year) per donor, and every donation one by one.

* **Book a donation**: pick the donor, the date, the amount, the account the money came in on and
  the income account (by default *3100 Donations and patron contributions*), optionally a text and a
  project. Each donation is an ordinary booking marked as a donation; a wrong one is reversed on its
  voucher and then no longer counts.
* **Donors** are members or **external donors**: people or organisations who are not members,
  entered under *Donors* with name and address (`donors/D0001.yaml`). Their details are visible to
  whoever may see the member list (board, treasurer, administrator), not to the auditors and not to
  members; the auditors see the donations with names and amounts and can print the receipts issued (as vouchers, like invoices). Once the retention period of the
  settings has passed since the last donation, an external donor's details can be deleted; the
  bookings keep the name, as the books must.
* **Donation receipt**: one PDF letter per donor and year with every donation, the total, the note
  that they were given without anything in return, and the **tax exemption text** from the
  settings, signed by the person named there. Without that text the letter is only a thank-you:
  donations are tax-deductible only for associations the cantonal tax office has exempted.
* **Issuing**: a receipt goes to the tax office, so its number always stands for the same letter.
  *Issue receipts* gives every donor of the year who has none (or an outdated one) a numbered
  receipt (`2026-D0001`), dated as you choose; a minimum amount leaves out small donors (many
  cantons only allow a deduction from CHF 100 a year). The worker then stores each PDF **once** as
  a voucher under `documents/<year>/donations/`, and printing it again always gives that file.
  Until a receipt is issued, its link gives a **draft**, marked as such and without a number.
  Single donors can be issued from their row or their donor page.
* **Corrections**: a donation reversed or added after issuing makes the receipt **outdated** (it
  still prints as it went out). *Issue again* gives a new number (`2026-D0001-2`) that **replaces**
  the old one; both stay in the list of issued receipts with their state (valid, outdated,
  replaced by …, withdrawn), each with its PDF. If every donation of the year was reversed, issuing
  again **withdraws** the receipt: it is marked as withdrawn (the archived PDF stays as it went
  out), its link no longer offers it, and you tell the donor. The donor page shows such a year as
  *all reversed* with a **Withdraw** button of its own. A receipt left outdated because its
  new total is below the minimum of the run is named in the message, not withdrawn.
* **Batch print**: after issuing, *Open the receipts just issued* gives those in one PDF with a
  cover page, sorted by postcode; *Print all issued receipts* gives every receipt of the year still
  standing and matching the books (issue the outdated ones again first).
* Members who donated find their **own receipts** under *My data* (the issued one, else a draft);
  the member page links to the member's donations. The donations and the receipts issued are part
  of the member's personal data export.

### Supporters

Under *Donations → Supporters* the treasurer sets **levels**: key, label, minimum amount, period in
months (default 12) and optionally a **project**. A donor has a level when they gave at least the
amount in the period; with a project only donations on that project count, for example for a
working group. Zäme works the level out from the donation bookings (a reversed donation does not
count) and shows who has which level and **until when** it holds unless they give again. The level
is also on the donor's page.

Other systems of the association read the same list with an **API token** (scope *read the books*,
module *API tokens*): `GET /api/donations/supporters` gives per donor the name, organisation,
level, counted amount and the last day it holds; the e-mail address only when the token may also
*see the member list* (like the donors' addresses). The website or platform of a working group can then,
for example, give an organisation that donated its *supporter* status and what goes with it. Zäme
itself sends nothing out.

## TWINT

With the module **TWINT**, Zäme shows the association's TWINT codes where people pay and books what
comes in through them. Zäme does not make TWINT codes itself: TWINT has no public interface for it.
The association makes the **QR code (sticker)** or **payment link** for free in the TWINT portal
or with TWINT's offer for clubs (it pays a fee per payment, about 1.3%), best **one per purpose**:
a cake sale, the summer party, donations, a working group.

* **Enter a code** (*Bookkeeping → TWINT*): name, payment link (Zäme draws the QR code from it) or
  TWINT's picture or PDF, optionally a **group** or an **event**, the **income account** (suggested:
  event income for an event, else donations) and a **project**. The treasurer sets account and
  project.
* **Groups and events**: a group's leaders and whoever organises an event add a code on its page
  themselves (without choosing account and project). The group's members see it there; an event
  shows it to every login and, when public, on the public sign-up page.
* **Poster**: *To print (PDF)* gives an A4 page with the association's name, the code's name and a
  large QR code for the stall or the till. On a phone, *Pay with TWINT* opens the app directly.
* **Book a payout** (*TWINT payouts*): TWINT pays out one sum weekly (or daily), fees already taken
  off; the split is in the statement in the TWINT portal. The treasurer enters per code the **gross
  amount** and the **fee** and uploads the statement as the voucher. Zäme books per code *1090 TWINT
  (clearing account) and 6900 financial expenses to the income account*, with the code's project;
  the clearing account is opened the first time. The **bank import** suggests the same clearing
  account for TWINT's credit; it is then back at zero (*Not at the bank yet* shows the rest).
* A code no longer used is **archived**, not deleted: its bookings refer to it. The codes are stored
  as `twint/<number>.yaml`, their pictures under `twint/images/`, the statements under
  `documents/<year>/twint/`.

## Employment and pay

![Employment & pay](screenshots/en/45-employment.png "'Employment & pay': employments, open drafts and payouts, and the deadlines for the wage declaration and salary certificates.")

![A payslip](screenshots/en/46-payslip.png "A payslip: gross wage, AHV/IV/EO and ALV deductions, net wage, the association's contributions, and correcting a paid payslip.")

![The pay year](screenshots/en/47-employment-year.png "The year: figures per person for the wage declaration to the compensation office (PDF, CSV) and the salary certificates.")

Many associations pay a few people a little money: the conductor, a trainer, the person who cleans
the club house. With the **Employment & pay** module on (it is off until an administrator switches
it on, also in older data directories), the treasurer keeps their pay in Zäme, with the Swiss rules
that go wrong most often in spreadsheets. Menu **Finances → Pay** (treasurer, auditors, administrator; the rest
of the board sees only the bookings in the journal, with name and total):

* **The pages**: *Pay* has four tabs: **Employments** (the list, *Add employment*), **Pay run and
  payout**, **Year, wage declaration, salary certificates** and **Settings and rates**. The overview
  also shows the open drafts, the payslips booked but not paid yet (with their total) and the
  **deadlines**: the wage declaration to the compensation office by 30 January, the salary
  certificates to the employees by 31 January. A new employer registers with a compensation office
  within 30 days of the first employment.
* **Is this a job?** Before a new employment, three questions: only real costs or flat expenses
  within the usual limits are expenses (an expense claim or an ordinary booking); a self-employed
  musician booked for one concert sends an invoice; anything else paid for the work is AHV wage,
  also when it is called an allowance or a fee.
* **Settings and rates → The association as employer** (treasurer, administrator): the kind of
  association (**culture**, **sport** or other: it decides the small-wage and sport UVG rules), the
  procedure (**ordinary** or **simplified**), the compensation office and your member number there,
  the canton, the family compensation fund, the accident insurer and policy, the pension fund (empty:
  nobody in the BVG), who signs the salary certificate (field I), the expense regulation (field 15),
  the **wage account** (default 5000) and whether **the association pays the NBU premium** (otherwise
  it is deducted from the wage).
* **Rates per year** (`employment/rates/<year>.yaml`, on the same page) start from the shipped
  defaults, each with its source (Merkblatt 2.01, 2.04, 2.07, the Federal Council's amounts for
  2027); the treasurer enters what the compensation office and the accident insurer set (FAK,
  administration costs, BU, NBU). For a year without defaults last year's values are taken, with a
  warning to check them. *Restore defaults* takes back the shipped values but keeps those of the
  office and the insurer. A booked payslip keeps the rates it used.
* **Employments** of members or of external persons (`employment/people/P0001.yaml`, with name,
  address, birthdate and IBAN): function, start and end, pay per month, per hour (with an optional
  holiday supplement shown on its own line), per event or as a yearly allowance, hours per week,
  AHV number, the IBAN for the wage (taken from the person when left empty), BVG amounts from the
  pension fund, a project. Further fields: the **expected hours or events per year** (with the rate
  they give the expected yearly wage, which decides the small-wage and BVG rules), the day the
  **reference age** is reached when it is not the 65th birthday (women of the transition years under
  AHV 21), *waives the allowance past reference age*, *subject to withholding tax (ordinary
  procedure)*, the salary certificate boxes **F** (free transport) and **G** (canteen), **informed in
  writing on** (Art. 330b CO) and an internal note. The AHV number and the wage IBAN are in the
  employment, not in the member file the board reads; the person of an employment never changes.
  When function, pay, hours or start and end change, Zäme reminds you to give the person the new
  terms in writing and enter the date. **Hours and events** are entered per employment and day.
* **Pay run** (*Pay run and payout*): pick the month and the payment date (empty: the last day of
  the month); *Create drafts* makes one draft per running employment: the monthly wage, the hours or
  events of the month, a yearly allowance in December or in the month the employment ends. An
  employment that already has a payslip for that month, or no hours or events, is skipped and named.
  A single payslip is made on the employment's page (*Create a payslip*). Each draft shows its
  computation and its warnings and can be changed line by line (period, payment date, wage, holiday
  pay, board fees, irregular payments, other payments, expenses, withholding tax), then *Save and
  recompute*; *PDF (draft)* shows it, *Discard* throws it away. Book drafts one by one (*Save and
  book*) or together (*Book selected*; a draft that may not be booked is not ticked). A payslip gets
  the next number (`L2026-0001`) only when it is booked, so the numbers have no gaps. The period may
  lie in the year before (December paid in January): the payslip counts for the year it is paid,
  with a note to check with the compensation office.
* **The computation** follows the rules for associations, every amount rounded to 5 Rappen:
  AHV/IV/EO and ALV (ALV up to its ceiling), from 1 January after the 17th birthday; from the month
  after the reference age (the 65th birthday, or the date entered in the employment) no ALV and the
  allowance of CHF 1'400 a month counted year to date (unless waived); **small wages** of up to
  CHF 2'500 a year without contributions, unless the employee asks for them or more is expected,
  and the payslip that takes the year above it makes the whole year liable and catches up the
  earlier contributions (a box on the draft lets **the association carry the person's share of the
  catch-up**); never for **culture** associations (choirs, orchestras, theatre, dance, museums):
  there contributions are due from the first franc; NBU from 8 hours a week; FAK, administration
  costs and BU from the employer; BVG as fixed amounts; 5% withholding tax in the **simplified
  procedure**. On a small wage no UVG premiums are charged; the person is insured all the same.
* **Contributions on a small wage**: the employee's request is recorded on the employment page with
  its date (an informal request is enough); contributions are charged from that day on, not back,
  and the record cannot be undone.
* **Warnings** on each draft and payslip (and in the pay run's list of drafts): the year passed
  CHF 2'500, the BVG threshold, the simplified-procedure limits, the sport UVG limit, a possible family
  allowance claim, ordinary withholding tax, no IBAN for the payout, a **negative payout** (the person
  owes the association the amount: book the repayment as a payment), a period in the year before,
  hints for people under 18, past reference age and in culture associations, the Art. 330b CO
  information not given within a month. The overview and the dashboard show the general ones: no
  accident insurer, culture association, rates missing (counted as 0) or copied from last year, a
  birthdate or AHV number missing. A missing **birthdate blocks** booking: the age rules need it.
* **Bookings**: one booking per payslip (*wage, social insurance expense / social insurance,
  accident insurance, pension fund, withholding tax and what is owed to the person*,
  `Liabilities:2000-…:<person>`); the accounts 5700, 5800, 2270, 2271, 2272 and 2279 are opened on
  first use. The bookings carry no document, so the journal never shows the breakdown. When you pay a
  bill of the compensation office (AHV/IV/EO, ALV, FAK), the accident insurer, the pension fund or the
  withholding tax, book it under *Pay run and payout → Bill of the compensation office or insurer
  paid* (amount, money account, date and a text such as *Advance invoice Q1*); it lowers the matching
  liability.
* **Payout** as for expense claims: a **pain.001** file with every booked, unpaid payslip (the payslip
  number is the end-to-end reference); payslips without an IBAN are listed apart and left out, and
  the execution date can't lie in the past. The **bank import** recognises the payouts by that number
  or by amount and IBAN; or book them by hand, also one by one on the payslip's page (*Book the
  payout*).
* **Corrections**: a booked payslip is never edited. Not paid yet: *Correct* reverses its booking
  and opens a new draft. Already paid: a correction payslip with the old lines negated and the right
  ones; the difference is paid out (a paid payslip's booking can't be reversed in the journal until
  its payout is reversed). A correction gives back contributions on the amount it takes away (AHV,
  ALV and UVG only down to what the year still owes, the ceilings included) and books no BVG again:
  the fund's monthly amounts were booked with the payslip. A year back at or below CHF 2'500 after
  contributions stays liable, with a warning that the compensation office decides.
* **Payslip PDF** in the person's language (the written statement of Art. 323b CO), archived once
  by the worker under `documents/<year>/employment/` as the voucher.
* **The year**: a summary per person, the **AHV wage declaration** (PDF and CSV, in the order the
  compensation offices ask for; small wages listed apart) with *mark as submitted*, and the figures
  of every **salary certificate** (Form 11) in the official field order, to copy onto the form or
  into the ESTV's fillable certificate. The figures also come as a PDF per employment and year (in
  the person's language, also from the employment page). A person with several employments gets one
  sheet each, marked *one of n salary certificates*; the expense regulation goes into field 15; in
  the cantons BS, BE, FR, JU, NE, SO, VD and VS the sheet reminds you that the canton wants a copy.
  The sheet is not the certificate itself.
* **Employees with a login** find their payslips and certificate figures under *My data* and the
  newest payslip on the dashboard (*My pay*). The treasurer, auditors and the administrator see a
  **Pay** card there with the main warnings, the drafts and the wages not paid yet. External persons
  have no login; they get paper or the PDF.
* **Privacy and retention**: no API token reads payroll. The member's export (Art. 25 DSG) has their
  employments, payslips and entries, also while the module is off. An external person's data is a
  JSON file the treasurer can only fetch from the address `/api/employment/people/P0001/export`; the
  app has no button for it, and an external person's details can't be changed or deleted in
  the app. Payroll data is kept until 31 December of the tenth year after the last payslip
  (Art. 958f OR): until then, and while an employment is still running, the person can't be deleted.
  The bookings stay in any case. Anyone allowed *Data & backup* downloads the whole data directory,
  payroll included.

Not in the module: ELM/Swissdec transmission, ordinary withholding tax by cantonal rates (only a
manual line with a warning), BVG computation, sick pay and family allowance payouts, the official
Form 11 layout. Beyond a few employees, a payroll program or a fiduciary is the better choice.

## Documents

With the **Documents** module on, the association keeps its statutes, regulations, minutes, annual
reports and other documents in one place (*Documents* in the menu bar, for the board under *Association*). Each document has a number
(`DOK0001`), a title, a kind (statutes, regulations, minutes, annual report, other), a date (adopted,
the meeting) and a visibility: **board only** or **all members**.

![Documents](screenshots/en/39-documents.png "'Documents': statutes, regulations and minutes with their versions, for the board or for all members.")

* **Uploading**: the board files a document with its first file and an optional note such as
  *adopted by the general assembly*. Accepted are PDF, ODT/ODS/ODP, DOCX/XLSX/PPTX, DOC/XLS, TXT,
  Markdown, PNG and JPG, up to 15 MB. PDFs, pictures and TXT files open in the browser, the others
  are downloaded.
* The list can be searched by title or file name and filtered by kind and by archived or not. The
  board can change a document's title, kind, date and **visibility** later on its page (for example
  to show approved minutes to all members).
* **New versions** keep the old ones: on the document's page, *Upload a new version* (with a new
  date, for revised statutes). Every version stays listed with its date, file, who uploaded it and
  when, and can still be opened; each upload is also a commit in the data repository (the board sees
  them as the change history on the page).
* **Members** see the documents shown to all members, with their earlier versions. Board documents
  are only seen by the board and administrators (the permission *File association documents and
  read the board's*); to everyone else they don't exist.
* **Archiving** instead of deleting: a regulation that no longer applies is archived. It keeps its
  versions and history and can be taken back; until then it gets no new version.
* **Statutes in force**: the newest statutes for all members that are not archived. Under
  **Settings → Statutes & law** the statutes link can point to them instead of a web address; the
  public online application form then links to them too, and an application keeps the link to the
  version the applicant confirmed. While the settings link them, their address works without a
  login, so it can also be linked from the association's website.
* Files are part of the data repository, so of every backup and `git clone`.
* **General assemblies**: with the General assembly module on, the page also lists every
  invitation as it was sent and the minutes (kept under `documents/<year>/assembly/`), read-only:
  members see the invitations and the approved minutes, the board also minutes still in draft.
  They are changed on the assembly's page.
* The documents for all members are also on **My data**, and the newest ones on the dashboard.

## API tokens

With the **API tokens** module on (off by default), another program can read data from Zäme
without a password: a spreadsheet that pulls the member list, a script that exports the journal,
the association's website showing the number of members. Board members, treasurers and
administrators find **API tokens** under **Administration**.

![API tokens](screenshots/en/48-tokens.png "'API tokens': read-only access for another program, limited to the chosen areas and an expiry date.")

* **Creating**: a name (*member list for the website*), what the token may read (*See the member
  list*, *Read bookkeeping and reports*: only read permissions your own login has) and an expiry
  date (90 days suggested, at most 366). The token is shown **once**, with an example request;
  Zäme keeps only a fingerprint (SHA-256 hash) of it, in `.zaeme/tokens.json` on the server, never
  in git or a backup.
* **Using**: the program sends `Authorization: Bearer <token>` with each request, e.g.
  `curl -H "Authorization: Bearer zaeme_…" https://verein.example.ch/api/members`. A token answers
  **GET requests only**, and only on the pages of its permissions (member list and CSV export,
  journal, reports, invoices list …). With *Read bookkeeping and reports* it also reads an
  invoice and its PDF; with *See the member list* the documents for all members, the general
  assemblies the members see and the groups of the login that created it. A token never has the
  board's managing rights there: no board documents, no assembly still being planned, no group
  the login is not in. Any change (POST, PUT, DELETE) with a token is refused (`403`), as are your
  own data, the dashboard and the personal data export.
* **Never more than the login**: a token reads with the permissions of its scope that the login
  that created it *still* has. It **ends for good** (`401`, *ended* in the list) when that login's
  password changes (also with a reset link), when two-factor login is switched on, off or reset,
  or when the login loses the role that may create tokens. A deactivated or deleted login's tokens
  answer `401` too (*Login inactive* in the list), as do expired and revoked ones. A program that
  keeps sending wrong tokens is blocked for 15 minutes (`429`). Expired and ended tokens stay listed until revoked, but no
  longer count toward the limit of 20 tokens per login.
* **The list** shows each token with what it may read, its expiry date and when it was **last
  used**. *Revoke* ends it at once. Administrators see and revoke the tokens of all logins (for
  example when someone leaves the board).
* **Audit trail**: creating and revoking are events in the association's log (`token-created`,
  `token-revoked`, with the token's number and name, never the token) and commits in the data
  repository. The personal data export lists your tokens with their last use.
* Switching the module off stops all tokens at once; they work again when it is switched on.
  After restoring a backup on another server the tokens are gone and have to be created again.

## Annual accounts and year-end closing

![Annual accounts](screenshots/en/13-annual-accounts.png "Annual accounts: income statement and balance sheet, each with prior-year figures, plus signature lines for the treasurer and auditor.")

**Annual accounts** shows, for any fiscal year:

* the **income statement** with prior-year comparison,
* the **balance sheet** with prior-year comparison and the result for the year,
* the **result per project**, once there are projects (see [Projects](#projects-cost-centres)),
* signature lines for the treasurer and auditor.

Use **Print / PDF** for the auditors and the general assembly. For a year still in progress,
the report is marked *provisional*.

### Budget

![Budget](screenshots/en/29-budget.png "'Budget': planned income and expenses per account next to last year's budget and actuals.")

With the **Budget** module on, *Bookkeeping → Budget* (also linked from the annual accounts) shows
one fiscal year's budget per income and expense account, next to last year's budget and last
year's actual figures. The treasurer enters the amounts (positive numbers, expenses too; empty
fields count as 0) and saves; the totals and the planned result are worked out on saving. The year
picker also offers the coming year, so the budget can be prepared for the general assembly.

* **Copy last year's budget**: for a year without a budget, one click takes over last year's
  amounts as a starting point (accounts closed since are left out). Adjust and save.
* In the **annual accounts**, the income statement then gets two more columns: *Budget* and
  *Variance* (actual minus budget). Less income or more expense than planned is shown in red. For
  a year still in progress, the budget still is the one for the whole year.
* The budget is a plan, not a booking: it is stored as `budget/<year>.yaml` (account: amount) in
  the data repository, one commit per change, and the ledger stays untouched. The budget of a
  closed fiscal year can no longer be changed. Board and auditors can read it, the treasurer edits it.

![Year-end closing](screenshots/en/14-year-close.png "Year-end closing checks the books before locking the period.")

**Year-end closing** first checks that:

* the books contain no errors,
* the fiscal year is over,
* the balance sheet balances,
* the git data passes its integrity check.

Open invoices are only flagged as a note, because they stay in the balance sheet as receivables.
After the treasurer confirms by typing the year:

* entries dated in the closed year are refused from then on (corrections go into the next year),
* a git tag `abschluss-<year>` permanently marks the state of the closed books. Any later change
  to them can be detected (GeBüV Art. 3). For a fiscal year that doesn't follow the calendar year,
  the tag is named after both years, e.g. `abschluss-2025-26`; it also records the year's result.

Years are closed **one at a time, oldest first**: the page always offers the first year that isn't
closed yet and says up to which date the books are closed. No closing entries are needed: the
balance sheet carries the result forward on its own, as *Prior years' results* and *Result
<year>* under the association's capital. An opening balance is only booked once, when you start
with Zäme (a *Transfer* against *Association capital*).

## Modules

![Modules](screenshots/en/31-modules.png "'Modules': toggle optional modules per association; switching off hides a module without deleting any data.")

Members and bookkeeping are always there. Everything else is a **module** that an administrator
switches on under **Administration → Modules** when the association needs it, so a small club sees only what it uses:

| Module | What it adds | Needs |
|---|---|---|
| Membership fees | fee invoices with QR-bill, PDF letters, payments | – |
| Reminders | reminder levels, fees and letters | Membership fees |
| Bank import | camt bank files, matching to invoices, expense claim and payslip payouts; a line is booked only once, also from overlapping exports | – |
| E-mail | invoices, reminders, login invitations, group messages, assembly invitations, event confirmations and circulars by e-mail | SMTP on the server |
| Online application | the public form at `/apply` | – |
| Groups & dates | groups, messages, meetings, date polls, calendar feed | – |
| Budget | budget per fiscal year, budget and variance in the annual accounts | – |
| Expenses | claims with receipt, approval and booking, pain.001 payment file | – |
| General assembly | agenda, invitation within the notice period, attendance, votes and elections, minutes | – |
| Households | members linked into households, one fee invoice per household to its contact, family category fee | Membership fees |
| Donations | donations per donor (members and external donors), yearly donation receipt as PDF, batch print | – |
| TWINT | TWINT codes from the TWINT portal per group, event or purpose, the QR code on the page and as a poster, payouts booked per code with fee and project (also off in data directories from before modules) | – |
| Employment & pay | employments, hours and events, payslips with AHV/IV/EO, ALV, UVG, FAK and the small-wage rules, bookings, pain.001 payouts and bank matching, wage declaration, salary certificate figures (off also in data directories from before modules) | – |
| Inventory | items with serial number, value and location, lending to members with a history | – |
| Documents | statutes, regulations, minutes with versions, for the board or all members; link to the statutes in force | – |
| Address books | vCard address book per group, each member's visibility, list addresses, address books and calendars on a CalDAV/CardDAV server | Groups & dates |
| API tokens | read-only tokens for other programs, with scope, expiry, last use and revocation (off also in data directories from before modules) | – |
| Events | events with sign-up also without login, places, waiting list, CSV list, confirmation by e-mail, guests' data deleted after the event (off also in data directories from before modules) | Groups & dates |
| Login with OpenID Connect | sign-in with the account of a login service (Keycloak, Authentik, Nextcloud, Microsoft, Google, a hosting service), linked to the Zäme login; set up by the board, the operator or a hosting service (off also in data directories from before modules) | – |

* **Switching off deletes nothing.** The data stays in the data repository and is back as soon as
  the module is switched on again. Bookings a module made (invoices, payments, reminder fees) stay
  in the journal and the annual accounts.
* A switched-off module disappears completely: menu entries, dashboard cards, settings, its pages
  and public links (`/apply`, `/signup`, calendar feed). Queued e-mails are not sent any more.
* The **personal data export** of a member still contains everything stored about them, also data
  of switched-off modules.
* A module that needs another one can only be switched on together with it; Zäme explains instead
  of switching anything silently.
* **Login with OpenID Connect** can't be switched off here when the operator or the hosting service
  set it up: some people may then have no password at all. An administrator can switch it off only
  when it was set up on the page *Login with OpenID Connect*.
* Every change is a commit, like any other settings change. A new association starts with
  membership fees only (`zaeme init --modules invoices,groups` to choose others).
* The in-app **Help** page follows the modules too: next to the basics it has a short card for
  each module that is on (groups, budget, circulars, expenses, general assembly, households,
  inventory, documents, donations, employment and pay, address books, API tokens, events, login
  with OpenID Connect), for projects (for those who see the books) and for two-factor login.
  *Help → About Zäme* shows the version and links the source code of this instance, as the AGPL
  licence requires, and lists the extensions with their source.

### Extensions

A module that only your association needs (a tournament draw, a cantonal reporting form) can be
written outside Zäme as a Python package: an **extension**. Whoever runs Zäme installs it and
allows it; then it appears on the **Modules** page like the others, marked *Extension*, with the
package, its version, a link to its source code and the permissions it adds, and stays off until
you switch it on. Extensions see all of the association's data, so switch one on only if you trust
where it comes from. An extension that doesn't fit this version of Zäme or breaks a rule is shown
with the reason and can't be switched on; everything else keeps working. Its data, its settings
and your choice stay when it is uninstalled and are back when it is installed again.

Once it is on, an extension can add menu entries, dashboard cards, a help card, sections on *My
data* and the member page, and a card in *Settings*. Its server-side settings are part of the
instance configuration (`ZAEME_MODULES__<KEY>__…`), set by whoever runs Zäme. If an extension that
stored data is uninstalled or can't be loaded, a member's data export is still delivered, with a
note naming the module whose data is missing, and members it holds data about can't be deleted
until it is back, so no one is half deleted. For developers: [MODULES-AUTHORS.md](MODULES-AUTHORS.md).

## Settings

![Settings](screenshots/en/16-settings.png "Association details, IBAN for QR-bills, statutory options, and membership categories with their fees.")

Only administrators change the settings (**Administration → Settings**); every save is one commit to
`settings.yaml`.

* Name, address and **e-mail address** of the association, and the **IBAN or QR-IBAN** used on
  QR-bills. The **country** is a two-letter code (CH, DE, FR …), as the QR-bill and the payment file
  require. E-mails are sent from the association's address unless the server configuration names
  another sender, in which case replies still go to it; it also gets the notices of new
  applications, and of expense claims when no treasurer has an address. If something is missing for
  QR-bills (IBAN, address, a currency other than CHF/EUR), a warning at the top of the page says what.
* The **default language** for the sign-in page and new visitors.
* **Fiscal year start month**, for associations whose year doesn't follow the calendar year.
* **Resignation notice** (0–6 months, see Art. 70 ZGB) and **retention period** for former
  members' data.
* Whether the association is **registered in the commercial register**.
* **Membership categories** and their annual fees, for example active, passive, junior, honorary
  (with Households: *per household*).
* **Custom member fields** (see *Managing members*).
* **Reminder levels** (with the Reminders module): name, days and fee per level, and the new
  payment period after a reminder.
* **Notice period and majority** of the general assembly (with the General assembly module), as
  your statutes say.
* The **tax exemption text** and the **signature** of the donation receipts (with the Donations
  module).
* After how many **days** the sign-ups of non-members are deleted after an event (with the Events
  module, default 30).
* The **address window** of your envelopes (right or left) for PDF letters.
* Links to the **statutes** and the **privacy notice** (shown on the online application form). With
  the Documents module the statutes link can be the statutes in force under *Documents*. With the
  Online application module, the page shows the address of the public form.
* **E-mail sending** (with the E-mail module): the server and sender, how many e-mails are waiting,
  the latest failures with their error, the most recently sent ones, and *Send test e-mail*. SMTP
  itself is part of the server configuration. In test mode (set by the operator) Zäme only writes
  each message as a file on the server; the status says so.
* Extensions that have settings add their own card at the bottom of the page.

Settings that have their own page: *Logins & roles*, *Modules*, *Login with OpenID Connect*,
*Calendars and address books* (administrators) and, for the treasurer, *Pay → Settings and rates*.

## Data, backup and sharing

![Data and backup](screenshots/en/17-data-backup.png "'Data & backup': one-click full backup, integrity check, private git remote and the complete change log.")

All data lives in one directory of plain text files, which is also a git repository:

```
settings.yaml               settings of the association: projects, module choice, reminder levels,
                            git remote and each module's own settings (e.g. employment:)
members/M0001.yaml          one file per member (with the custom fields)
access/users.yaml           logins (password hashes only) and roles
ledger/main.beancount       bookkeeping (beancount)
ledger/accounts.beancount   chart of accounts
ledger/years/2026.beancount entries of the year (the project as tag #projekt-<key>)
documents/2026/…            receipts; invoices/ and reminders/: letters as sent; bank/: imported
                            bank files; expenses/: receipts of expense claims; donations/: donation
                            receipts as issued; employment/: payslips; assembly/: invitations, minutes
groups/<key>/               a group with its messages and meetings (Groups module)
events/<id>/event.yaml      an event; its sign-ups in signups.yaml (Events module)
budget/2026.yaml            budget of the fiscal year (Budget module)
expenses/S2026-0001.yaml    an expense claim (Expenses module)
assembly/A2027-01.yaml      a general assembly (General assembly module)
households/H0001.yaml       a household with contact person and membership history (Households module)
donors/D0001.yaml           an external donor with name and address (Donations module)
inventory/I0001.yaml        an item with its loans (Inventory module)
documents/association/DOK0001/  an association document: document.yaml and its versions v1.pdf,
                            v2.odt … (Documents module)
employment/E0001.yaml       an employment; people/ external employees, entries/<year>/ hours and
                            events, payslips/<year>/, rates/<year>.yaml (Employment & pay module)
log/2026.jsonl              event log: reminders, e-mails, circulars, applications, donation
                            receipts, API tokens, two-factor and OpenID Connect on/off, the calendar
                            server connection, deleted event sign-ups, payroll steps (member numbers
                            only, one JSON line per event)
```

* **Every change is a commit.** Its author is the signed-in person (name and e-mail from their
  member record), and the message ends with their login, e.g. `Einstellungen geändert [anna]`.
  Changes nobody signed in for are committed under the name *Zäme* and marked `[system]`: the
  worker's work, public forms such as the online application or an event sign-up, and resignations
  taking effect. A file edited by hand on the server is committed on its own as *Manuelle Änderungen
  übernommen* (manual changes taken over) before the next save in the app, so it is never lost or
  credited to someone else. Commit messages stay in German whatever the interface language, because
  they are the audit trail.
* **Who may do what:** treasurers and administrators open *Data & backup*: download the backup,
  check integrity, push and pull. Only an administrator enters or changes the remote.
* **Backup:** "Download full backup" downloads one file with the full history.
  Restore it with `git clone zaeme-backup-….bundle`. A plain copy of the directory, or
  `git clone`, works too.
* **Sharing:** enter a **private** git remote, for example on GitHub, GitLab or Gitea. Changes
  can be pushed automatically after every save, and pushed or pulled by hand. The address starts
  with `git@`, `ssh://` or `https://` (or is a folder on the server); Zäme refuses an address with a
  password or token in it, because `settings.yaml` is committed and pushed: use an SSH deploy key of
  the server or a git credential helper instead. **Pull** only takes changes that follow on from
  yours (fast-forward); if both sides changed, git's message is shown and nothing is merged. Push
  also sends the closing tags. If an automatic push fails (remote not reachable, key revoked), the
  page shows the error in red, and the worker tries again every 15 minutes until it works.
* **Integrity check:** runs `git fsck`, validates the books and reports changes in the directory
  that are not committed yet. Use it regularly, as GeBüV Art. 10 asks for storage media to be
  checked.
* The page also lists the **closings** (git tags such as `abschluss-2026`), the **change history**
  (the newest 40 changes, with author and time) and, when something is waiting or has failed, the
  **background tasks** with their attempt number and error.
* **Open format:** the books can be opened with other beancount tools such as Fava or
  `bean-query`. Members, settings and the modules' records are plain YAML files.
* **Editing by hand:** the YAML files can be opened in any text editor. A comment (`# …`) written
  into a file stays when the app saves it later; a typo is reported with the file and the line
  instead of breaking a page. Put a text that looks like a number, a date or yes/no in quotes
  (`postcode: '0123'`); the app does the same when it writes. Directories of older versions
  (JSON files) are converted once, in one commit, at the next start.
* **Described interface:** every answer of the app's JSON interface has a fixed, documented shape
  (OpenAPI, amounts always as text such as "12.50"). The web app is checked against it before each
  release, so an update cannot leave a page with empty fields.
* **One click, one change:** while a save is running its button is greyed out, and a double click
  never books a payment, imports a bank file or sends a circular twice.
* **Kept on the server only, never committed:** `.zaeme/` holds the session key, the two-factor
  secrets, the fingerprints of the API tokens, the calendar subscription links, the CalDAV/CardDAV
  connection and the OpenID Connect client with the account links (passwords encrypted), the queue
  of background tasks and uploads waiting for confirmation. None of this is in the backup file or on
  the git remote. **After a restore from a backup file or a remote alone**, everyone sets up
  two-factor login again, API tokens and calendar subscriptions are created anew, and the calendar
  server and the OpenID Connect login (if used) are connected again; members, books and documents are
  complete. To keep everything, the operator snapshots the whole data directory (or the Docker
  volume).

> The data contains personal data. Store it only in **private** repositories and give access
> only to the board.
{: .warn }

### What runs in the background

A second program, the **worker**, runs next to the app and does everything that is slow or must be
retried. Nobody has to start it by hand: Docker starts it together with the app.

* It sends e-mails (invoices, reminders, circulars, invitations, password links), archives invoice,
  reminder, donation-receipt and payslip PDFs as vouchers, pushes to the git remote, tests and syncs
  the calendar/address book server, and deletes the sign-ups of non-members after events.
* **Once an hour** it tidies up: resignations whose date has passed take effect (status
  *Resigned*), uploaded bank files nobody confirmed are deleted after a week, finished task records
  after 30 days.
* A task that fails (mail server down, remote not reachable) is retried up to six times, at growing
  intervals from 30 seconds up to one hour. Failed tasks are listed with their error under *Data &
  backup*.
* If a module is switched off, its waiting tasks are dropped (queued e-mails are not sent). A task
  of an extension that is not installed at the moment waits until it is back.

### Command line (for whoever runs the server)

Most work happens in the app. On the server, `zaeme` also has these commands (`zaeme --help`
lists them):

* `zaeme init <dir> --name "…" --lang fr --modules invoices,groups`: a new association with its
  first administrator; categories and chart of accounts come in the chosen language (modules:
  a list, `all` or `none`; default: membership fees only). Without a password it prints an
  invitation link.
* `zaeme reset-password <dir> <login>`: a new reset link, for example when the only administrator
  forgot the password and e-mail is not set up. `zaeme adduser <dir> M0001 anna --roles admin,board`
  creates a login with an invitation link.
* `zaeme check <dir>`: the integrity check (books, git, uncommitted changes).
* `zaeme import-members <dir> members.csv`: bulk import (see *Managing members*).
* `zaeme archive-invoices <dir>`: archives the PDFs of older invoices and reminders (`--dry-run`
  lists them first).
* `zaeme migrate <dir>`: converts the JSON files of an older data directory to YAML in one commit
  (otherwise this happens at the next start; `--dry-run` lists them).
* `zaeme modules list`: every module with its state (built in, extension, broken, not allowed).
* `zaeme demo <dir> --lang en`: the demo association; `zaeme serve <dir>` starts the server.
  `zaeme-worker <dir> --once` runs due background tasks once.

## Running Zäme

Each association has its own Zäme: its own data, logins and server process. Nothing is shared with
other associations.

* **Self-hosted with Docker:** `docker compose up -d` starts three small containers (the web app,
  the server and the background worker) sharing one data volume. With `ZAEME_DOMAIN` set, the web
  server gets an HTTPS certificate by itself; behind your own proxy, set `ZAEME_BASE_URL` to the
  public address. On the first start, `ZAEME_SEED__NAME`, `__FIRST_NAME` and `__LAST_NAME` create
  the association, and the first administrator's invitation link is in the server's log. E-mail is
  set up with `ZAEME_SMTP__*`.
* **With a hosting service:** the service creates the association and sends the first administrator
  an invitation link (valid 14 days, single use); it never learns the password. It can choose the
  first modules and provide the calendar/address book server and the OpenID Connect login, which are
  then shown read-only. Details: [HOSTING.md](HOSTING.md).
* *Help → About Zäme* shows the version and, if the operator changed Zäme, where the source code of
  this instance is (AGPL-3.0, `ZAEME_SOURCE_URL`), plus the source of every extension.

## Legal background in brief

| Topic | Rule | In Zäme |
|---|---|---|
| Who keeps the books | The board, applying the bookkeeping rules of the OR (Art. 69a ZGB) | Treasurer role |
| Scope | Associations not obliged to register: income, expenses and assets only (Art. 957 para. 2 OR) | Simple income/expense entry, double-entry underneath |
| Principles | Complete, truthful, every entry backed by a receipt, verifiable (Art. 957a OR) | Numbered vouchers, attached receipts, reversals instead of deletions |
| Retention | Books and receipts kept 10 years (Art. 958f OR), electronic records tamper-evident (GeBüV) | git history, closing tags, integrity check |
| Audit | Formal audit only above 2 of: CHF 10 m balance sheet, CHF 20 m revenue, 50 full-time staff (Art. 69b ZGB); otherwise as the statutes require | Auditor role with read-only access, printable annual accounts |
| Resignation | 6 months' notice to year end, statutes may shorten (Art. 70 ZGB) | Online resignation with automatic date |
| Fees | Only if the statutes provide for them (Art. 71 ZGB) | Fee categories in settings |
| General assembly | Supreme body; decisions by the majority of members present unless the statutes say otherwise, only on announced items (Art. 64, 67 ZGB) | Notice period and majority in Settings, only announced items can be decided, minutes kept in git |
| Member list | Registered associations: kept for 5 years after leaving (Art. 61a ZGB) | Deletion only after the retention period |
| Pay | Written payslip (Art. 323b CO), written information on the employment (Art. 330b CO), social insurance contributions | Payslip PDF in the person's language, archived as voucher, kept 10 years; reminder to inform in writing |
| Right of access | Every person may ask what is stored about them (Art. 25 DSG) | Self-service export of all own data, also from switched-off modules |
| Data protection | Data minimisation and data security (DSG) | Own-data-only access, guests' event sign-ups deleted after the event, event log with member numbers only, hashed passwords |

Details and sources: [RESEARCH.md](RESEARCH.md). This is not legal advice. The association's
statutes and the current law take precedence.

## Editing this document

This guide is plain Markdown (`docs/FEATURES.md`). After editing it, rebuild the HTML and PDF
versions, which use the app's stylesheet (`docs/assets/docs.css`):

```
.venv/bin/pip install -e 'backend[docs]'
.venv/bin/python docs/build_docs.py --no-shots   # HTML + PDF only
.venv/bin/python docs/build_docs.py              # also retake all screenshots
```

The guide exists in English (`FEATURES.md`), German (`FEATURES.de.md`) and French (`FEATURES.fr.md`);
`--lang en` limits a build to one language. Images use their Markdown title as the caption:
`![alt text](screenshots/en/file.png "Caption shown under the image")`.
Screenshots are always taken from a freshly generated demo association in the guide's language.
Screenshots show the real app (`frontend/dist`, built first with `npm run build`; `--no-build`
keeps the existing build). Taking them needs Chromium or Chrome, and `pdftoppm` for the PDF letter.

The interface texts themselves live in `frontend/src/locale/fr.json`, `it.json` and `en.json` (German
is the source language; the Italian texts are not yet reviewed by a native speaker; `npm run i18n` lists missing translations), the server's messages in
`backend/src/zaeme/locale/` (`python -m zaeme.core.i18n`).
