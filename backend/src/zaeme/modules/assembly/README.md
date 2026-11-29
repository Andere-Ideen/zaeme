# General assembly (module `assembly`)

Prepares the general assembly (Art. 64–68 ZGB): agenda, invitation within the notice period,
replies, attendance, votes and elections, minutes.

## What it does

* Plans an assembly (ordinary or extraordinary) with up to 40 agenda items: *information*, *vote*
  or *election*, each with an optional text and its own majority. A new assembly can start from the
  usual agenda of an ordinary assembly.
* Invites every current member (active or resigning) by e-mail, and prints letters for the others
  or for everyone, sorted by postcode. A late invitation (notice period) is refused. The invitation
  is not a circular: it also reaches members who opted out of circulars.
* Members reply *I'm coming* / *Apologies* until the day; the assembly shows on their dashboard and
  in their calendar subscription.
* Prints an attendance list with a signature column; records who is present and the guests.
* Records yes / no / abstain per item and computes the result: majority of members present
  (Art. 67 ZGB, default), of votes cast, or two thirds. A different result needs a note. Only items
  on the invitation can be decided; after a change of date or agenda the members must be invited
  again.
* Drafts the minutes with attendance and decisions; once approved, the assembly is closed.
* Cancels an assembly while nothing is decided (optional e-mail); it stays in the list.

## Who can use it

* `assembly.manage` (board, admin): plan, invite, record, write and approve the minutes.
* Every member with a login: invited assemblies, agenda, own reply, decisions, approved minutes.
  A planned assembly and the minutes draft stay with the board.

## Settings

Under *Settings → Statutes & law*: `assembly_notice_days` (default 20, 0–180) and
`assembly_majority` (`present`, `cast`, `two_thirds`).

## Data

* `assembly/<id>.yaml` (`A2027-01`): date, place, agenda, invitations sent (who by e-mail, who by
  letter), replies, attendance, decisions.
* `documents/<year>/assembly/<id>-einladung.md` (`-einladung-2.md` for each new invitation, kept as
  sent) and `<id>-protokoll.md`, the minutes.
* No ledger bookings. Every change is one commit; nothing is deleted.
* DSG export: per assembly, how the member was invited, their reply and whether they were present.

Code: `backend/src/zaeme/modules/assembly/`, `frontend/src/modules/assembly/`.

## Needs / works with

* Needs nothing. With `mail` it sends invitations and cancellations, with a calendar file in the
  member's language. With `documents` the invitations and minutes are listed there read-only. The
  group calendar feed and the address book provider's all-members calendar include assemblies.

## Limits

* No online or secret voting: counts are entered by the board.
* No proxy votes; no change once the minutes are approved.

User guide: [General assembly](../../../../../docs/FEATURES.md#general-assembly)
