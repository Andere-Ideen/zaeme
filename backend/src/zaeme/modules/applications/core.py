"""Online membership applications (Art. 70 Abs. 1 ZGB: joining is possible at any time, per the statutes).

Anyone can apply through the public form when the board has switched it on. An application is a
member record with status ``applicant`` and an ``application`` block (date, message, the consents
given); the board accepts it (status ``active``, entry date, optionally the first fee invoice) or
rejects it. A rejected applicant's record is removed from the member files: they never became a
member, so there is no retention duty (the git history keeps the change, as for every edit).

Events ``application``, ``application-accepted`` and ``application-rejected`` refer to the member ID.
"""

from __future__ import annotations

import datetime as dt

from ...core import events, modules
from ...core.i18n import _
from ...core.ledger import Ledger
from ...core.members import MemberError, Members, valid_email
from ...core.repo import DataRepo
from ...core.settings import STATUTES_DOCUMENT
from ...core.util import parse_date, to_money

FIELDS = ("first_name", "last_name", "street", "house_no", "postcode", "city", "country", "email", "phone",
          "birthdate", "language")
REQUIRED = ("first_name", "last_name", "street", "postcode", "city", "email")
MAX_MESSAGE = 2000


def is_open(cfg: dict) -> bool:
    return "applications" in modules.enabled(cfg)


def statutes_link(repo: DataRepo, cfg: dict) -> tuple[str, str]:
    """The statutes link of the form and the one kept with the application.

    When the settings point to the current statutes of module "documents", the form links there
    and the application keeps the link to the version the applicant saw; ("", "") while the module
    is off or there are no current statutes (the form then asks for no consent to them).
    """
    url = cfg.get("statutes_url", "")
    if url != STATUTES_DOCUMENT:
        return url, url
    if "documents" not in modules.enabled(cfg):
        return "", ""
    from ..documents import core as documents   # only while the module is on
    doc = documents.current_statutes(repo)
    if not doc:
        return "", ""
    return url, f"/api/documents/{doc['id']}/versions/{documents.current(doc)['n']}"


def submit(repo: DataRepo, data: dict) -> dict:
    """Create the applicant record. Call inside ``repo.write``."""
    cfg = repo.settings
    if not is_open(cfg):
        raise MemberError(_("Online-Anmeldungen sind zurzeit nicht möglich."))
    for key in REQUIRED:
        if not str(data.get(key) or "").strip():
            raise MemberError(_("Bitte alle Pflichtfelder ausfüllen."))
    statutes_url, statutes_seen = statutes_link(repo, cfg)
    if not data.get("consent_privacy") or (statutes_url and not data.get("consent_statutes")):
        raise MemberError(_("Bitte die Statuten und die Datenschutzerklärung bestätigen."))
    category = str(data.get("category") or "")
    if category not in (cfg.get("categories") or {}):
        raise MemberError(_("Unbekannte Mitgliederkategorie"))
    members = Members(repo)
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    record = {k: str(data[k]).strip() for k in FIELDS if data.get(k) not in (None, "")}
    record.update(category=category, status="applicant", joined="")
    # The public form must not reveal whether an address belongs to a member: no uniqueness error
    # here, the board sees a note instead (and must resolve it before accepting).
    email = record.pop("email")
    if not valid_email(email):
        raise MemberError(_("Ungültige E-Mail-Adresse"))
    duplicate = bool(members.by_email(email))
    m = members.create(record)
    m["status"], m["joined"], m["email"] = "applicant", "", email
    m["application"] = {
        "date": dt.date.today().isoformat(),
        "message": str(data.get("message") or "").strip()[:MAX_MESSAGE],
        "consents": {"privacy": now, **({"statutes": now} if data.get("consent_statutes") else {})},
        "statutes_url": statutes_seen, "privacy_url": cfg.get("privacy_url", ""),
        **({"duplicate_email": True} if duplicate else {}),
    }
    repo.write_data(f"members/{m['id']}.yaml", m)
    events.append(repo, "application", user="online", member=m["id"])
    return m


def pending(repo: DataRepo) -> list[dict]:
    return [m for m in Members(repo).all() if m.get("status") == "applicant"]


def _applicant(repo: DataRepo, member_id: str) -> dict:
    m = Members(repo).get(member_id)
    if not m or m.get("status") != "applicant":
        raise MemberError(_("Kein offener Antrag für dieses Mitglied."))
    return m


def accept(repo: DataRepo, ledger: Ledger, member_id: str, user: str, joined=None, invoice: bool = False,
           due=None) -> tuple[dict, str | None]:
    """Make the applicant a member; optionally invoice this year's fee for their category."""
    m = _applicant(repo, member_id)
    other = Members(repo).by_email(m.get("email", ""), exclude=member_id)
    if other:
        raise MemberError(_("Die E-Mail-Adresse gehört bereits zu %(id)s. Bitte zuerst klären.", id=other["id"]))
    day = parse_date(joined) or dt.date.today()
    m["status"], m["joined"] = "active", day.isoformat()
    repo.write_data(f"members/{member_id}.yaml", m)
    number = None
    fee = to_money((repo.settings.get("categories") or {}).get(m.get("category", ""), {}).get("fee", 0))
    if invoice and fee > 0:
        period = str(day.year)
        with _association_language(repo):
            text = _("Mitgliederbeitrag %(period)s", period=period)
        number = ledger.create_invoice(m, fee, day, text, parse_date(due), user=user, extra_meta={"period": period})
    events.append(repo, "application-accepted", user=user, member=member_id, joined=day.isoformat(), invoice=number)
    return m, number


def reject(repo: DataRepo, member_id: str, user: str) -> None:
    _applicant(repo, member_id)
    Members(repo).delete(member_id)
    events.append(repo, "application-rejected", user=user, member=member_id)


def _association_language(repo: DataRepo):
    from ...core.i18n import using

    return using(repo.settings.get("language"))
