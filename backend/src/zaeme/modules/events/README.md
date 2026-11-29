# Events (module `events`)

Public or members-only events (concert, course, summer party) with sign-up, also for non-members.

## What it does

* An event has title, date and times, place, description and **places** counted in people (0 = no
  limit), an optional sign-up deadline and an optional **waiting list** (first come, first served;
  nobody overtakes).
* Organised by the association (board) or by one group.
* **Members** sign up logged in (1 to 10 people, with a note), change the number or sign off.
* **Public** events also have a page without login at `/signup/<event>` (all: `/signup`). Guests
  give name, e-mail and number of people and confirm the privacy note.
* Sign-up list with CSV export; organisers remove sign-ups. **Cancel** keeps the event and can mail
  everyone; **Delete** removes it with its sign-ups.
* With e-mail: confirmation (with calendar file) or waiting-list note, moving up, cancellation.
  Guests get a link to sign off.
* Spam protection: hidden honeypot field, signed form token at least 3 seconds old and bound to
  the event, at most 10 stored sign-ups per address and hour.

## Who can use it

* `events.manage` (board, admin): all events, sign-up lists, past events.
* Leaders of a group: the events their group organises.
* Every member: upcoming events, also members-only ones. Guests: public events only.

## Settings

`event_signup_retention_days` in `settings.yaml` (default 30, 0 to 365).

## Data

* `events/<id>/event.yaml` and `events/<id>/signups.yaml` (`<id>` = `YYYYMMDD-<6 hex>`). A sign-up
  has name, e-mail, people, note, language, status (`confirmed`/`waiting`) and the member ID for
  members.
* Non-members' sign-ups are deleted the set number of days after the event; the event keeps only
  the count (`purged`), the event log records `event-signups-deleted` without names. Members'
  sign-ups stay.
* DSG export: the member's sign-ups. They also appear in the member's calendar subscription.

Code: `backend/src/zaeme/modules/events/` (`/api/events`, public `/api/public/events`),
`frontend/src/modules/events/`.

## Background jobs

`events-cleanup`: deletes the expired guest sign-ups, run with the hourly housekeeping.

## Needs / works with

Needs `groups`. Uses `mail` for confirmations; `addressbooks` puts public events on the
all-members calendar; `twint` can attach payment codes to an event.

## Limits

No payment or tickets; one sign-up holds at most 10 people.

User guide: [Events](../../../../../docs/FEATURES.md#events)
