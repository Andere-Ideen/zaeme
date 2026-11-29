# Employment & pay (module `employment`)

Pay for the few people an association employs (conductor, trainer, cleaning), with the Swiss
social insurance rules. Off by default.

## What it does

* **Employments** of members or external persons: pay per month, hour, event or year; hours and
  events per day.
* **Pay run**: one editable draft per running employment and month; the number (`L2026-0001`)
  comes at booking, so there are no gaps. A payslip counts for the year it is paid.
* **Computation** (`compute()`, rounded to 5 Rappen): AHV/IV/EO, ALV, NBU from 8 hours a week,
  FAK, administration costs, BU, BVG as fixed amounts, 5% tax in the simplified procedure; the 17th
  birthday and reference age rules; small wages up to CHF 2,500 a year without contributions
  (catch-up when passed; never for culture associations).
* **Contributions on a small wage** at the employee's request: recorded with its date on the
  employment, charged from that day on (not back); the record can't be undone.
* **Warnings** (`WARNINGS`); a missing birthdate blocks booking.
* **Payout** by pain.001 (payslip number as end-to-end id).
* **Corrections**: unpaid, reverse and redraft (`replaces`); paid, a correction payslip (`corrects`).
* **The year**: AHV wage declaration (PDF, CSV) and the salary certificate (Form 11) figures per
  employment, as PDF.
* **Deadlines** on the overview: the wage declaration to the compensation office by 30 January,
  the salary certificates to the employees by 31 January; a new employer registers with a
  compensation office within 30 days of the first employment.
* **Is this a job?** Asked before a new employment: real costs or usual flat expenses are expenses
  (an expense claim); a self-employed person booked once sends an invoice; anything else paid for
  the work is AHV wage, whatever it is called.

## Who can use it

* `employment.read`: treasurer, auditors, administrator. `employment.write`: treasurer,
  administrator. The rest of the board sees only the bookings in the journal.
* Employees with a login see their own payslips and certificate figures under *My data*.
* No API token reads payroll.

## Settings

`employment:` in `settings.yaml`: `procedure` (ordinary/simplified), `employer_kind`
(culture/sport/other), compensation office and member number, canton, family fund, accident
insurer, pension fund, `signer` (field I), `expense_regulation` (field 15), `wage_account`
(default 5000), `nbu_employer`.

Rates per year in `employment/rates/<year>.yaml`: shipped defaults with source; the office's and
insurer's rates (FAK, administration costs, BU, NBU) are entered. A booked payslip keeps its rates.

## Data

* `employment/E0001.yaml`, `employment/people/P0001.yaml` (external persons),
  `employment/entries/<year>/E0001.yaml`, `employment/drafts/<hex>.yaml`,
  `employment/payslips/<year>/L2026-0001.yaml`. AHV number and wage IBAN are in the employment.
* Bookings: `employment-wage` (accounts 5700, 5800, 2270, 2271, 2272, 2279 opened on first use,
  owed to `Liabilities:2000-…:<person>`), `employment-payment`, `employment-social` (bills paid);
  meta `payslip`, `employment`, `member`/`person`, never a document. Status comes from the ledger.
* Events `employment-*` (started, changed, ended, payslip booked, declaration submitted).
* PDFs archived under `documents/<year>/employment/`.
* DSG export: the member's employments, payslips and entries, also while the module is off. An
  external person's export only at `/api/employment/people/P0001/export`.
* Kept until 31 December of the tenth year after the last payslip; a running employment blocks
  deleting the person.
* Code: `backend/src/zaeme/modules/employment/`, `core/pain001.py`, `frontend/src/modules/employment/`.

## Background jobs

`employment-archive`: renders each booked payslip once as its voucher.

## Needs / works with

Needs nothing else. Uses `bank` (recognises payouts) and projects.

## Limits

No ELM/Swissdec, no cantonal withholding tax rates, no BVG computation, no sick pay or family
allowance payouts, not the official Form 11 layout. External persons have no login.

User guide: [Employment and pay](../../../../../docs/FEATURES.md#employment-and-pay)
