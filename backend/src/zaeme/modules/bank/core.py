"""Bank statement import: ISO 20022 camt.052 / camt.053 / camt.054 files.

``parse()`` turns a camt file into :class:`BankLine` objects (one per transaction, so a
batch credit with many QR payments becomes many lines). ``match()`` proposes what to do
with each line: book it as the payment of a Zäme invoice (recognised by its QR or SCOR
reference, the invoice number in the text, or amount + name), as the payment of an approved
expense claim or of a booked payslip (money paid out, ``Due``: recognised by the claim or payslip
number that the pain.001 file gave as end-to-end reference or in the text, or by amount + the
payee's IBAN), skip it because it was
imported before, or book it to an income/expense account chosen by the treasurer.

Pure functions only: no web, git or file access. The web layer stores the uploaded file,
shows the proposals and books the confirmed lines inside one ``repo.write``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from defusedxml import ElementTree as ET

from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.util import qr_reference

ZERO = Decimal("0.00")
INVOICE_NO = re.compile(r"\bR\s?(\d{4})\s?-\s?(\d{4})\b", re.I)
# the number of a payout: an expense claim (S2026-0001) or a payslip (L2026-0001)
CLAIM_NO = re.compile(r"\b([SL])\s?(\d{4})\s?-\s?(\d{4,6})\b", re.I)

# proposal kinds
PAYMENT, CLAIM, BOOKING, DUPLICATE, BLOCKED = "payment", "claim", "booking", "duplicate", "blocked"
# how sure the match is
BY_REFERENCE, BY_NUMBER, BY_AMOUNT = N_("QR- oder RF-Referenz"), N_("Rechnungsnummer im Text"), N_("Betrag und Name")
BY_CLAIM, BY_IBAN = N_("Spesennummer aus der Zahlungsdatei"), N_("Betrag und IBAN")
BY_PAYSLIP = N_("Nummer der Lohnabrechnung aus der Zahlungsdatei")


class BankFileError(UserError):
    pass


@dataclass
class BankLine:
    index: int
    uid: str
    iban: str
    booked: dt.date
    amount: Decimal          # > 0 money received, < 0 money paid out
    currency: str
    reference: str           # structured creditor reference (QRR / SCOR), normalised
    text: str                # unstructured remittance info / additional entry info
    counterparty: str
    content: str = ""        # set when the file has no bank reference for the line: what ``uid`` is made from
    end_to_end: str = ""     # the payer's own reference (a pain.001 EndToEndId), "" when not provided
    counter_iban: str = ""   # the other party's IBAN (creditor for money paid out), normalised


@dataclass
class Statement:
    kind: str                # "camt.053", "camt.054" or "camt.052"
    iban: str
    lines: list[BankLine]
    currency: str = ""
    period: tuple[dt.date | None, dt.date | None] = (None, None)


@dataclass
class DueClaim:
    """A payout as the matching needs it: an approved expense claim, or a booked payslip (built by
    the web layer from the modules, hook ``bank_candidates``, so this module depends on none)."""
    id: str
    amount: Decimal
    iban: str                # the payee's IBAN, normalised ("" when missing)
    name: str = ""
    paid: str = ""           # the voucher of its payment when that is already booked
    module: str = "expenses"  # who books its payment: ``expenses``, or the module's hook ``bank_pay``


Due = DueClaim


@dataclass
class Proposal:
    line: BankLine
    action: str
    invoice: object | None = None   # ledger.Invoice
    claim: DueClaim | None = None
    how: str = ""                   # BY_REFERENCE / BY_NUMBER / BY_AMOUNT / BY_CLAIM / BY_IBAN
    notes: list[str] = field(default_factory=list)
    checked: bool = False

    @property
    def needs_review(self) -> bool:
        return (self.action == PAYMENT and self.how != BY_REFERENCE) or \
            (self.action == CLAIM and self.how not in (BY_CLAIM, BY_PAYSLIP))


# ---------------------------------------------------------------- parsing

def _text(el, path: str) -> str:
    if el is None:
        return ""
    found = el.find(path)
    return " ".join((found.text or "").split()) if found is not None and found.text else ""


def _date(el, path: str) -> dt.date | None:
    node = el.find(path) if el is not None else None
    if node is None:
        return None
    raw = _text(node, "{*}Dt") or _text(node, "{*}DtTm")[:10]
    try:
        return dt.date.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def _amount(el) -> tuple[Decimal, str] | None:
    if el is None or not (el.text or "").strip():
        return None
    try:
        return Decimal(el.text.strip()).quantize(ZERO), el.get("Ccy", "")
    except InvalidOperation:
        return None


def normalize_reference(ref: str) -> str:
    return re.sub(r"\s+", "", ref or "").upper()


def _party(tx, role: str) -> str:
    # camt.053.001.04: RltdPties/Dbtr/Nm, camt.053.001.08: RltdPties/Dbtr/Pty/Nm
    return _text(tx, f"{{*}}RltdPties/{{*}}{role}/{{*}}Nm") or _text(tx, f"{{*}}RltdPties/{{*}}{role}/{{*}}Pty/{{*}}Nm")


def parse(xml: bytes) -> Statement:
    """Parse a camt.052/053/054 file. Raises BankFileError for anything that is not one."""
    try:
        root = ET.fromstring(xml)
    except Exception as exc:  # defusedxml raises its own errors for entities/DTDs
        raise BankFileError(_("Die Datei ist keine gültige XML-Datei (%(error)s).", error=exc)) from exc
    containers = []
    for tag, kind, child in (("BkToCstmrStmt", "camt.053", "Stmt"), ("BkToCstmrDbtCdtNtfctn", "camt.054", "Ntfctn"),
                             ("BkToCstmrAcctRpt", "camt.052", "Rpt")):
        doc = root.find(f"{{*}}{tag}")
        if doc is not None:
            containers = [(kind, c) for c in doc.findall(f"{{*}}{child}")]
            break
    if not containers:
        raise BankFileError(_("Keine camt.052/053/054-Datei (Kontoauszug oder Gutschriftsanzeige im Format ISO 20022)."))

    kind = containers[0][0]
    lines: list[BankLine] = []
    ibans: set[str] = set()
    currency = ""
    starts, ends = [], []
    occurrences: Counter[str] = Counter()
    for __, c in containers:
        iban = normalize_reference(_text(c, "{*}Acct/{*}Id/{*}IBAN"))
        if iban:
            ibans.add(iban)
        currency = currency or _text(c, "{*}Acct/{*}Ccy")
        frm, to = _iso(_text(c, "{*}FrToDt/{*}FrDtTm")), _iso(_text(c, "{*}FrToDt/{*}ToDtTm"))
        starts += [frm] if frm else []
        ends += [to] if to else []
        for ntry in c.findall("{*}Ntry"):
            status = _text(ntry, "{*}Sts/{*}Cd") or _text(ntry, "{*}Sts")
            if status and status.upper() != "BOOK":
                continue  # pending or informational entries are not booked yet
            amt = _amount(ntry.find("{*}Amt"))
            if not amt:
                continue
            sign = -1 if _text(ntry, "{*}CdtDbtInd").upper() == "DBIT" else 1
            booked = _date(ntry, "{*}BookgDt") or _date(ntry, "{*}ValDt")
            if not booked:
                continue
            entry_ref = _text(ntry, "{*}AcctSvcrRef") or _text(ntry, "{*}NtryRef")
            entry_info = _text(ntry, "{*}AddtlNtryInf")
            txs = ntry.findall("{*}NtryDtls/{*}TxDtls")
            if not txs:
                lines.append(_line(len(lines), iban, booked, sign * amt[0], amt[1], "", entry_info, "", entry_ref, "",
                                   occurrences))
                continue
            for i, tx in enumerate(txs):
                tx_amt = (_amount(tx.find("{*}Amt")) or _amount(tx.find("{*}AmtDtls/{*}TxAmt/{*}Amt"))
                          or (amt if len(txs) == 1 else None))
                if not tx_amt:
                    continue
                tx_ind = _text(tx, "{*}CdtDbtInd").upper()
                tx_sign = (-1 if tx_ind == "DBIT" else 1) if tx_ind else sign
                ref = normalize_reference(_text(tx, "{*}RmtInf/{*}Strd/{*}CdtrRefInf/{*}Ref"))
                ustrd = " ".join(" ".join((u.text or "").split()) for u in tx.findall("{*}RmtInf/{*}Ustrd") if u.text)
                text = ustrd or _text(tx, "{*}AddtlTxInf") or entry_info
                party = _party(tx, "Dbtr" if tx_sign > 0 else "Cdtr")
                tx_ref = _text(tx, "{*}Refs/{*}AcctSvcrRef")
                uid = tx_ref or (f"{entry_ref}#{i}" if entry_ref and len(txs) > 1 else entry_ref)
                line = _line(len(lines), iban, booked, tx_sign * tx_amt[0], tx_amt[1], ref, text, party, uid,
                             _text(tx, "{*}Refs/{*}EndToEndId"), occurrences)
                other = "Dbtr" if tx_sign > 0 else "Cdtr"
                line.counter_iban = normalize_reference(_text(tx, f"{{*}}RltdPties/{{*}}{other}Acct/{{*}}Id/{{*}}IBAN"))
                lines.append(line)
    if len(ibans) > 1:
        raise BankFileError(_("Die Datei enthält mehrere Konten (%(ibans)s). Bitte pro Konto eine Datei importieren.",
                              ibans=", ".join(sorted(ibans))))
    return Statement(kind, next(iter(ibans), ""), lines, currency,
                     (min(starts) if starts else None, max(ends) if ends else None))


def _iso(raw: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(raw[:10]) if raw else None
    except ValueError:
        return None


def _line(index, iban, booked, amount, currency, ref, text, party, uid, e2e, occurrences: Counter) -> BankLine:
    content = ""
    if not uid:
        # No bank reference in the file: an id from the content alone, so the same payment in an
        # overlapping export (weekly and monthly statement) gets the same id. Identical lines (two equal
        # payments on one day) are told apart by counting them.
        content = "|".join([iban, booked.isoformat(), str(amount), ref, text, party, e2e])
        uid = _content_id("c:", content, occurrences[content])
        occurrences[content] += 1
    own_ref = "" if e2e.upper() == "NOTPROVIDED" else e2e
    return BankLine(index, uid[:80], iban, booked, amount, currency, ref, text[:200], party[:70], content,
                    own_ref[:35])


def _content_id(prefix: str, content: str, n: int) -> str:
    return prefix + hashlib.sha256(f"{content}|{n}".encode()).hexdigest()[:20]


# Older ledgers made the id of a line without bank reference from its content and its position
# in the file ("h:"). Those ids are still in the ledger: a line booked that way is found by trying
# every position up to this many lines.
LEGACY_SCAN = 5000


def _booked_by_position(lines: list[BankLine], known_refs: set[str]) -> Counter[str]:
    """How many lines of each content were booked under the old, position-based id."""
    old = {r for r in known_refs if r.startswith("h:")}
    found: Counter[str] = Counter()
    if not old:
        return found
    wanted = Counter(line.content for line in lines if line.content)
    for content, count in wanted.items():
        for i in range(LEGACY_SCAN):
            if _content_id("h:", content, i) in old:
                found[content] += 1
                if found[content] == count:
                    break
    return found


# ---------------------------------------------------------------- matching

def invoice_references(inv) -> set[str]:
    """Every reference a payment of this invoice can carry (SCOR and QR reference)."""
    refs = {normalize_reference(inv.reference)} if inv.reference else set()
    refs.add(qr_reference(inv.number))
    return refs


def _name_tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^\wäöüéèàç]+", text.lower()) if len(t) > 1}


def match(statement: Statement, invoices: list, known_refs: set[str], members: dict[str, dict],
          currency: str = "CHF", period_open=None, claims: list[DueClaim] = ()) -> list[Proposal]:
    """Propose an action for every line.

    ``invoices``: all ledger invoices; ``known_refs``: ``Ledger.bank_refs()``; ``members``: id -> member;
    ``period_open(date)`` raises when the date lies in a closed period; ``claims``: the approved
    expense claims, open or already paid.
    """
    by_ref: dict[str, object] = {}
    by_number: dict[str, object] = {}
    for inv in invoices:
        by_number[inv.number.upper()] = inv
        if not inv.cancelled:
            for ref in invoice_references(inv):
                by_ref[ref] = inv
    open_left = {inv.number: inv.open_amount for inv in invoices}
    by_position = _booked_by_position(statement.lines, known_refs)
    seen: set[str] = set()
    claims_by_id = {c.id: c for c in claims}
    # a claim named by its number on some line of the file is left to that line, not to amount + IBAN
    claims_taken: set[str] = set()
    claims_named = {c.id for ln in statement.lines if ln.amount < 0 for c in [_claim_by_number(ln, claims_by_id)] if c}
    out: list[Proposal] = []
    for line in statement.lines:
        p = Proposal(line, BOOKING)
        out.append(p)
        duplicate = line.uid in known_refs or line.uid in seen
        if not duplicate and by_position[line.content] > 0:  # booked before under its old id
            by_position[line.content] -= 1
            duplicate = True
        if duplicate:
            p.action = DUPLICATE
            p.notes.append(_("Bereits importiert."))
            continue
        seen.add(line.uid)
        if line.currency and line.currency != currency:
            p.action = BLOCKED
            p.notes.append(_("Währung %(ccy)s wird nicht unterstützt.", ccy=line.currency))
            continue
        if period_open:
            try:
                period_open(line.booked)
            except ValueError as exc:
                p.action = BLOCKED
                p.notes.append(str(exc))
                continue
        if line.amount < 0:
            _match_claim(p, claims_by_id, claims_taken, claims_named)
            continue  # else money paid out: the treasurer picks the expense account
        if line.amount == 0:
            continue

        inv, how = None, ""
        if line.reference and line.reference in by_ref:
            inv, how = by_ref[line.reference], BY_REFERENCE
        if inv is None:
            m = INVOICE_NO.search(line.text or "")
            if m:
                inv = by_number.get(f"R{m.group(1)}-{m.group(2)}")
                how = BY_NUMBER if inv else ""
        if inv is None and line.counterparty:
            names = _name_tokens(line.counterparty)
            candidates = [i for i in invoices if not i.cancelled and open_left.get(i.number, ZERO) == line.amount
                          and _member_named(members.get(i.member_id), names)]
            if len(candidates) == 1:
                inv, how = candidates[0], BY_AMOUNT
        if inv is None:
            continue
        if inv.cancelled:
            p.notes.append(_("Rechnung %(number)s ist storniert – bitte als Einnahme buchen oder zurückzahlen.",
                             number=inv.number))
            continue

        p.action, p.invoice, p.how = PAYMENT, inv, how
        left = open_left.get(inv.number, ZERO)
        if left <= 0:
            p.notes.append(_("Rechnung %(number)s ist bereits bezahlt. Doppelt bezahlt oder schon von Hand erfasst?",
                             number=inv.number))
            p.checked = False
        else:
            p.checked = True
            if line.amount < left:
                p.notes.append(_("Teilzahlung: es bleiben %(rest)s offen.", rest=f"{left - line.amount:.2f}"))
            elif line.amount > left:
                p.notes.append(_("Überzahlung um %(diff)s: wird dem Mitglied gutgeschrieben.",
                                 diff=f"{line.amount - left:.2f}"))
        open_left[inv.number] = left - line.amount
    return out


def _claim_by_number(line: BankLine, by_id: dict[str, DueClaim]) -> DueClaim | None:
    """The claim whose number is the line's end-to-end reference or stands in its text."""
    for text in (line.end_to_end, line.text):
        for m in CLAIM_NO.finditer(text or ""):
            c = by_id.get(f"{m.group(1).upper()}{m.group(2)}-{m.group(3)}")
            if c:
                return c
    return None


