"""pain.001 payment file (ISO 20022 credit transfer) for the Swiss e-banking.

Swiss Payment Standards (SPS) 2022 and later: ``pain.001.001.09``. One payment group (``PmtInf``)
from the association's account, one transfer (``CdtTrfTxInf``) per payout (an expense claim of the
``expenses`` module, a payslip of ``employment``) with the payee's IBAN, the claim or payslip number
as end-to-end reference and a short text. Addresses are structured (street,
number, postcode, town, country), as the SPS require since November 2025.

Each transfer is booked on its own (``BtchBookg`` false), so the bank statement has one line per
payout with its end-to-end reference, and the bank import recognises and books the payments.

The e-banking reads the file and shows the payments for release; nothing is paid by Zäme itself.
Standard library only (``xml.etree``).
"""

from __future__ import annotations

import datetime as dt
import re
import secrets
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from decimal import Decimal

from stdnum import iban as std_iban

from . import qr
from .errors import UserError
from .i18n import _

NS = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"
# what the SPS allow in text fields: Latin letters incl. accents, digits and common punctuation
_NOT_ALLOWED = re.compile(r"[^A-Za-z0-9 .,:'+\-/()?!\"#%&*;<>÷=@_$£\[\]{}\\`´~àáâäçèéêëìíîïñòóôöùúûüýßÀÁÂÄÇÈÉÊËÌÍÎÏÒÓÔÖÙÚÛÜÑ]")


@dataclass
class Party:
    name: str
    iban: str
    street: str = ""
    house_no: str = ""
    postcode: str = ""
    city: str = ""
    country: str = "CH"


@dataclass
class Transfer:
    ref: str               # end-to-end id: the claim or payslip number
    amount: Decimal
    creditor: Party
    text: str = ""


@dataclass
class PaymentFile:
    debtor: Party
    execution: dt.date
    currency: str
    transfers: list[Transfer] = field(default_factory=list)
    msg_id: str = ""
    created: dt.datetime | None = None


def clean(text: str, limit: int) -> str:
    """Text as the SPS allow it: no control characters, other unusual characters as '.', cut to ``limit``."""
    text = " ".join(str(text or "").split())
    return _NOT_ALLOWED.sub(".", text)[:limit].strip()


def _el(parent, tag: str, text: str | None = None, **attrs) -> ET.Element:
    e = ET.SubElement(parent, tag, attrs)
    if text is not None:
        e.text = text
    return e


COUNTRY = re.compile(r"[A-Z]{2}")


def country_code(value: str) -> str:
    """The ISO 3166 country code as the SPS want it (``CH`` when empty), or a ValueError: a name like
    "Schweiz" is never cut to "SC"."""
    code = (value or "").strip().upper() or "CH"
    if not COUNTRY.fullmatch(code):
        raise ValueError(f"invalid country code {value!r}")
    return code


def _address(parent, p: Party) -> None:
    city = clean(p.city, 35)
    if not city:
        return  # optional for payments to an IBAN; when given, town and country are required
    country = country_code(p.country)
    street, house_no, postcode = clean(p.street, 70), clean(p.house_no, 16), clean(p.postcode, 16)
    adr = _el(parent, "PstlAdr")
    if street:   # only fields with text: an empty element breaks the schema (minLength 1)
        _el(adr, "StrtNm", street)
        if house_no:
            _el(adr, "BldgNb", house_no)
    if postcode:
        _el(adr, "PstCd", postcode)
    _el(adr, "TwnNm", city)
    _el(adr, "Ctry", country)


def _agent(parent, iban: str) -> None:
    """The debtor's bank: for a Swiss or Liechtenstein IBAN its bank number (IID), which the SPS
    accept instead of a BIC."""
    fin = _el(_el(parent, "DbtrAgt"), "FinInstnId")
    if iban[:2] in ("CH", "LI"):
        clr = _el(fin, "ClrSysMmbId")
        _el(_el(clr, "ClrSysId"), "Cd", "CHBCC")
        _el(clr, "MmbId", iban[4:9])
    else:
        _el(_el(fin, "Othr"), "Id", "NOTPROVIDED")


