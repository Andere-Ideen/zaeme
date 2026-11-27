# Swiss association & bookkeeping law – research notes

Background for the design decisions in Zäme. Researched November 2026.
**Not legal advice** – the statutes (Statuten) of the association and the current
text of the law on [fedlex.admin.ch](https://www.fedlex.admin.ch) are what counts.

## 1. The association (Verein) – Art. 60–79 ZGB

| Topic | Rule | What Zäme does |
|---|---|---|
| Formation (Art. 60) | Exists as a legal person once written statutes show the will to exist as a corporate body, stating purpose, resources and organisation. No registration needed. | Settings hold name/address; nothing assumes registration. |
| Commercial register (Art. 61) | Registration is mandatory only if the association runs a commercial business, needs an audit (Art. 69b), or (since 2023) mainly collects/distributes assets abroad for charitable purposes. | `commercial_register` flag in settings. |
| Membership list (Art. 61a, in force since 1 Jan 2023) | Registered associations must keep a membership list (name + address) accessible in Switzerland; entries kept **5 years** after a member leaves. A board member resident in CH must have access (Art. 69 Abs. 2). | Member records are never auto-deleted; deletion is only allowed after the configurable retention (`member_retention_years`, default 5). |
| General assembly (Art. 64–68) | Supreme body; elects the board, decides on admission/exclusion if statutes are silent, approves accounts (by practice/statutes). Every member has equal voting rights (Art. 67); a member abstains in matters concerning themself (Art. 68). One fifth of members can demand a meeting (Art. 64 Abs. 3). | Member list export (CSV) for invitations and attendance lists; annual report with signature lines for the assembly. |
| Board (Art. 69) | Manages and represents the association. | Roles `board` / `admin`. |
| **Bookkeeping (Art. 69a)** | **The board keeps the books; Art. 957–964 OR apply by analogy.** | Treasurer role, ledger in beancount. |
| **Audit (Art. 69b)** | **Ordinary audit only if in two consecutive years two of: balance sheet total CHF 10 m, revenue CHF 20 m, 50 FTE.** Members with personal liability can demand a limited audit. Otherwise as the statutes say (most statutes require 1–2 lay auditors – Revisoren). | `auditor` role = read-only access to all finance pages; the report has signature lines for the auditor. |
| Membership (Art. 70) | Admission any time. **Resignation always possible with 6 months notice to the end of the calendar year** (or of the administrative period). Statutes may shorten but not lengthen this. Immediate exit for important reasons stays possible. | Members declare resignation online; effective date computed (`resignation_effective`), notice configurable 0–6 months, period end follows the fiscal year. |
| Fees (Art. 71) | Contributions only if the statutes provide for them. | Fee categories with amounts in settings; yearly fee run. |
| Exclusion (Art. 72) | Statutes may allow exclusion without reasons; otherwise only for important reasons by assembly decision. | Status `excluded` (set by the board only). |
| Challenge (Art. 75) | Decisions violating law/statutes can be challenged in court within 1 month. | – (documentation via git history). |
| Liability (Art. 75a) | Only the association's assets are liable unless statutes say otherwise. | – |

## 2. Bookkeeping – Art. 957 ff. OR

* **Simplified bookkeeping (Art. 957 Abs. 2 OR)**: associations that are **not obliged to register**
  in the commercial register only need to record **income, expenses and the asset position**
  ("Milchbüchlein"). This is the situation of the vast majority of Swiss clubs.
* Registered associations: full double-entry bookkeeping and financial reporting (balance sheet,
  income statement, notes; Art. 958 ff. OR, prior-year figures Art. 958d Abs. 2).
* **Principles of proper bookkeeping (Art. 957a OR)** also apply to simplified books:
  complete, truthful, systematic recording; **every entry backed by a voucher (Beleg)**;
  clarity; verifiability (Nachprüfbarkeit).
* **Retention (Art. 958f OR)**: books, vouchers, annual report and audit report for **10 years**
  from the end of the financial year; may be kept electronically if they can be made readable.
* **GeBüV (SR 221.431)** – electronic records: integrity must be guaranteed and any change must be
  detectable (Art. 3), e.g. via electronic signatures or checksums; archived data must be protected
  and access logged (Art. 8), storage media regularly checked for integrity and readability (Art. 10).

**Design consequences**

* Beancount is double-entry, so even a "Milchbüchlein" user gets balance sheet and income
  statement for free. The UI only asks for *Einnahme / Ausgabe* (simplified view); a
  *Soll/Haben* form exists for treasurers who want it.
* Entries are **append-only**. Corrections are reversals (Storno) – nothing is ever edited or
  deleted, satisfying "Nachprüfbarkeit".
* Every entry gets a sequential voucher number (`id: "2026-0007"`) and can carry the scanned
  receipt (`document:` metadata → `documents/<year>/`).
* **git is the GeBüV integrity mechanism**: each commit hash covers the whole history (a Merkle
  chain), so any later change to closed books is detectable; `git fsck` is the periodic integrity
  check (Art. 10); commit author/time is the change log. Year closing creates an annotated tag
  `abschluss-<year>` and locks the period in the application.
* Chart of accounts follows the structure of the **Swiss "Kontenrahmen KMU"** (1 assets,
  2 liabilities/equity, 3 revenue, 4–6 expenses, 8 extraordinary/taxes). Its use is not
  mandatory but it is what Swiss treasurers and auditors expect.

## 3. Tax and payments

* **VAT (MWST)**: associations are taxable like companies. Exemption threshold CHF 100 000 taxable
  turnover; since 1 Jan 2023 **CHF 250 000 for non-profit, volunteer-run sports and cultural
  associations and charitable institutions** (Art. 10 Abs. 2 lit. c MWSTG). Membership fees set
  by the statutes are VAT-exempt (Art. 21 Abs. 2 Ziff. 13 MWSTG). → Zäme does not handle VAT;
  associations above the threshold need a VAT-capable setup.
* Associations are taxed as legal persons (profit/capital tax, cantonal exemptions for
  non-profit purposes vary). → out of scope; the annual report is the basis for the tax return.
* **QR-bill (QR-Rechnung)** is the Swiss payment slip standard (SIX Implementation Guidelines;
  version 2.4 valid since 14 Nov 2026). Regular IBAN → creditor reference **SCOR (ISO 11649,
  "RF…")**; QR-IBAN (IID 30000–31999) → 27-digit **QR reference** (mod 10 recursive).
  → Zäme generates both via the `qrbill` library; reference derived from the invoice number.

## 4. Data protection – revised DSG (in force since 1 Sep 2023)

* Member data is personal data. Principles: purpose limitation, proportionality / data minimisation,
  data security (Art. 6, 8 DSG).
* **Right of access (Art. 25 DSG)**: every person can ask what data is processed about them
  (answer normally within 30 days, Art. 18 DSV).
* Members must not see each other's data unless the statutes/purpose justify it.

**Design consequences**: role-based access, a plain member login only sees and edits its own
record; one-click JSON export of everything stored about oneself; board-only internal notes are
excluded from member-facing views; passwords only as scrypt hashes; invitation links store only
a SHA-256 hash; data repository must be a **private** git remote.

## 5. Upcoming: Transparency register (TJPG)

The Federal Act on the Transparency of Legal Entities (TJPG) creates a federal register of
beneficial owners, in force **1 October 2026**. Whether and how associations must report could not
be confirmed with certainty in this research; for most associations the board members are the
relevant persons. Check with the commercial register office if the association is registered.

## Sources

* Swiss Civil Code Art. 60 ff. – [fedlex ZGB](https://www.fedlex.admin.ch/eli/cc/24/233_245_233/de), English: [Art. 69a](https://lawbrary.ch/law/art/ZGB-v2021.01-en-art-69a), [Art. 61a](https://lawbrary.ch/law/art/ZGB-v2023.01-en-art-61a.2), [Art. 69b](https://droit-bilingue.ch/de-en/2/21/210-69b-91.html)
* Zug commercial register: [Merkblatt Änderungen bei Vereinen](https://publiclogin1.zg.ch/dam/jcr:163eaf43-084d-4e87-b5ce-91c4226bfd19/Merkblatt_Aenderungen_bei_Vereinen.pdf)
* BDO: [Gesetzesänderungen – Vereine und Stiftungen](https://www.bdo.ch/de-ch/publikationen/gesetzesanderungen-was-mussen-vereine-und-stiftungen-beachten)
* St. Gallen: [Merkblatt Revisionsstelle](https://www.sg.ch/content/dam/sgch/recht/handelsregister-notariate/merkblaetter2023/Revisionsstelle,%20Revision%20und%20Opting-out%20.pdf)
* Zurich: [Musterstatuten Verein mit Kommentar](https://www.zh.ch/content/dam/zhweb/bilder-dokumente/themen/wirtschaft-arbeit/handelsregister/verein/verein_vorlage_statuten_lang_mit_Kommentar.pdf)
* KMU-Portal: [Elektronische Aufbewahrung der Geschäftsbücher](https://www.kmu.admin.ch/kmu/de/home/praktisches-wissen/finanzielles/buchhaltung-und-revision/elektronische-aufbewahrung-der-geschaeftsbuecher.html), [Schulkontenrahmen KMU](https://www.kmu.admin.ch/dam/de/sd-web/Q2HAXEngBfiW/schulkontenrahmen-kmu.pdf)
* GeBüV: [SR 221.431](https://www.fedlex.admin.ch/filestore/fedlex.data.admin.ch/eli/oc/2002/216/de/pdf-a/fedlex-data-admin-ch-eli-oc-2002-216-de-pdf-a.pdf); Art. 958f OR: [justement.ch](https://justement.ch/de/doc/act/ch/220/div_3/tit_32/chap_1/art_958_f)
* Bexio / Pfeffersack (practice guides): [Vereinsbuchhaltung](https://www.bexio.com/de-CH/vereinsbuchhaltung), [Vereinsbuchhaltung Schweiz](https://pfeffersack.ch/blog/vereinsbuchhaltung-schweiz-anleitung)
* ESTV (VAT, sport): [MBI 24 Sport](https://www.estv.admin.ch/dam/de/sd-web/Z-CRCjVVlLeU/mwst-mbi24-sport-info1-de.pdf)
* SIX: [QR-bill Implementation Guidelines v2.4](https://www.six-group.com/dam/download/banking-services/standardization/qr-bill/ig-qr-bill-v2.4-en.pdf)
* Transparency register: [Swissmem](https://www.swissmem.ch/de/wissen/transparenzgesetz-neue-pflichten-fuer-unternehmen.html), [UBS](https://www.ubs.com/global/de/wealthmanagement/financial-intermediaries/articles/swiss-transparency-register.html)
* Data protection checklist: [ClubDesk Checkliste Datensicherheit CH](https://clubdesk.de/files/clubdesk/vereinswissen/Checkliste_Datensicherheit_CH.pdf)
