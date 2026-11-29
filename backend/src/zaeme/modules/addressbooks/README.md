# Address books (module `addressbooks`)

A vCard address book per group, and optionally the groups' address books and calendars on a
CalDAV/CardDAV server.

## What it does

* A `.vcf` (vCard 4.0) address book per group; the board also gets one of all current members.
* **Who sees whom**: the board sees every member with name, e-mail, phone and address. Others see
  only members who share, and only what they share. Each member chooses on *Address books*:
  *only the board* (default), *my groups* or *all members* (also the automatic groups), and which
  details (e-mail, phone, address). Only the member can change it.
* Never the birth date, notes, IBAN or finances. Former members disappear at once. Read-only:
  corrections are made in Zäme.
* **CalDAV/CardDAV server** (Nextcloud, Radicale, Baïkal, Stalwart …, any standard one): per
  group an existing book and calendar, new ones, or none. A group's calendar has its meetings
  from one year back; *All members* also the assemblies and public events.
* **One way**: Zäme writes with one account and keeps what it wrote up to date; changes made on the
  server are overwritten, entries it did not write are never touched. Who may read it is set on the
  server.

## Who can use it

* Downloading: every member for their groups; the all-members book needs `members.read`.
* The server connection and *sync now*: `settings.manage` (admin). Saving or removing it asks for
  the own password and second factor.

## Settings

* Per member: `address_book` in the member file (`visibility`, `fields`).
* Server: on the page *Calendars and address books*, or by the operator (`ZAEME_DAV__*`) or a hosting
  service (`PUT /api/instance/dav`), then read-only. Network rules (https only, no private
  addresses, no redirects to other hosts, timeouts) are the operator's: see
  [HOSTING.md](../../../../../docs/HOSTING.md).
* `provider.kind: files` writes the same state into a folder instead.

## Data

* `.zaeme/dav.json` (mode 0600; password encrypted from `secret_key`, write-only, never in git,
  the backup or the event log), `dav-check.json` (last test), `dav-sync.json` (href, UID, ETag of
  what Zäme wrote).
* Event log: `dav-connection-set` (server host only), `dav-connection-removed`.
* DSG export: the member's `address_book` choice (part of the member file).

Code: `backend/src/zaeme/modules/addressbooks/` (`vcard.py`), `core/provider.py`, `core/dav.py`,
`core/davclient.py`, `frontend/src/modules/addressbooks/`.

## Background jobs

* `provider-sync`: shortly after each commit and every `provider.sync_every` (default one hour);
  unchanged states are skipped, a full sync runs once a day. Only with a provider configured.
* `dav-check`: tests the connection and lists the collections.

## Needs / works with

Needs `groups` (list addresses are `list_address` in `group.yaml`, handed to the provider). Adds
assemblies (`assembly`) and public events (`events`) to the all-members calendar.

## Limits

No sync back from the server; removing the connection leaves what was written there.

User guide: [Address books](../../../../../docs/FEATURES.md#address-books)
