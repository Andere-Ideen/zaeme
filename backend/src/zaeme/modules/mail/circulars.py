"""E-mail to a filtered member list (Rundschreiben): the board picks members by status, category
and group, sees who gets the message and who doesn't (no address, opted out), and sends.

Sending goes through the ordinary ``mail`` jobs; each delivery lands in the event log as a ``mail``
event with ``circular: <id>`` (member ID and subject, no body), like invoices and group messages.
The circular itself is one ``circular`` event: author, subject, the filter, the recipients' member
IDs and how many were left out. Its text is not stored (as for every other e-mail).

Members who don't want circulars set ``no_group_mail`` in self-service (*Keine Rundschreiben*), the
same flag that keeps them out of messages to the automatic groups. Deceased members are never mailed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ...core import events, pdf
from ...core.errors import UserError
from ...core.i18n import _, using
from ...core.members import STATUSES, Members, full_name
from ...core.repo import DataRepo
from . import core as mail

OPT_OUT = "no_group_mail"
NEVER = ("deceased",)
STATUS_CHOICES = tuple(s for s in STATUSES if s not in NEVER)
DEFAULT_STATUSES = ("active", "resigning")
LIMITS = {"subject": 200, "body": 20000}


class CircularError(UserError):
    pass


@dataclass
class Filter:
    statuses: list[str] = field(default_factory=lambda: list(DEFAULT_STATUSES))
    categories: list[str] = field(default_factory=list)     # empty: every category
    group: str = ""                                          # a group key (groups module), or ""

    def to_json(self) -> dict:
        return {"statuses": self.statuses, "categories": self.categories, "group": self.group}


@dataclass
class Selection:
    recipients: list[dict]      # will get the message
    without_email: list[dict]   # match, but have no address
    opted_out: list[dict]       # match, but don't want circulars


def make_filter(statuses, categories, group, settings: dict, group_ids=None) -> Filter:
    """A checked filter. ``group_ids(key)`` returns the member IDs of a group, or None when there
    is no such group (or the groups module is off: then pass ``group_ids=None``)."""
    statuses = list(dict.fromkeys(s for s in (statuses or []) if s)) or list(DEFAULT_STATUSES)
    bad = [s for s in statuses if s not in STATUS_CHOICES]
    if bad:
        raise CircularError(_("Unbekannter Status: %(value)s", value=", ".join(bad)))
    categories = list(dict.fromkeys(c for c in (categories or []) if c))
    known = settings.get("categories") or {}
    bad = [c for c in categories if c not in known]
    if bad:
        raise CircularError(_("Unbekannte Kategorie: %(value)s", value=", ".join(bad)))
    group = (group or "").strip()
    if group and (group_ids is None or group_ids(group) is None):
        raise CircularError(_("Unbekannte Gruppe: %(value)s", value=group))
    return Filter(statuses, categories, group)


def select(members: Members, flt: Filter, group_ids=None) -> Selection:
    """The members the filter picks, split into recipients, members without address and opted out."""
    in_group = set(group_ids(flt.group) or []) if flt.group and group_ids else None
    sel = Selection([], [], [])
    for m in members.all():
        if m.get("status") not in flt.statuses or m.get("status") in NEVER:
            continue
        if flt.categories and m.get("category") not in flt.categories:
            continue
        if in_group is not None and m["id"] not in in_group:
            continue
        if m.get(OPT_OUT):
            sel.opted_out.append(m)
        elif not m.get("email"):
            sel.without_email.append(m)
        else:
            sel.recipients.append(m)
    return sel


def clean_text(subject: str, body: str) -> tuple[str, str]:
    subject = " ".join((subject or "").split())         # one line: no header injection
    body = (body or "").strip()
    if not subject:
        raise CircularError(_("Bitte einen Betreff angeben."))
    if not body:
        raise CircularError(_("Bitte einen Text eingeben."))
    if len(subject) > LIMITS["subject"] or len(body) > LIMITS["body"]:
        raise CircularError(_("Der Text ist zu lang."))
    return subject, body


def footer(cfg: dict, link: str = "") -> list[str]:
    lines = ["", "--", _("Du erhältst dieses Rundschreiben als Mitglied von %(association)s.",
                         association=cfg.get("name", "")),
             _("Rundschreiben kannst du unter «Meine Daten» abbestellen.")]
    if link:
        lines.append(link)
    return lines


def record(repo: DataRepo, user: str, subject: str, flt: Filter, sel: Selection) -> dict:
    """The ``circular`` event (inside ``repo.write``): who sent what to whom, member IDs only."""
    return events.append(repo, "circular", user=user, subject=subject, filter=flt.to_json(),
                         recipients=[m["id"] for m in sel.recipients],
                         without_email=len(sel.without_email), opted_out=len(sel.opted_out))


def queue(repo: DataRepo, circular_id: str, subject: str, body: str, recipients: list[dict],
          link: str = "") -> int:
    """One mail per recipient, the footer in the recipient's language. Returns the number queued."""
    cfg = repo.settings
    n = 0
    for member in recipients:
        with using(pdf.letter_language(cfg, member)):
            text = "\n".join([body, *footer(cfg, link)])
        if mail.queue(repo, member, subject, text, None, {"circular": circular_id}):
            n += 1
    return n


def history(repo: DataRepo, limit: int = 50) -> list[dict]:
    """Sent circulars, newest first, with the number of deliveries logged so far."""
    delivered: dict[str, int] = {}
    for e in events.query(repo, "mail"):
        if e.get("circular"):
            delivered[e["circular"]] = delivered.get(e["circular"], 0) + 1
    out = []
    for e in reversed(events.query(repo, "circular")):
        out.append({"id": e["id"], "date": e.get("ts", ""), "user": e.get("user", ""),
                    "subject": e.get("subject", ""), "filter": e.get("filter") or {},
                    "recipients": len(e.get("recipients") or []), "delivered": delivered.get(e["id"], 0),
                    "without_email": int(e.get("without_email") or 0), "opted_out": int(e.get("opted_out") or 0)})
    return out[:limit]


def people(rows: list[dict]) -> list[dict]:
    return [{"id": m["id"], "name": full_name(m)} for m in rows]