def _claim_for(line: BankLine, by_id: dict[str, DueClaim], taken: set[str],
               named: set[str]) -> tuple[DueClaim | None, str]:
    c = _claim_by_number(line, by_id)
    if c:
        return c, BY_CLAIM if c.module == "expenses" else BY_PAYSLIP
    if line.counter_iban:
        # the same member's claims with the same amount are interchangeable: the oldest first
        same = sorted((c for c in by_id.values() if not c.paid and c.id not in taken and c.id not in named
                       and c.iban == line.counter_iban and c.amount == -line.amount), key=lambda c: c.id)
        if same:
            return same[0], BY_IBAN
    return None, ""


def _match_claim(p: Proposal, by_id: dict[str, DueClaim], taken: set[str], named: set[str]) -> None:
    """Money paid out: the payment of an approved expense claim or of a payslip?"""
    c, how = _claim_for(p.line, by_id, taken, named)
    if c is None:
        return
    claim = c.module == "expenses"
    if c.paid:
        p.notes.append(_("Spesen %(id)s sind bereits als ausbezahlt gebucht (Beleg %(txn)s): diese Zeile nicht "
                         "nochmals buchen.", id=c.id, txn=c.paid) if claim else
                       _("Die Lohnabrechnung %(id)s ist bereits als ausbezahlt gebucht (Beleg %(txn)s): diese Zeile "
                         "nicht nochmals buchen.", id=c.id, txn=c.paid))
    elif c.amount != -p.line.amount:
        p.notes.append(_("Spesen %(id)s erkannt, aber der Betrag weicht ab (%(amount)s genehmigt): bitte prüfen "
                         "und von Hand buchen.", id=c.id, amount=f"{c.amount:.2f}") if claim else
                       _("Lohnabrechnung %(id)s erkannt, aber der Betrag weicht ab (Auszahlung %(amount)s): bitte "
                         "prüfen und von Hand buchen.", id=c.id, amount=f"{c.amount:.2f}"))
    elif c.id in taken:
        p.notes.append(_("Spesen %(id)s kommen in dieser Datei mehrmals vor.", id=c.id) if claim else
                       _("Die Lohnabrechnung %(id)s kommt in dieser Datei mehrmals vor.", id=c.id))
    else:
        p.action, p.claim, p.how, p.checked = CLAIM, c, how, True
        taken.add(c.id)


def _member_named(member: dict | None, names: set[str]) -> bool:
    if not member:
        return False
    first = _name_tokens(member.get("first_name", ""))
    last = _name_tokens(member.get("last_name", ""))
    return bool(first and last and first <= names and last <= names)
