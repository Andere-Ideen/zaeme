# Inventory (module `inventory`)

A list of what the association owns (instruments, costumes, equipment) and who has borrowed it.

## What it does

* Items with number (`I0001`), name, category, serial number, value, location and notes. The list
  can be searched, filtered (category, lent out, available, retired), shows the total value and
  exports as CSV.
* Lends an item to one current member at a time, with start date and note; *Record return* ends the
  loan. Dates in the future are refused. Past loans stay on the item's page.
* Retires an item (sold, broken, lost) instead of deleting it, once it is back; it can be taken back
  in.
* The member page lists the member's loans; the board's dashboard shows what is lent out.
* Members see their own loans under *My data* (item, serial number, since, until; not the value or
  notes).

## Who can use it

* `members.read` (board, treasurer, admin): read the inventory and the CSV.
* `inventory.manage` (board, admin): add, change, lend, take back, retire.

## Data

* `inventory/<id>.yaml`: the item's fields (value as a money string), `loans` with `member`,
  `since`, `until`, `note`, and a `retired` date. Every change is one commit.
* No ledger bookings: a purchase is booked as usual; the value here is for information.
* DSG export: the member's loans (`inventory_loans`), also while the module is off.
* A member's data cannot be deleted while they still have an item. Afterwards their loans are
  removed from the items.

Code: `backend/src/zaeme/modules/inventory/`, `frontend/src/modules/inventory/`.

## Needs / works with

* Needs nothing.

## Limits

* No reservations, no loans to non-members, no depreciation.

User guide: [Inventory](../../../../../docs/FEATURES.md#inventory)
