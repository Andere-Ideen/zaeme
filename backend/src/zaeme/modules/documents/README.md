# Documents (module `documents`)

One place for the statutes, regulations, minutes, annual reports and other association documents,
with every version.

## What it does

* A document has a number (`DOK0001`), title, kind (statutes, regulations, minutes, annual report,
  other), date and visibility: *board only* or *all members*.
* Upload with an optional note. Accepted: PDF, ODT/ODS/ODP, DOCX/XLSX/PPTX, DOC/XLS, TXT, Markdown,
  PNG, JPG, up to 15 MB. PDF, pictures and TXT open in the browser, the rest downloads.
* *Upload a new version* keeps the old ones, each with date, file, uploader and time.
* Title, kind, date and visibility can change later. Archiving replaces deleting; an archived
  document takes no new version until it is taken back.
* **Statutes in force**: the newest statutes for all members, not archived. *Settings → Statutes &
  law* can link to them; the public application form then links them too (readable without login),
  and an application keeps the version the applicant confirmed.
* Members find their documents also under *My data*; the newest show on the dashboard.

## Who can use it

* `documents.manage` (board, admin): upload, change, archive, and read board documents.
* Every member with a login: documents for all members and their versions. Board documents answer
  404 to everyone else.

## Data

* `documents/association/<id>/document.yaml`: title, kind, date, visibility, `archived`, and
  `versions` (file, name, size, date, uploader `by` / `user`, note).
* The files beside it: `v1.pdf`, `v2.odt` …, never overwritten. Every upload is one commit, so files
  are in every backup and `git clone`.
* No ledger bookings and no personal data in the DSG export.

Code: `backend/src/zaeme/modules/documents/`, `frontend/src/modules/documents/`.

## Needs / works with

* Needs nothing. With `assembly` on, the page also lists the invitations as sent and the minutes,
  read-only (members: approved minutes only). With `applications`, the statutes link above.

## Limits

* No editing in the browser, no folders, no deleting of a version.

User guide: [Documents](../../../../../docs/FEATURES.md#documents)
