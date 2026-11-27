"""Reminders (Mahnwesen): which open invoices are due for a reminder, and sending one.

Levels come from the settings (``reminders.levels``); each level says how many days after the
(last) due date it applies and which fee it adds. A reminder is

* an event ``reminder`` in the event log (invoice, member, level, new due date, batch), and
* if the level has a fee, a ``charge`` booking on the invoice (so the fee is part of the open
  amount, paid through the same QR reference, and shows in the accounts as other income),

both in one commit. Letters are reproduced from the events at any time; the worker also archives
each letter once as sent (``modules/invoices/archive.py``, ``letters(..., as_sent=True)``).

Swiss law has no statutory dunning steps. Reminder fees must be agreed (statutes or the
membership conditions); default interest (Art. 104 OR) is not charged automatically.
"""

from __future__ import annotations

import datetime as dt
import dataclasses
import secrets
from dataclasses import dataclass
from decimal import Decimal

from ...core import events, i18n
from ...core.i18n import N_, _
from ...core.ledger import ZERO, Invoice, Ledger
from ...core.members import Members
from ...core.pdf import Letter, letter_language, sort_key
from ...core.repo import DataRepo
from ...core.util import fmt_date, parse_date, to_money

DEFAULT_PAY_DAYS = 20
DEFAULT_LEVELS = [
    {"after_days": 10, "fee": "0.00"},
    {"after_days": 20, "fee": "5.00"},
    {"after_days": 20, "fee": "10.00"},
]
DEFAULT_TITLES = [N_("Zahlungserinnerung"), N_("1. Mahnung"), N_("2. Mahnung"), N_("Letzte Mahnung")]
DEFAULT_TEXTS = [
    N_("Vielleicht ist es dir entgangen: Die Rechnung vom %(date)s ist noch offen. "
       "Bitte überweise den Betrag bis %(due)s. Falls du schon bezahlt hast, ist diese Erinnerung hinfällig."),
    N_("Leider haben wir deine Zahlung für die Rechnung vom %(date)s trotz Erinnerung noch nicht erhalten. "
       "Bitte überweise den offenen Betrag bis %(due)s."),
]
EVENT = "reminder"       # the event of one reminder sent (``core/events.py``)
DAYS_WITHOUT_DUE = 30   # invoices without a due date count as due this many days after the invoice date


def config(cfg: dict) -> dict:
    """Reminder settings with defaults filled in."""
    rem = dict(cfg.get("reminders") or {})
    levels = rem.get("levels") or DEFAULT_LEVELS
    return {
        "pay_days": int(rem.get("pay_days") or DEFAULT_PAY_DAYS),
        "levels": [{"after_days": int(lv.get("after_days") or 0), "fee": str(to_money(lv.get("fee") or 0)),
                    "title": str(lv.get("title") or ""), "text": str(lv.get("text") or "")} for lv in levels],
    }


def level_title(level: dict, index: int) -> str:
    """The level's own title, else the translated default for its position."""
    if level.get("title"):
        return level["title"]
    return _(DEFAULT_TITLES[min(index, len(DEFAULT_TITLES) - 1)])


def level_text(level: dict, index: int, inv: Invoice, due: dt.date) -> str:
    template = level.get("text") or _(DEFAULT_TEXTS[min(index, len(DEFAULT_TEXTS) - 1)])
    try:
        return template % {"date": fmt_date(inv.date), "due": fmt_date(due), "number": inv.number}
    except (KeyError, ValueError, TypeError):  # a custom text with a broken placeholder: show it as written
        return template


@dataclass
class Candidate:
    invoice: Invoice
    level: int                 # index into the levels
    since: dt.date             # the due date this reminder follows up on
    fee: Decimal


def history(repo: DataRepo, number: str | None = None) -> list[dict]:
    return events.query(repo, EVENT, **({"invoice": number} if number else {}))


def members_of(repo: DataRepo, ledger: Ledger, sent: list[dict]) -> dict[str, dict]:
    """The members ``letters()`` needs for these reminder events: one file each, not all members."""
    return Members(repo).some(inv.member_id for e in sent if (inv := ledger.invoice(str(e.get("invoice", "")))))


def current_due(inv: Invoice, sent: list[dict]) -> dt.date:
    """The due date that counts now: the last reminder's, else the invoice's (or date + 30 days)."""
    if sent:
        return parse_date(sent[-1]["due"])
    return inv.due or inv.date + dt.timedelta(days=DAYS_WITHOUT_DUE)


