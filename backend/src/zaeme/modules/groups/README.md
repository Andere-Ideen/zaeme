# Groups & dates (module `groups`)

Working groups, teams and committees with messages, meetings, date polls and a calendar
subscription.

## What it does

* **Hand-made groups** with one or more leaders and members, and **automatic groups** built from
  the member list: all members, the board (logins with the role *Board*) and one per category.
* **Messages**, kept in Zäme so later members can read them; optionally mailed to the group (with
  the author as *Reply-To*). The group page shows the last 50.
* **Meetings**: date, time, place, agenda; members answer yes / no / maybe with a note, visible to
  the whole group. Attendance list to print, `.ics` per meeting.
* **Series**: weekly, every two weeks, monthly by date or by weekday, at most 104 dates, with
  exceptions (*Not on*). Answers apply to the whole series.
* **Date polls** with up to 20 dates; the leader fixes one and the poll becomes a meeting.
* **Dates** page and a personal **calendar subscription** (private link, shown once): meetings of
  your groups from three months back, plus the assemblies you were invited to and the events you
  signed up for.

## Who can use it

* `groups.manage` (board, admin): create, rename and delete groups, pick leaders, set the list
  address; act as leader everywhere.
* Leaders: write, plan meetings and polls, keep the member list. Only the board writes to automatic
  groups.
* Members see only their own groups, answer and vote.

## Data

* `groups/<key>/group.yaml` (members, leaders, optional `list_address`),
  `groups/<key>/messages/<id>.yaml`, `groups/<key>/meetings/<id>.yaml` (also for automatic groups,
  which are never stored themselves). Every change is a commit; deleting a group removes its files
  from the app, git keeps the history.
* `.zaeme/calendar-tokens.json`: SHA-256 of each calendar link, never committed; removed when the
  member is deleted.
* DSG export: group memberships and roles, own messages, meeting answers, poll votes, whether a
  calendar link exists.

Code: `backend/src/zaeme/modules/groups/` (`ical.py`: RFC 5545 output and series), `frontend/src/modules/groups/`.

## Needs / works with

Needs nothing. With `mail` it mails messages, invitations, changes and cancellations (with the
calendar file). `events` and `addressbooks` need it; `assembly` and `mail` circulars use its groups
and date helpers.

## Limits

No per-date changes within a series (plan a separate meeting). The calendar link is read-only. A
list address is only handed to a mail server through `addressbooks`; Zäme delivers no mail to it.

User guide: [Groups and meetings](../../../../../docs/FEATURES.md#groups-and-meetings)
