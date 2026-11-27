"""Swiss QR-bill (QR-Rechnung) generation via the `qrbill` package.

* Regular IBAN  -> creditor reference (SCOR, ISO 11649 "RF..").
* QR-IBAN (IID 30000-31999) -> QR reference (QRR, 27 digits, mod-10 recursive).
"""

from __future__ import annotations

import io

from stdnum import iban as std_iban
from .errors import UserError
from .i18n import _, get_lang
from .util import qr_reference

REQUIRED = ("name", "postcode", "city", "iban")


def validate_iban(iban: str) -> str:
    iban = iban.replace(" ", "").upper()
    if not std_iban.is_valid(iban):
        raise UserError(_("Ungültige IBAN"))
    if iban[:2] not in ("CH", "LI"):
        raise UserError(_("Für QR-Rechnungen ist eine IBAN aus der Schweiz oder Liechtenstein nötig"))
    return iban


def is_qr_iban(iban: str) -> bool:
    iid = int(iban[4:9]) if iban[4:9].isdigit() else 0
    return 30000 <= iid <= 31999


def problem(cfg: dict) -> str | None:
    missing = [k for k in REQUIRED if not str(cfg.get(k) or "").strip()]
    if missing:
        return _("Für QR-Rechnungen fehlen in den Einstellungen: %(fields)s", fields=", ".join(missing))
    try:
        validate_iban(cfg["iban"])
    except ValueError as exc:
        return str(exc)
    if cfg.get("currency", "CHF") not in ("CHF", "EUR"):
        return _("QR-Rechnungen gibt es nur in CHF oder EUR.")
    return None


def ready(cfg: dict) -> bool:
    return problem(cfg) is None


def payment_reference(cfg: dict, inv) -> str:
    """The reference printed on the QR bill: QR reference for a QR-IBAN, otherwise SCOR."""
    iban = str(cfg.get("iban") or "").replace(" ", "").upper()
    return qr_reference(inv.number) if iban and is_qr_iban(iban) else inv.reference


def _address(name: str, d: dict) -> dict:
    return {"name": name[:70], "street": d.get("street", "")[:70], "house_num": d.get("house_no", "")[:16],
            "pcode": d.get("postcode", "")[:16], "city": d.get("city", "")[:35],
            "country": str(d.get("country") or "CH").strip()[:2].upper()}


def bill_svg(cfg: dict, inv, member: dict | None) -> str:
    from qrbill import QRBill

    err = problem(cfg)
    if err:
        raise UserError(err)
    iban = validate_iban(cfg["iban"])
    ref = payment_reference(cfg, inv)
    debtor = None
    if member and member.get("postcode") and member.get("city"):
        name = f"{member.get('first_name', '')} {member.get('last_name', '')}".strip()
        debtor = _address(name, member)

    def make(debtor):
        return QRBill(
            account=iban,
            creditor=_address(cfg["name"], cfg),
            debtor=debtor,
            amount=f"{inv.open_amount:.2f}" if inv.open_amount > 0 else None,
            currency=cfg.get("currency", "CHF"),
            reference_number=ref,
            additional_information=f"{inv.text} ({inv.number})"[:140],
            language=get_lang(),
            top_line=False,
        )

    try:
        bill = make(debtor)
    except ValueError:
        if debtor is None:
            raise
        # an address the QR standard rejects (e.g. an unknown country code) must not stop a whole
        # print run: the debtor field is optional, the payer then fills it in
        bill = make(None)
    buf = io.StringIO()
    bill.as_svg(buf)
    return buf.getvalue()
