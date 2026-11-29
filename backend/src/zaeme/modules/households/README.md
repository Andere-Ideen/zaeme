# Households (module `households`)

Links members who live together (a family, a couple) so that the fee run sends one invoice per
household to its contact person.

## What it does

* A household has a name, members and a contact person who receives the invoice.
* A member belongs to one household at a time. Removing a member keeps the link with *since* and
  *until*; if the contact leaves, the next member becomes the contact.
* The fee run makes one invoice per household to the contact, covering every member of a chosen
  category. A category marked *per household* (for example *Family membership*) counts once (its
  highest fee); other categories count per member.
* A member who is not the contact sees the household invoices that cover them, read-only, under
  *My invoices* and on the dashboard. The contact pays.
* Households without current members are listed as *Dissolved households*.

## Who can use it

* `members.read` (board, treasurer, admin): list and view households.
* `members.write` (board, admin): create households, add and remove members, change name and contact.
* Every member: their own household under *Membership*.

## Settings

* Per membership category, *per household* (`household: true` in `categories` of
  `settings.yaml`), under *Settings → Membership categories & fees*.

## Data

* `households/<id>.yaml` (`H0001`): name, contact, members with `since` / `until`.
* Household invoices are normal invoice bookings with the meta `household` and `covers` (the member
  IDs on the invoice).
* DSG export: the member's households.
* When a former member's data is deleted after the retention period, their links go too; a household
  left empty is removed.

Code: `backend/src/zaeme/modules/households/`, `frontend/src/modules/households/`.

## Needs / works with

* Needs `invoices` (the fee run lives there).

## Limits

* Households only group invoices: no shared address, no shared login.
* Only the fee run is grouped; single invoices still go to one member.

User guide: [Households](../../../../../docs/FEATURES.md#households)
