"""Expense claims (Spesen) and work bills: someone pays something for the association, or works for
it, and gets the money from it.

A claim is of a member or of an external person (a member record with the status ``external``:
someone who works for the association or lent it money, with a login but no membership). Its
``kind`` is ``expense`` (money spent, with the receipt) or ``work`` (work done: hours × rate or an
amount, the person's own bill attached if there is one). Paying for work of someone who is not
self-employed is a wage under the AHV: the submitter says whether they are (``self_employed``), and
the treasurer is warned otherwise (``WORK_WAGE_HINT``; payroll is the module ``employment``).

1. The member submits a claim with amount, date, text and the receipt (``submit``). It is stored
   as ``expenses/<id>.yaml`` (id ``S2026-0001``), the receipt as a voucher under
   ``documents/<year>/expenses/`` (photos made small first, like every receipt).
2. The treasurer approves it (``approve``): one booking *expense account / what the association
   owes the member* (``Liabilities:2000-…:<member id>``) with the receipt as its voucher, or rejects
   it with a reason (``reject``), which books nothing. Until then the member can withdraw it
   (``withdraw``), which books nothing either; the file and its receipt stay.
   The approval can put the expense on a project (``core/projects.py``, the tag ``#projekt-<key>``).
3. Paying it (``pay``) books *owed to the member / bank*. A pain.001 payment file for the
   e-banking takes all approved, unpaid claims (``core/pain001.py``); the bank import recognises the
   payments in the statement afterwards and books them the same way (``modules/bank``).

As with invoices, whether a claim is paid comes from the ledger, never from the claim file: the
approval booking carries ``kind: claim``, the payment ``kind: claim-payment``, both with
``claim: <id>``. A reversed approval makes the claim ``storniert``; a reversed payment makes it
unpaid again. Nothing is ever deleted (Art. 957a OR, 10 years of vouchers).
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from decimal import Decimal

from stdnum import iban as std_iban

from ...core import i18n, images, projects
from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.ledger import Ledger, LedgerError
from ...core.members import full_name
from ...core.repo import DataRepo
from ...core.util import parse_date, safe_filename, to_money

DIR = "expenses"
ID = re.compile(r"^S(\d{4})-(\d{4,6})$")
RECEIPT_TYPES = {"pdf", "png", "jpg", "jpeg", "heic", "heif", "webp"}   # HEIC: refused by images.shrink() with its own message
MAX_RECEIPT = 15 * 1024 * 1024
MAX_AMOUNT = Decimal("100000.00")
TEXT_MAX = 200
REASON_MAX = 500
MAX_HOURS = Decimal("1000")
MAX_RATE = Decimal("1000.00")

EXPENSE, WORK = "expense", "work"
KINDS = {EXPENSE: N_("Spesen"), WORK: N_("Arbeit")}

# status keys (German, translated for display; also the CSS classes s-…)
SUBMITTED, APPROVED, PAID, REJECTED, CANCELLED = "eingereicht", "genehmigt", "bezahlt", "abgelehnt", "storniert"
WITHDRAWN = "zurückgezogen"
STATUSES = [N_("eingereicht"), N_("genehmigt"), N_("bezahlt"), N_("abgelehnt"), N_("storniert"), N_("zurückgezogen")]


class ClaimError(UserError):
    pass


@dataclass
class Claim:
    id: str
    member_id: str
    date: dt.date
    amount: Decimal
    text: str
    receipt: str
    status: str
    record: dict
    txn_id: str = ""            # the approval booking
    payment_id: str = ""        # the payment booking that is not reversed
    self_paid: bool = False     # that payment was booked by a login of the claim's own member
    project: str | None = None  # the project of the approval booking
    kind: str = EXPENSE

    @property
    def work(self) -> bool:
        return self.kind == WORK

    @property
    def payable(self) -> bool:
        """Approved and not paid yet: goes into the payment file."""
        return self.status == APPROVED


def normalize_iban(value: str) -> str:
    """The IBAN without spaces in capitals, or a user error."""
    iban = re.sub(r"\s+", "", value or "").upper()
    if not std_iban.is_valid(iban):
        raise ClaimError(_("Ungültige IBAN"))
    return iban


def format_iban(iban: str) -> str:
    return " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))


def _path(claim_id: str) -> str:
    if not ID.match(claim_id or ""):
        raise ClaimError(_("Spesenabrechnung %(id)s nicht gefunden", id=str(claim_id)[:20]))
    return f"{DIR}/{claim_id}.yaml"


def records(repo: DataRepo) -> list[dict]:
    out = []
    for p in repo.data_files(DIR, pattern="S*"):
        if ID.match(p.stem):
            rec = repo.read_data(DIR, p.name)
            if isinstance(rec, dict):
                out.append(rec)
    return out


def next_id(repo: DataRepo, year: int) -> str:
    prefix = f"S{year}-"
    nums = [int(r["id"][len(prefix):]) for r in records(repo) if str(r.get("id", "")).startswith(prefix)]
    return f"{prefix}{(max(nums) + 1) if nums else 1:04d}"


def _bookings(ledger: Ledger) -> dict[str, dict[str, list]]:
    """claim id -> {"claim": [txns], "claim-payment": [txns]} (reversals left out)."""
    out: dict[str, dict[str, list]] = {}
    for t in ledger.transactions():
        if t.kind in ("claim", "claim-payment") and t.meta.get("claim"):
            out.setdefault(str(t.meta["claim"]), {"claim": [], "claim-payment": []})[t.kind].append(t)
    return out


def _claim(rec: dict, booked: dict[str, list] | None) -> Claim:
    booked = booked or {"claim": [], "claim-payment": []}
    approval = next((t for t in booked["claim"]), None)
    payment = next((t for t in booked["claim-payment"] if not t.reversed_by), None)
    if rec.get("status") == "rejected":
        status = REJECTED
    elif rec.get("status") == "withdrawn":
        status = WITHDRAWN
    elif approval is None:
        status = SUBMITTED
    elif approval.reversed_by:
        status = CANCELLED
    elif payment is not None:
        status = PAID
    else:
        status = APPROVED
    return Claim(rec["id"], rec.get("member", ""), parse_date(rec.get("date")) or dt.date.min,
                 to_money(rec.get("amount", "0")), rec.get("text", ""), rec.get("receipt", ""), status, rec,
                 approval.id if approval else "", payment.id if payment else "",
                 bool(payment and str(payment.meta.get("self_paid", "")).lower() == "true"),
                 approval.project if approval else None, WORK if rec.get("kind") == WORK else EXPENSE)


def claims(repo: DataRepo, ledger: Ledger, member_id: str | None = None) -> list[Claim]:
    """All claims (or one member's), newest first, with their status from the ledger."""
    booked = _bookings(ledger)
    out = [_claim(r, booked.get(r.get("id", ""))) for r in records(repo)
           if r.get("id") and (member_id is None or r.get("member") == member_id)]
    return sorted(out, key=lambda c: (c.record.get("submitted", ""), c.id), reverse=True)


def get(repo: DataRepo, ledger: Ledger, claim_id: str) -> Claim:
    rec = repo.read_data(_path(claim_id))
    if not isinstance(rec, dict):
        raise ClaimError(_("Spesenabrechnung %(id)s nicht gefunden", id=claim_id))
    return _claim(rec, _bookings(ledger).get(claim_id))


def _check_receipt(filename: str, data: bytes) -> str:
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    if ext not in RECEIPT_TYPES:
        raise ClaimError(_("Bitte die Quittung als PDF oder Foto (JPG, PNG, WebP) hochladen."))
    if not data:
        raise ClaimError(_("Die Quittung fehlt."))
    if len(data) > MAX_RECEIPT:
        raise ClaimError(_("Datei zu gross (max. 15 MB)"))
    return ext


def prepare_receipt(filename: str, data: bytes) -> tuple[bytes, str]:
    """Check the receipt and make a photo small: ``(data, ext)`` as it will be stored. Decoding a
    photo takes a while, so the API calls this before ``repo.write()`` and passes it to ``submit``."""
    return images.shrink(data, _check_receipt(filename, data))


def _decimal(value, label: str, maximum: Decimal) -> Decimal | None:
    """An optional positive number from a form ("1.5", "1,5", "1'200"), or a user error."""
    text = str(value or "").strip().replace("'", "").replace("’", "").replace(",", ".")
    if not text:
        return None
    try:
        number = Decimal(text)
    except ArithmeticError:
        raise ClaimError(_("Ungültige Zahl im Feld %(field)s", field=_(label))) from None
    if not number.is_finite() or number <= 0 or number > maximum or number != number.quantize(Decimal("0.01")):
        raise ClaimError(_("Ungültige Zahl im Feld %(field)s", field=_(label)))
    return number


def work_amount(hours, rate, amount) -> tuple[Decimal, Decimal | None, Decimal | None]:
    """``(amount, hours, rate)`` of a work bill: the amount as typed (an agreed lump sum, the hours
    then only say how long it took), or hours × rate when the amount is empty."""
    h = _decimal(hours, N_("Stunden"), MAX_HOURS)
    r = _decimal(rate, N_("Stundenansatz"), MAX_RATE)
    if str(amount or "").strip():
        return to_money(amount), h, r
    if r is None:
        raise ClaimError(_("Bitte einen Betrag oder Stunden und Stundenansatz angeben."))
    if h is None:
        raise ClaimError(_("Bitte die Stunden angeben."))
    return to_money(h * r), h, r


def submit(repo: DataRepo, member: dict, *, date, amount, text: str, filename: str, data: bytes,
           user: str, prepared: tuple[bytes, str] | None = None, kind: str = EXPENSE,
           hours="", rate="", self_employed: bool = False) -> dict:
    """Store a new claim with its receipt (inside ``repo.write``). Books nothing yet.

    ``kind``: ``expense`` needs the receipt; ``work`` (hours × ``rate`` or ``amount``) takes the
    person's own bill if there is one, else the claim file is the voucher (who, what, how long).
    ``prepared``: the result of ``prepare_receipt(filename, data)``, made before the write lock."""
    if kind not in KINDS:
        raise ClaimError(_("Unbekannte Art der Abrechnung"))
    day = parse_date(date)
    if not day:
        raise ClaimError(_("Datum fehlt"))
    if day > dt.date.today():
        raise ClaimError(_("Das Datum der Ausgabe liegt in der Zukunft.") if kind == EXPENSE
                         else _("Das Datum der Arbeit liegt in der Zukunft."))
    hours_ = rate_ = None
    if kind == WORK:
        value, hours_, rate_ = work_amount(hours, rate, amount)
    else:
        value = to_money(amount)
    if value <= 0:
        raise ClaimError(_("Betrag muss grösser als 0 sein"))
    if value > MAX_AMOUNT:
        raise ClaimError(_("Betrag zu gross"))
    text = " ".join((text or "").split())
    if not text:
        raise ClaimError(_("Bitte beschreiben, wofür das Geld ausgegeben wurde.") if kind == EXPENSE
                         else _("Bitte beschreiben, welche Arbeit gemacht wurde."))
    if len(text) > TEXT_MAX:
        raise ClaimError(_("Text zu lang (max. %(n)s Zeichen)", n=TEXT_MAX))
    has_file = bool(filename or data)
    if kind == EXPENSE or has_file:
        ext = _check_receipt(filename, data)
        small, new_ext = prepared or prepare_receipt(filename, data)
    claim_id = next_id(repo, day.year)
    if kind == EXPENSE or has_file:
        name = safe_filename(filename)
        if new_ext != ext:
            name = name.rsplit(".", 1)[0] + "." + new_ext
    else:
        name, ext = "arbeit.pdf", "pdf"
        new_ext = ext
    receipt = f"documents/{day.year}/expenses/{claim_id}_{name}"
    rec = {"id": claim_id, "member": member["id"], "date": day.isoformat(), "amount": f"{value:.2f}",
           "text": text, "receipt": receipt, "status": "submitted",
           "submitted": dt.datetime.now().isoformat(timespec="seconds"), "submitted_by": user}
    if kind == WORK:
        rec.update(kind=WORK, self_employed=bool(self_employed))
        if hours_ is not None:
            rec["hours"] = f"{hours_:f}"
        if rate_ is not None:
            rec["rate"] = f"{rate_:.2f}"
    if new_ext != ext:
        rec["receipt_name"] = filename[:200]   # the photo was made smaller
    if kind == WORK and not has_file:
        rec["generated"] = True               # the work report below is the voucher
        # one page with the claim number, so made here, under the write lock (unlike photos: fast)
        small = work_report(repo.settings, member, rec)
    dest = repo.file(receipt)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(small)
    repo.write_data(_path(claim_id), rec)
    return rec


def work_report(cfg: dict, member: dict, rec: dict) -> bytes:
    """The voucher of a work bill without the person's own bill: who worked, when, what, how long,
    for how much, as submitted (a one-page PDF; Art. 957a OR)."""
    from ...core import pdf
    from ...core.util import fmt_money

    with i18n.using(cfg.get("language")):
        lines = [_("Von: %(name)s (%(id)s)", name=full_name(member), id=member["id"]),
                 _("Datum der Arbeit: %(date)s", date=rec["date"]),
                 _("Arbeit: %(text)s", text=rec["text"])]
        if rec.get("hours"):
            lines.append(_("Stunden: %(hours)s", hours=rec["hours"]))
        if rec.get("rate"):
            lines.append(_("Stundenansatz: %(rate)s", rate=fmt_money(Decimal(rec["rate"]), cfg.get("currency", "CHF"))))
        lines += [_("Betrag: %(amount)s", amount=fmt_money(Decimal(rec["amount"]), cfg.get("currency", "CHF"))),
                  _("Selbständig erwerbend: %(answer)s", answer=_("ja") if rec.get("self_employed") else _("nein")), "",
                  _("Eingereicht am %(when)s von %(user)s.", when=rec["submitted"].replace("T", " "), user=rec["submitted_by"])]
        letter = pdf.TextLetter(title=_("Arbeitsrapport %(id)s", id=rec["id"]), text="\n".join(lines),
                                language=cfg.get("language"), date=parse_date(rec["submitted"][:10]))
    return pdf.render_text(cfg, [letter])


def _open_claim(claim: Claim) -> None:
    if claim.status != SUBMITTED:
        raise ClaimError(_("Die Spesenabrechnung %(id)s ist schon erledigt (%(status)s).",
                           id=claim.id, status=_(claim.status)))


def approve(repo: DataRepo, ledger: Ledger, claim: Claim, member: dict | None, *, account: str,
            date=None, user: str, own: bool = False, project: str = "") -> str:
    """Book the approved claim: expense to what the association owes the member; returns the voucher id.

    ``own``: the treasurer approves their own claim. Allowed (small associations have one treasurer),
    but flagged in the claim and the booking for the auditors, as it was when it was decided.
    ``project``: the key of an active project of the settings, or "" for none."""
    _open_claim(claim)
    acc = ledger.account(account or "")
    if not acc or acc.root != "Expenses" or acc.closed:
        raise ClaimError(_("Bitte ein Aufwandkonto wählen."))
    tags = projects.tags(repo.settings, project)
    day = parse_date(date) or claim.date
    name = full_name(member) or claim.member_id
    payable = ledger.payable_account(claim.member_id, name)
    ledger.load(fresh=True)   # the member's account may just have been opened
    txn_id = ledger.book(day, booking_text(claim),
                         [(acc.name, claim.amount), (payable, -claim.amount)], payee=name,
                         meta={"kind": "claim", "claim": claim.id, "member": claim.member_id,
                               "document": claim.receipt, "user": user,
                               **({"self_approved": "true"} if own else {})}, tags=tags)
    rec = dict(claim.record, status="approved", decided=dt.datetime.now().isoformat(timespec="seconds"),
               decided_by=user, account=acc.name, txn=txn_id, **({"self_approved": True} if own else {}))
    repo.write_data(_path(claim.id), rec)
    return txn_id


def booking_text(claim: Claim) -> str:
    """The text of the approval booking and of the bank transfer."""
    if claim.work:
        return _("Arbeit %(id)s: %(text)s", id=claim.id, text=claim.text)
    return _("Spesen %(id)s: %(text)s", id=claim.id, text=claim.text)


def work_total(claims_: list[Claim], member_id: str, year: int) -> Decimal:
    """What a person billed for work in a calendar year (not rejected, withdrawn or cancelled):
    shown next to the AHV hint, as the CHF 2'500 limit counts per year."""
    return sum((c.amount for c in claims_ if c.work and c.member_id == member_id and c.date.year == year
                and c.status in (SUBMITTED, APPROVED, PAID)), Decimal("0"))


def wage_hint(claim: Claim) -> str | None:
    """For the treasurer: work of someone who is not self-employed is a wage (AHV)."""
    if not claim.work or claim.record.get("self_employed"):
        return None
    return _(WORK_WAGE_HINT)


WORK_WAGE_HINT = N_("Die Person ist nicht selbständig erwerbend. Was der Verein ihr für Arbeit bezahlt, ist "
                    "dann Lohn: bis CHF 2'500 im Jahr werden AHV-Beiträge nur auf ihren Wunsch abgerechnet, "
                    "darüber über die Lohnbuchhaltung (Modul «Anstellungen & Löhne»). Die Grenze gilt nicht, "
                    "wenn der Verein Tanz- oder Theaterproduktionen, ein Orchester oder eine Schule im "
                    "künstlerischen Bereich betreibt. Im Zweifel bei der Ausgleichskasse fragen.")


def reject(repo: DataRepo, claim: Claim, *, reason: str, user: str) -> None:
    _open_claim(claim)
    reason = " ".join((reason or "").split())
    if not reason:
        raise ClaimError(_("Bitte einen Grund angeben; das Mitglied sieht ihn."))
    if len(reason) > REASON_MAX:
        raise ClaimError(_("Text zu lang (max. %(n)s Zeichen)", n=REASON_MAX))
    rec = dict(claim.record, status="rejected", decided=dt.datetime.now().isoformat(timespec="seconds"),
               decided_by=user, reason=reason)
    repo.write_data(_path(claim.id), rec)


def withdraw(repo: DataRepo, claim: Claim, *, user: str) -> None:
    """The member takes back a claim that is not decided yet. Books nothing; the claim file and the
    receipt stay (the claim shows as withdrawn, its number is not given again)."""
    _open_claim(claim)
    rec = dict(claim.record, status="withdrawn", withdrawn=dt.datetime.now().isoformat(timespec="seconds"),
               withdrawn_by=user)
    repo.write_data(_path(claim.id), rec)


def open_claims(repo: DataRepo, ledger: Ledger) -> tuple[list[Claim], list[Claim]]:
    """``(submitted, payable)``: the claims waiting for a decision, and the approved ones not paid yet."""
    items = claims(repo, ledger)
    return [c for c in items if c.status == SUBMITTED], [c for c in items if c.payable]


def pay(ledger: Ledger, items: list[Claim], *, date, money_account: str, user: str,
        member_id: str | None = None, meta: dict | None = None) -> list[str]:
    """Book the payment of approved claims (one booking each); returns the voucher ids. A payment of
    the paying user's own claim (``member_id``) is flagged ``self_paid`` for the auditors.
    ``meta``: added to every booking (the bank import: ``bank_ref`` and the statement as ``document``)."""
    if not items:
        raise ClaimError(_("Keine Spesen ausgewählt."))
    if money_account not in {a.name for a in ledger.money_accounts()}:
        raise LedgerError(_("Bitte ein Geldkonto wählen."))
    day = parse_date(date) or dt.date.today()
    for c in items:
        if not c.payable:
            raise ClaimError(_("Die Spesenabrechnung %(id)s ist nicht zur Zahlung offen (%(status)s).",
                               id=c.id, status=_(c.status)))
    ids = []
    with ledger.batch():
        for c in items:
            payable = ledger.payable_account(c.member_id, create=False)
            ids.append(ledger.book(day, _("Auszahlung Arbeit %(id)s", id=c.id) if c.work else _("Auszahlung Spesen %(id)s", id=c.id),
                                   [(payable, c.amount), (money_account, -c.amount)],
                                   meta={**(meta or {}), "kind": "claim-payment", "claim": c.id,
                                         "member": c.member_id, "user": user,
                                         **({"self_paid": "true"} if member_id and c.member_id == member_id
                                            else {})}))
    return ids


def personal_data(repo: DataRepo, member_id: str) -> list[dict]:
    """The member's claims as stored, for the personal data export (Art. 25 DSG)."""
    return [r for r in records(repo) if member_id and r.get("member") == member_id]