def build(pf: PaymentFile) -> bytes:
    created = pf.created or dt.datetime.now().replace(microsecond=0)
    msg_id = clean(pf.msg_id or f"ZAEME-{created:%Y%m%d%H%M%S}-{secrets.token_hex(3).upper()}", 35)
    total = sum((t.amount for t in pf.transfers), Decimal("0.00"))
    count = str(len(pf.transfers))
    doc = ET.Element("Document", xmlns=NS)
    root = _el(doc, "CstmrCdtTrfInitn")
    hdr = _el(root, "GrpHdr")
    _el(hdr, "MsgId", msg_id)
    _el(hdr, "CreDtTm", created.isoformat())
    _el(hdr, "NbOfTxs", count)
    _el(hdr, "CtrlSum", f"{total:.2f}")
    _el(_el(hdr, "InitgPty"), "Nm", clean(pf.debtor.name, 70))
    inf = _el(root, "PmtInf")
    _el(inf, "PmtInfId", clean(f"{msg_id[:31]}-1", 35))
    _el(inf, "PmtMtd", "TRF")
    _el(inf, "BtchBookg", "false")   # one statement line per claim: the bank import can match each
    _el(inf, "NbOfTxs", count)
    _el(inf, "CtrlSum", f"{total:.2f}")
    _el(_el(inf, "ReqdExctnDt"), "Dt", pf.execution.isoformat())
    dbtr = _el(inf, "Dbtr")
    _el(dbtr, "Nm", clean(pf.debtor.name, 70))
    _address(dbtr, pf.debtor)
    _el(_el(_el(inf, "DbtrAcct"), "Id"), "IBAN", pf.debtor.iban)
    _agent(inf, pf.debtor.iban)
    for t in pf.transfers:
        tx = _el(inf, "CdtTrfTxInf")
        pid = _el(tx, "PmtId")
        _el(pid, "InstrId", clean(t.ref, 35))
        _el(pid, "EndToEndId", clean(t.ref, 35))
        _el(_el(tx, "Amt"), "InstdAmt", f"{t.amount:.2f}", Ccy=pf.currency)
        cdtr = _el(tx, "Cdtr")
        _el(cdtr, "Nm", clean(t.creditor.name, 70))
        _address(cdtr, t.creditor)
        _el(_el(_el(tx, "CdtrAcct"), "Id"), "IBAN", t.creditor.iban)
        if t.text:
            _el(_el(tx, "RmtInf"), "Ustrd", clean(t.text, 140))
    ET.indent(doc)
    return ET.tostring(doc, encoding="UTF-8", xml_declaration=True)


# ---------------------------------------------------------------- shared by the modules that pay out
def normalize_iban(value: str) -> str:
    """The IBAN without spaces in capitals, or a user error."""
    iban = re.sub(r"\s+", "", value or "").upper()
    if not std_iban.is_valid(iban):
        raise UserError(_("Ungültige IBAN"))
    return iban


def format_iban(iban: str) -> str:
    return " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))


def iban_ok(value: str) -> bool:
    try:
        normalize_iban(value)
        return True
    except UserError:
        return False


def debtor_accounts(settings: dict) -> list[dict]:
    """The association's own IBANs that can pay (no QR-IBAN), with the money account they belong to."""
    seen: dict[str, str | None] = {}
    for raw, account in list((settings.get("bank_accounts") or {}).items()) + [(settings.get("iban", ""), None)]:
        try:
            iban = normalize_iban(str(raw))
        except UserError:
            continue
        if iban[:2] in ("CH", "LI") and qr.is_qr_iban(iban):
            continue
        if iban not in seen or (account and not seen[iban]):
            seen[iban] = account or None
    return [{"iban": format_iban(k), "account": v} for k, v in seen.items()]


def problem(settings: dict) -> str | None:
    """Why no payment file can be made with these settings (translated), or None."""
    if settings.get("currency", "CHF") not in ("CHF", "EUR"):
        return _("Zahlungsdateien gibt es nur in CHF oder EUR.")
    if not str(settings.get("city") or "").strip():
        return _("Für die Zahlungsdatei fehlt in den Einstellungen die Adresse des Vereins.")
    try:
        country_code(str(settings.get("country") or ""))
    except ValueError:
        return _("Für die Zahlungsdatei braucht das Land des Vereins in den Einstellungen einen zweistelligen Code (z.B. CH).")
    return None


def debtor_iban(value: str) -> str:
    """The IBAN the payments go out of, checked: a QR-IBAN only receives."""
    iban = normalize_iban(value)
    if iban[:2] in ("CH", "LI") and qr.is_qr_iban(iban):
        raise UserError(_("Das ist eine QR-IBAN; für Zahlungen bitte die normale IBAN des Kontos angeben."))
    return iban


def debtor(settings: dict, iban: str) -> Party:
    return Party(settings.get("name", ""), iban, settings.get("street", ""), settings.get("house_no", ""),
                 settings.get("postcode", ""), settings.get("city", ""), settings.get("country") or "CH")
