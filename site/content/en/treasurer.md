---
title: For the treasurer
menu: For the treasurer
description: What Zäme offers the treasurer and the auditors, from a simple booking to the year-end closing.
order: 21
hidden: true
---

You keep the association's accounts, or you check them as an auditor. Zäme keeps the daily work simple and the books clean and verifiable.

![Recording an expense](/docs/screenshots/en/08-book-expense.png)

## Booking with simple forms

Day to day you only record **income** or an **expense**: date, amount, text, the money account and the kind. Behind it is real double-entry bookkeeping in the open beancount format, with a chart of accounts following the Swiss SME chart of accounts (**Kontenrahmen KMU**). The balance sheet and income statement follow by themselves. For the opening balance or a transfer there is the **Transfer (debit/credit)** form.

* Every entry gets a running voucher number. You attach a PDF or a phone photo of the receipt directly.
* Entries are **never edited or deleted**. You correct a mistake with **Reverse** and a reason, then book it again correctly (Art. 957a OR).
* With **projects** (cost centres) you see income, expenses and result, for example for the summer party or the youth section.

More in the feature guide under [Bookkeeping](/docs/FEATURES.html#bookkeeping).

## Fees, QR-bills and reminders

With the **Membership fees** module you invoice the annual fees in one click: pick the period, date and categories, and Zäme creates each invoice with the Swiss **QR payment slip**. A second run skips members already invoiced. You print the open invoices as one PDF for window envelopes, or send them with the E-mail module. Each invoice's status is derived from the bookings.

The optional **Reminders** module lists the overdue invoices with their next level. You set the levels, deadlines and fees yourself. See [Invoices and QR-bill](/docs/FEATURES.html#invoices-and-qr-bill).

## Bank import

With the optional **Bank import** module you upload the account statement (camt.053) or the credit notification (camt.054) from e-banking. Zäme matches payments to invoices by reference, invoice number, or amount and name. You check each line before anything is booked, and each bank line is booked only once. See [Bank file import](/docs/FEATURES.html#bank-file-import).

## Expense claims, donations and budget

* **TWINT** (optional module): the codes from the TWINT portal, one per group, event or purpose, show on the group's or event's page and as a poster. You enter the weekly payout per code with its fee, and Zäme books the income, fee and project correctly.
* **Expenses** (optional module): members submit claims with a receipt, and members as well as external people (status *External*, with their own login) also bill work: hours × rate or an amount. Zäme tells you when the person is not self-employed, as it is then a wage (AHV). You approve them and download a **pain.001** payment file for e-banking. You release the payments there; Zäme pays nothing itself.
* **Donations** (optional module): donations per donor and yearly **donation receipts** as PDF, numbered and archived once.
* **Budget** (optional module): a budget per fiscal year, with budget and variance in the annual accounts.

## Pay

If the association pays a few people, such as the conductor or a coach, the optional **Employment & pay** module helps: payslips with AHV/IV/EO and ALV, the small-wage rules, payout by pain.001 and the figures for the wage declaration and the salary certificate. It is meant for a few employees. What it does not do is listed under [Employment and pay](/docs/FEATURES.html#employment-and-pay). For more employees, a payroll program or a fiduciary is the better choice.

## Annual accounts and year-end closing

The **annual accounts** show the income statement and balance sheet with the prior year and signature lines for treasurer and auditor, ready to print. The **year-end closing** first checks the books and the git data. Then the year is locked, and a git tag records its state. See [Annual accounts and year-end closing](/docs/FEATURES.html#annual-accounts-and-year-end-closing).

## For the auditors

The **auditor** role reads all books and reports but cannot change anything and does not see the member list. The names on bookings, expense claims and donations stay visible, because the audit needs them.

* Every change is a git commit with the person and the time. So you can see who booked what and when.
* Books and vouchers are kept for ten years (Art. 958f OR). The git history and the closing tags make any later change detectable (GeBüV).

## Further

* [For the board](/en/board.html)
* [For members](/en/members.html)