def due(repo: DataRepo, ledger: Ledger, members: dict[str, dict], today: dt.date | None = None) -> list[Candidate]:
    """Open invoices whose next reminder level is due today (members marked ``no_reminders`` are skipped)."""
    today = today or dt.date.today()
    levels = config(repo.settings)["levels"]
    sent_by_invoice: dict[str, list[dict]] = {}
    for e in history(repo):
        sent_by_invoice.setdefault(e["invoice"], []).append(e)
    out = []
    for inv in ledger.invoices():
        if inv.cancelled or inv.open_amount <= 0 or (members.get(inv.member_id) or {}).get("no_reminders"):
            continue
        sent = sent_by_invoice.get(inv.number, [])
        if len(sent) >= len(levels):
            continue
        level = levels[len(sent)]
        since = current_due(inv, sent)
        if since + dt.timedelta(days=level["after_days"]) <= today:
            out.append(Candidate(inv, len(sent), since, to_money(level["fee"])))
    return sorted(out, key=lambda c: (c.invoice.date, c.invoice.number))


def send(repo: DataRepo, ledger: Ledger, members: dict[str, dict], numbers: list[str], user: str = "",
         day: dt.date | None = None) -> tuple[str, list[dict]]:
    """Record reminders for the given invoices (only those due). Call inside ``repo.write``.

    Returns the batch id and the new events.
    """
    day = day or dt.date.today()
    conf = config(repo.settings)
    pay_days, levels = conf["pay_days"], conf["levels"]
    wanted = set(numbers)
    batch = secrets.token_hex(4)
    new = []
    with ledger.batch():
        for c in due(repo, ledger, members, day):
            if c.invoice.number not in wanted:
                continue
            txn = ""
            if c.fee > 0:
                with i18n.using(repo.settings.get("language")):   # bookings in the association's language
                    text = _("Mahngebühr %(title)s", title=level_title(levels[c.level], c.level))
                txn = ledger.add_charge(c.invoice.number, day, c.fee, text, user,
                                        meta={"reminder_level": str(c.level + 1)})
            new_due = day + dt.timedelta(days=pay_days)
            new.append(events.append(repo, EVENT, user=user, invoice=c.invoice.number,
                                     member=c.invoice.member_id, level=c.level + 1, date=day.isoformat(),
                                     due=new_due.isoformat(), fee=str(c.fee), txn=txn or None, batch=batch))
    return batch, new


def as_of(ledger: Ledger, inv: Invoice, day: dt.date) -> Invoice:
    """The invoice as it stood on ``day``: fees and payments booked later are left out."""
    payments = [p for p in inv.payments if p.date <= day
                and not (p.reversed_by and (r := ledger.txn(p.reversed_by)) and r.date <= day)]
    charges = [c for c in inv.charges if c.date <= day]
    base = inv.amount - sum((c.amount for c in inv.charges), ZERO)
    acc = ledger.member_account(inv.member_id, create=False)
    return dataclasses.replace(inv, amount=base + sum((c.amount for c in charges), ZERO), charges=charges,
                               payments=payments, paid=sum((-p.amount_on(acc) for p in payments), ZERO))


def letters(repo: DataRepo, ledger: Ledger, members: dict[str, dict], sent: list[dict],
            as_sent: bool = False) -> list[Letter]:
    """Letters for reminder events, each in the member's language, sorted for posting.

    By default with the invoice as it stands now (a reprint shows later payments); ``as_sent`` shows
    it as on the reminder date, for the archived copy.
    """
    cfg = repo.settings
    levels = config(cfg)["levels"]
    out = []
    for e in sent:
        inv = ledger.invoice(e["invoice"])
        if not inv:
            continue
        if as_sent:
            inv = as_of(ledger, inv, parse_date(e["date"]))
        m = members.get(inv.member_id)
        lang = letter_language(cfg, m)
        index = max(0, min(int(e["level"]) - 1, len(levels) - 1))
        level = levels[index] if levels else {}
        due_on = parse_date(e["due"])
        with i18n.using(lang):
            out.append(Letter(invoice=inv, member=m, title=level_title(level, index),
                              intro=level_text(level, index, inv, due_on), date=parse_date(e["date"]),
                              due=due_on, language=lang))
    return sorted(out, key=sort_key)
