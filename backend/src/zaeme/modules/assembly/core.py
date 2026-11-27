"""General assembly (Generalversammlung, Art. 64–68 ZGB): plan, invite, record decisions, keep the minutes.

Committed files::

    assembly/<id>.yaml                               one assembly (id ``A2027-01``): date, place,
                                                     agenda, invitations sent, replies, attendance,
                                                     decisions per agenda item
    documents/<year>/assembly/<id>-einladung.md      the invitation with the agenda as sent
                                                     (``-einladung-2.md`` … for each re-invitation)
    documents/<year>/assembly/<id>-protokoll.md      the minutes

The steps follow the law:

1. The board plans the assembly (``create``, ``update``, ``set_agenda``); members don't see it yet.
2. It invites all members with the agenda (Art. 64 Abs. 1, Art. 67 Abs. 3 ZGB), by e-mail and/or
   letter, and only while the notice period of the statutes (``assembly_notice_days`` in the
   settings) can still be kept (``invite``). The agenda items in the invitation are *announced*;
   decisions can only be taken on announced items (Art. 67 Abs. 3 ZGB).
3. At the assembly the board records who is present (``set_attendance``) and the decision on each
   item (``decide``): yes / no / abstentions and the result. The default majority is the one of
   Art. 67 Abs. 2 ZGB (more than half of the members present); statutes may ask for the majority
   of the votes cast or two thirds (setting ``assembly_majority``, or per item).
4. The minutes (``save_minutes``) are a text document in git; once approved (``approve_minutes``)
   the assembly is closed, nothing changes any more, and every member can read them.

Nothing is deleted: a cancelled assembly stays with its invitations, and git keeps every version of
the minutes. Writes must happen inside ``repo.write(...)``.
"""

from __future__ import annotations

import datetime as dt
import re

from ...core import i18n
from ...core.errors import UserError
from ...core.i18n import N_, _
from ...core.members import CURRENT, Members, full_name
from ...core.repo import DataRepo
from ...core.util import fmt_date, parse_date
from ..groups import core as groups
from ..groups import ical

DIR = "assembly"
ID = re.compile(r"^A(\d{4})-(\d{2,3})$")
ITEM_ID = re.compile(r"^t\d{1,3}$")
MAX_ITEMS = 40
MAX_GUESTS = 10000
LIMITS = {"title": 200, "location": 200, "note": 2000, "text": 5000, "decision": 2000, "reply": 500,
          "minutes": 200000}
NOTICE_DAYS = 20          # default notice period when the settings say nothing
MAJORITY = "present"      # default majority (Art. 67 Abs. 2 ZGB)

# stable keys, translated for display
STATUSES = {"planned": N_("in Planung"), "invited": N_("eingeladen"), "closed": N_("abgeschlossen"),
            "cancelled": N_("abgesagt")}
KINDS = {"ordinary": N_("Ordentliche Generalversammlung"), "extraordinary": N_("Ausserordentliche Generalversammlung")}
ITEM_KINDS = {"info": N_("Information"), "vote": N_("Abstimmung"), "election": N_("Wahl")}
MAJORITIES = {"present": N_("Mehrheit der anwesenden Mitglieder (Art. 67 ZGB)"),
              "cast": N_("Mehrheit der abgegebenen Stimmen"),
              "two_thirds": N_("Zwei Drittel der abgegebenen Stimmen")}
RESULTS = {"accepted": N_("angenommen"), "rejected": N_("abgelehnt")}
ELECTION_RESULTS = {"accepted": N_("gewählt"), "rejected": N_("nicht gewählt")}
ANSWERS = {"yes": N_("Ich komme"), "no": N_("Entschuldigt")}

# the usual agenda of an ordinary general assembly (written in the association's language)
TEMPLATE = [
    (N_("Begrüssung"), "info"),
    (N_("Wahl der Stimmenzähler/innen"), "election"),
    (N_("Protokoll der letzten Generalversammlung"), "vote"),
    (N_("Jahresbericht des Vorstands"), "vote"),
    (N_("Jahresrechnung und Bericht der Rechnungsrevisor/innen"), "vote"),
    (N_("Entlastung des Vorstands"), "vote"),
    (N_("Budget und Mitgliederbeiträge"), "vote"),
    (N_("Wahlen"), "election"),
    (N_("Anträge"), "vote"),
    (N_("Verschiedenes"), "info"),
]


class AssemblyError(UserError):
    pass


# ---------------------------------------------------------------- small helpers
def _text(value, key: str, required: str | None = None, single: bool = True) -> str:
    value = value.strip() if isinstance(value, str) else ""
    if single:
        value = " ".join(value.split())
    if required is not None and not value:
        raise AssemblyError(required)
    if len(value) > LIMITS[key]:
        raise AssemblyError(_("Text zu lang (max. %(n)s Zeichen)", n=LIMITS[key]))
    return value


def today() -> dt.date:
    return ical.now_local().date()


def start_day(a: dict) -> dt.date:
    return ical.parse_local(a["start"]).date()


def year(a: dict) -> int:
    return int(a["start"][:4])


def when(a: dict) -> str:
    return groups.fmt_when(a["start"], a.get("end"))


def notice_days(settings: dict) -> int:
    value = settings.get("assembly_notice_days")
    return NOTICE_DAYS if value is None else int(value)


def default_majority(settings: dict) -> str:
    value = settings.get("assembly_majority") or MAJORITY
    return value if value in MAJORITIES else MAJORITY


def notice_deadline(a: dict, days: int) -> dt.date:
    """The last day on which the invitation keeps the notice period."""
    return start_day(a) - dt.timedelta(days=days)


def _path(assembly_id: str) -> str:
    if not ID.match(assembly_id or ""):
        raise AssemblyError(_("Versammlung %(id)s nicht gefunden", id=str(assembly_id)[:20]))
    return f"{DIR}/{assembly_id}.yaml"


def document_path(a: dict, what: str) -> str:
    """``documents/<year>/assembly/<id>-einladung.md`` or ``-protokoll.md``. The year is the year of
    the assembly's date (like reminders, filed in the year they are sent), so a moved assembly can
    have files in two year folders; every record keeps its own path."""
    return f"documents/{year(a)}/assembly/{a['id']}-{what}.md"


# ---------------------------------------------------------------- reading
def records(repo: DataRepo) -> list[dict]:
    """All assemblies, newest first."""
    out = []
    for p in repo.data_files(DIR, pattern="A*"):
        if ID.match(p.stem):
            rec = repo.read_data(DIR, p.name)
            if isinstance(rec, dict) and rec.get("start"):
                out.append(rec)
    return sorted(out, key=lambda a: (a["start"], a["id"]), reverse=True)


def get(repo: DataRepo, assembly_id: str) -> dict:
    rec = repo.read_data(_path(assembly_id))
    if not isinstance(rec, dict):
        raise AssemblyError(_("Versammlung %(id)s nicht gefunden", id=assembly_id))
    return rec


def next_id(repo: DataRepo, y: int) -> str:
    prefix = f"A{y}-"
    nums = [int(r["id"][len(prefix):]) for r in records(repo) if str(r.get("id", "")).startswith(prefix)]
    return f"{prefix}{(max(nums) + 1) if nums else 1:02d}"


def voters(members: Members) -> list[dict]:
    """The members with a vote (Art. 67 Abs. 1 ZGB: every member has the same vote), by name."""
    out = [m for m in members.all() if m.get("status") in CURRENT]
    return sorted(out, key=lambda m: (str(m.get("last_name", "")).lower(), str(m.get("first_name", "")).lower()))


def announced(a: dict) -> set[str]:
    """The agenda items of the last invitation: only on these the assembly may decide. An item
    whose title was changed after the invitation is no longer the one announced."""
    inv = (a.get("invitations") or [])
    if not inv:
        return set()
    titles = inv[-1].get("titles")
    agenda = {i["id"]: i.get("title") for i in a.get("agenda") or []}
    return {iid for iid in inv[-1].get("items") or [] if titles is None or titles.get(iid) == agenda.get(iid)}


def visible_to_members(a: dict) -> bool:
    """Members see an assembly once they were invited (a plan cancelled before stays with the board)."""
    return bool(a.get("invitations"))


def changed_since_invitation(a: dict) -> bool:
    inv = a.get("invitations") or []
    return bool(inv) and inv[-1].get("sequence") != a.get("sequence")


def moved_since_invitation(a: dict) -> bool:
    """Date or time differ from the last invitation: the members were invited to another time."""
    inv = a.get("invitations") or []
    return bool(inv) and inv[-1].get("start", a["start"]) != a["start"]


def held(a: dict, on: dt.date | None = None) -> bool:
    """The day of the assembly has come (attendance and decisions can be recorded)."""
    return start_day(a) <= (on or today())


def item(a: dict, item_id: str) -> dict:
    found = next((i for i in a.get("agenda") or [] if i.get("id") == item_id), None)
    if not found:
        raise AssemblyError(_("Traktandum nicht gefunden."))
    return found


def result_label(kind: str, result: str) -> str:
    return _((ELECTION_RESULTS if kind == "election" else RESULTS).get(result, result))


def computed_result(majority: str, yes: int, no: int, abstain: int, present: int) -> str:
    """The result the counted votes give under the majority rule.

    * ``present`` (Art. 67 Abs. 2 ZGB): more than half of the members present say yes, so
      abstentions count like no; without an attendance count the votes given are the base.
    * ``cast``: more yes than no; abstentions don't count.
    * ``two_thirds``: at least two thirds of the yes and no votes.
    """
    if majority == "cast":
        ok = yes > no
    elif majority == "two_thirds":
        ok = yes > 0 and 3 * yes >= 2 * (yes + no)
    else:
        base = present or (yes + no + abstain)
        ok = 2 * yes > base
    return "accepted" if ok else "rejected"


# ---------------------------------------------------------------- planning
def _span(start, end) -> tuple[str, str | None]:
    s = groups.parse_when(start)
    if not s:
        raise AssemblyError(_("Bitte Datum und Beginn angeben."))
    e = end
    if isinstance(e, str) and re.fullmatch(r"\d{1,2}:\d{2}", e.strip()):    # only a time: same day
        e = f"{s[:10]}T{e.strip().zfill(5)}"
    e = groups.parse_when(e)
    if e and e < s:
        raise AssemblyError(_("Das Ende liegt vor dem Beginn."))
    return s, e


def _editable(a: dict) -> None:
    if a.get("status") == "closed":
        raise AssemblyError(_("Die Versammlung ist abgeschlossen; sie kann nicht mehr geändert werden."))
    if a.get("status") == "cancelled":
        raise AssemblyError(_("Die Versammlung ist abgesagt; sie kann nicht mehr geändert werden."))


def _apply(a: dict, data: dict, creating: bool) -> None:
    if creating or data.get("title") is not None:
        a["title"] = _text(data.get("title"), "title", _("Bitte einen Titel angeben."))
    if creating or data.get("kind") is not None:
        kind = data.get("kind") or "ordinary"
        if kind not in KINDS:
            raise AssemblyError(_("Unbekannte Art der Versammlung."))
        a["kind"] = kind
    if creating or data.get("start") is not None:
        start, end = _span(data.get("start"), data.get("end"))
        if start != a.get("start") and start[:10] < today().isoformat():
            raise AssemblyError(_("Das Datum der Versammlung liegt in der Vergangenheit."))
        a["start"], a["end"] = start, end
    for key in ("location", "note"):
        if creating or data.get(key) is not None:
            a[key] = _text(data.get(key), key, single=key != "note")


def template(language: str | None) -> list[dict]:
    """The usual agenda, in the association's language."""
    with i18n.using(language):
        return [{"id": f"t{n}", "title": _(title), "text": "", "kind": kind, "majority": ""}
                for n, (title, kind) in enumerate(TEMPLATE, 1)]


def create(repo: DataRepo, settings: dict, data: dict, user: str, with_template: bool = True) -> dict:
    a: dict = {}
    _apply(a, data, creating=True)
    a = {"id": next_id(repo, int(a["start"][:4])), **a, "status": "planned",
         "agenda": template(settings.get("language")) if with_template and a["kind"] == "ordinary" else [],
         "invitations": [], "replies": {}, "attendance": {"present": [], "guests": 0}, "decisions": {},
         "minutes": None, "sequence": 0, "created": ical.now_iso(), "created_by": user}
    repo.write_data(_path(a["id"]), a)
    return a


def update(repo: DataRepo, a: dict, data: dict) -> dict:
    _editable(a)
    if a.get("decisions") and data.get("start") is not None and groups.parse_when(data["start"]) != a["start"]:
        raise AssemblyError(_("Es sind schon Beschlüsse erfasst; das Datum kann nicht mehr geändert werden."))
    _apply(a, data, creating=False)
    a["sequence"] = int(a.get("sequence") or 0) + 1
    repo.write_data(_path(a["id"]), a)
    return a


def set_agenda(repo: DataRepo, a: dict, items: list[dict]) -> dict:
    """Replace the agenda. Items keep their id (so decisions stay with them); new ones get one."""
    _editable(a)
    if len(items) > MAX_ITEMS:
        raise AssemblyError(_("Höchstens %(n)s Traktanden.", n=MAX_ITEMS))
    old = {i["id"]: i for i in a.get("agenda") or []}
    # never reuse the id of an item that was removed: an invitation may have announced it
    used = set(old) | set(a.get("decisions") or {}) | {k for inv in a.get("invitations") or [] for k in inv.get("items") or []}
    counter = max((int(k[1:]) for k in used if ITEM_ID.match(k)), default=0)
    new: list[dict] = []
    for raw in items:
        title = _text(raw.get("title"), "title", _("Jedes Traktandum braucht einen Titel."))
        kind = raw.get("kind") or "info"
        if kind not in ITEM_KINDS:
            raise AssemblyError(_("Unbekannte Art des Traktandums."))
        majority = raw.get("majority") or ""
        if majority and majority not in MAJORITIES:
            raise AssemblyError(_("Unbekanntes Mehr."))
        iid = raw.get("id") or ""
        if iid not in old or iid in {x["id"] for x in new}:
            counter += 1
            iid = f"t{counter}"
        decision = (a.get("decisions") or {}).get(iid)
        if decision and kind != old[iid].get("kind"):
            raise AssemblyError(_("Zum Traktandum «%(title)s» ist schon ein Beschluss erfasst; die Art kann nicht mehr geändert werden.",
                                  title=old[iid]["title"]))
        new.append({"id": iid, "title": title, "text": _text(raw.get("text"), "text", single=False), "kind": kind,
                    "majority": majority if kind != "info" else ""})
    kept = {i["id"] for i in new}
    for iid in a.get("decisions") or {}:
        if iid not in kept:
            raise AssemblyError(_("Zum Traktandum «%(title)s» ist schon ein Beschluss erfasst; es kann nicht entfernt werden.",
                                  title=old.get(iid, {}).get("title", iid)))
    a["agenda"] = new
    a["sequence"] = int(a.get("sequence") or 0) + 1
    repo.write_data(_path(a["id"]), a)
    return a


def cancel(repo: DataRepo, a: dict, user: str) -> dict:
    _editable(a)
    if a.get("decisions"):
        raise AssemblyError(_("Es sind schon Beschlüsse erfasst; die Versammlung kann nicht mehr abgesagt werden."))
    a.update(status="cancelled", cancelled=ical.now_iso(), cancelled_by=user)
    a["sequence"] = int(a.get("sequence") or 0) + 1
    repo.write_data(_path(a["id"]), a)
    return a


# ---------------------------------------------------------------- invitation
def check_invite(a: dict, days: int, on: dt.date | None = None) -> None:
    """Refuse an invitation that comes too late for the notice period (Art. 64 ZGB with the statutes)."""
    on = on or today()
    _editable(a)
    if not a.get("agenda"):
        raise AssemblyError(_("Die Einladung braucht eine Traktandenliste (Art. 67 Abs. 3 ZGB)."))
    if start_day(a) < on:
        raise AssemblyError(_("Das Datum der Versammlung liegt in der Vergangenheit."))
    if (start_day(a) - on).days < days:
        raise AssemblyError(_("Die Einladungsfrist von %(days)s Tagen ist nicht mehr einzuhalten: spätestens am "
                              "%(date)s hätte eingeladen werden müssen. Bitte ein späteres Datum wählen.",
                              days=days, date=fmt_date(notice_deadline(a, days))))


def invite(repo: DataRepo, a: dict, settings: dict, *, emailed: list[str], letters: list[str], text: str,
           user: str, on: dt.date | None = None) -> dict:
    """Note the invitation (who got it how), keep its text as a document, and announce the agenda."""
    check_invite(a, notice_days(settings), on)
    if not emailed and not letters:
        raise AssemblyError(_("Es gibt keine stimmberechtigten Mitglieder, die eingeladen werden könnten."))
    sent = len(a.get("invitations") or [])           # a re-invitation gets its own file: each text stays as sent
    path = document_path(a, "einladung" if not sent else f"einladung-{sent + 1}")
    dest = repo.file(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text.rstrip() + "\n", encoding="utf-8")
    a.setdefault("invitations", []).append({
        "date": ical.now_iso(), "by": user, "sequence": a.get("sequence", 0), "start": a["start"],
        "items": [i["id"] for i in a.get("agenda") or []],
        "titles": {i["id"]: i["title"] for i in a.get("agenda") or []}, "emailed": sorted(emailed), "letters": sorted(letters),
        "notice_days": notice_days(settings), "document": path})
    a["status"] = "invited"
    repo.write_data(_path(a["id"]), a)
    return a


def _agenda_lines(a: dict) -> list[str]:
    lines = []
    for n, i in enumerate(a.get("agenda") or [], 1):
        lines.append(f"{n}. {i['title']}")
        lines += [f"   {line}".rstrip() for line in (i.get("text") or "").splitlines()]
    return lines


def invitation_text(settings: dict, a: dict, member: dict | None, link: str = "") -> tuple[str, str]:
    """(subject, text) of the invitation in the current language; with a greeting when ``member`` is set."""
    subject = _("Einladung: %(title)s, %(date)s", title=a["title"], date=when(a))
    lines = [_("Hallo %(name)s", name=member.get("first_name") or full_name(member)), ""] if member else []
    lines += [_("der Vorstand lädt dich herzlich zu folgender Versammlung ein:"), "", a["title"],
              _("Wann: %(date)s", date=when(a))]
    if a.get("location"):
        lines.append(_("Wo: %(place)s", place=a["location"]))
    lines += ["", _("Traktanden:"), *_agenda_lines(a)]
    if a.get("note"):
        lines += ["", a["note"].rstrip()]
    if link:
        lines += ["", _("Bitte melde dich hier an oder ab: %(link)s", link=link)]
    lines += ["", _("Herzliche Grüsse"), _("Der Vorstand von %(association)s", association=settings.get("name", ""))]
    return subject, "\n".join(lines)


def cancel_text(settings: dict, a: dict, member: dict) -> tuple[str, str]:
    subject = _("Abgesagt: %(title)s, %(date)s", title=a["title"], date=when(a))
    lines = [_("Hallo %(name)s", name=member.get("first_name") or full_name(member)), "",
             _("die folgende Versammlung wurde abgesagt:"), "", a["title"], _("Wann: %(date)s", date=when(a)), "",
             _("Herzliche Grüsse"), _("Der Vorstand von %(association)s", association=settings.get("name", ""))]
    return subject, "\n".join(lines)


def feed(repo: DataRepo, now: dt.datetime | None = None) -> list[dict]:
    """The assemblies for the personal calendar feed: the invited ones (also when cancelled
    afterwards) from ``groups.FEED_DAYS`` ago on, oldest first."""
    since = ((now or ical.now_local()) - dt.timedelta(days=groups.FEED_DAYS)).strftime(ical.LOCAL_FORMAT)
    return sorted((a for a in records(repo) if a.get("invitations") and a["start"] >= since),
                  key=lambda a: a["start"])


def ical_meeting(a: dict) -> dict:
    """The assembly as a meeting for ``ical.event`` (groups' calendar code)."""
    agenda = "\n".join([_("Traktanden:"), *_agenda_lines(a)]) if a.get("agenda") else ""
    return {"id": a["id"], "title": a["title"], "start": a["start"], "end": a.get("end"),
            "location": a.get("location", ""), "agenda": agenda, "sequence": a.get("sequence", 0),
            "status": "cancelled" if a.get("status") == "cancelled" else "planned"}


# ---------------------------------------------------------------- replies, attendance, decisions
def can_reply(a: dict, on: dt.date | None = None) -> bool:
    """Members sign up or excuse themselves from the invitation until the day of the assembly."""
    return a.get("status") == "invited" and start_day(a) >= (on or today())


def upcoming(repo: DataRepo, on: dt.date | None = None) -> dict | None:
    """The next assembly the members are invited to (today's included)."""
    on = on or today()
    coming = [a for a in records(repo) if a.get("status") == "invited" and start_day(a) >= on]
    return min(coming, key=lambda a: a["start"]) if coming else None


def reply(repo: DataRepo, a: dict, member_id: str, answer: str, note: str = "", on: dt.date | None = None) -> dict:
    if not can_reply(a, on):
        raise AssemblyError(_("Zu dieser Versammlung kann man sich nicht mehr an- oder abmelden."))
    if answer not in ANSWERS:
        raise AssemblyError(_("Bitte «Ich komme» oder «Entschuldigt» wählen."))
    a.setdefault("replies", {})[member_id] = {"answer": answer, "note": _text(note, "reply"), "date": ical.now_iso()}
    repo.write_data(_path(a["id"]), a)
    return a


def _held_and_open(a: dict, on: dt.date | None) -> None:
    _editable(a)
    if a.get("status") != "invited":
        raise AssemblyError(_("Zuerst die Mitglieder einladen."))
    if not held(a, on):
        raise AssemblyError(_("Die Versammlung hat noch nicht stattgefunden."))
    if moved_since_invitation(a):
        raise AssemblyError(_("Datum oder Zeit wurden nach der Einladung geändert; die Mitglieder wurden zu einem "
                              "anderen Termin eingeladen. Bitte nochmals einladen (oder die Versammlung absagen)."))


def set_attendance(repo: DataRepo, a: dict, present: list[str], guests: int, known: set[str],
                   on: dt.date | None = None) -> dict:
    """Who was there (member IDs; ``known``: the members who may vote) and how many guests."""
    _held_and_open(a, on)
    ids = list(dict.fromkeys(p for p in present if p))
    unknown = [p for p in ids if p not in known]
    if unknown:
        raise AssemblyError(_("Kein stimmberechtigtes Mitglied: %(ids)s", ids=", ".join(unknown[:5])))
    if not isinstance(guests, int) or guests < 0 or guests > MAX_GUESTS:
        raise AssemblyError(_("Ungültige Anzahl Gäste."))
    a["attendance"] = {"present": sorted(ids), "guests": guests}
    repo.write_data(_path(a["id"]), a)
    return a


def _count(value) -> int | None:
    if value in (None, ""):
        return None
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise AssemblyError(_("Stimmen bitte als ganze Zahl angeben.")) from None
    if n < 0 or n > 1_000_000:
        raise AssemblyError(_("Stimmen bitte als ganze Zahl angeben."))
    return n


def decide(repo: DataRepo, a: dict, item_id: str, data: dict, settings: dict, user: str,
           on: dt.date | None = None) -> dict:
    """Record the decision on one agenda item (again: replace it, as long as the assembly is open)."""
    _held_and_open(a, on)
    it = item(a, item_id)
    if it.get("kind") == "info":
        raise AssemblyError(_("Zu diesem Traktandum gibt es keinen Beschluss (nur Information)."))
    if item_id not in announced(a):
        raise AssemblyError(_("Dieses Traktandum stand nicht in der Einladung; darüber kann die Versammlung nicht "
                              "beschliessen (Art. 67 Abs. 3 ZGB)."))
    counts = [_count(data.get(k)) for k in ("yes", "no", "abstain")]
    counted = any(c is not None for c in counts)
    yes, no, abstain = (c or 0 for c in counts)
    present = len((a.get("attendance") or {}).get("present") or [])
    if counted and present and yes + no + abstain > present:
        raise AssemblyError(_("Mehr Stimmen (%(votes)s) als anwesende Stimmberechtigte (%(present)s).",
                              votes=yes + no + abstain, present=present))
    majority = it.get("majority") or default_majority(settings)
    computed = computed_result(majority, yes, no, abstain, present) if counted else None
    result = data.get("result") or computed
    if result not in RESULTS:
        raise AssemblyError(_("Bitte das Ergebnis angeben (oder die Stimmen zählen)."))
    note = _text(data.get("note"), "decision", single=False)
    if computed and result != computed and not note:
        raise AssemblyError(_("Das Ergebnis passt nicht zu den Stimmen. Bitte im Vermerk begründen (z.B. Stichentscheid "
                              "der Präsidentin)."))
    text = _text(data.get("text"), "decision",
                 _("Bitte angeben, wer gewählt wurde.") if it["kind"] == "election" else None, single=False)
    a.setdefault("decisions", {})[item_id] = {
        "yes": yes if counted else None, "no": no if counted else None, "abstain": abstain if counted else None,
        "result": result, "majority": majority, "text": text, "note": note, "recorded": ical.now_iso(),
        "recorded_by": user}
    repo.write_data(_path(a["id"]), a)
    return a


def clear_decision(repo: DataRepo, a: dict, item_id: str) -> dict:
    _editable(a)
    item(a, item_id)
    if item_id not in (a.get("decisions") or {}):
        raise AssemblyError(_("Zu diesem Traktandum ist kein Beschluss erfasst."))
    del a["decisions"][item_id]
    repo.write_data(_path(a["id"]), a)
    return a


# ---------------------------------------------------------------- minutes
def minutes_text(repo: DataRepo, a: dict) -> str | None:
    rec = a.get("minutes") or {}
    path = repo.file(rec["path"]) if rec.get("path") else None
    return path.read_text(encoding="utf-8") if path and path.is_file() else None


def minutes_approved(a: dict) -> bool:
    return bool((a.get("minutes") or {}).get("approved"))


def save_minutes(repo: DataRepo, a: dict, text: str, user: str, on: dt.date | None = None) -> dict:
    _held_and_open(a, on)
    text = (text or "").replace("\r\n", "\n").strip()
    if not text:
        raise AssemblyError(_("Das Protokoll ist leer."))
    if len(text) > LIMITS["minutes"]:
        raise AssemblyError(_("Text zu lang (max. %(n)s Zeichen)", n=LIMITS["minutes"]))
    path = document_path(a, "protokoll")
    dest = repo.file(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text + "\n", encoding="utf-8")
    a["minutes"] = {"path": path, "saved": ical.now_iso(), "saved_by": user, "approved": None, "approved_by": None}
    repo.write_data(_path(a["id"]), a)
    return a


def approve_minutes(repo: DataRepo, a: dict, user: str, date=None, on: dt.date | None = None) -> dict:
    """The minutes are approved (by the board or the next assembly, as the statutes say): the
    assembly is closed and the minutes are shown to every member."""
    _held_and_open(a, on)
    if not minutes_text(repo, a):
        raise AssemblyError(_("Zuerst das Protokoll speichern."))
    day = parse_date(date) or (on or today())
    if day < start_day(a):
        raise AssemblyError(_("Das Protokoll kann nicht vor der Versammlung genehmigt werden."))
    if day > (on or today()):
        raise AssemblyError(_("Das Datum der Genehmigung liegt in der Zukunft."))
    a["minutes"].update(approved=day.isoformat(), approved_by=user)
    a.update(status="closed", closed=ical.now_iso())
    repo.write_data(_path(a["id"]), a)
    return a


def documents(a: dict, board: bool) -> list[dict]:
    """The texts kept under ``documents/<year>/assembly/`` that the user may read, oldest first:
    every invitation as sent (``n`` 1, 2 … for re-invitations) and the minutes. Members see the
    invitations of an assembly they were invited to and the minutes once approved; the board sees
    the minutes while they are a draft too. Each: ``kind``, ``n``, ``path``, ``name``, ``date``,
    ``draft``. Read only: they change through the assembly itself."""
    if not (board or visible_to_members(a)):
        return []
    out = []
    for n, inv in enumerate(a.get("invitations") or [], 1):
        if inv.get("document"):
            out.append({"kind": "invitation", "n": n, "path": inv["document"], "name": inv["document"].rsplit("/", 1)[-1],
                        "date": str(inv.get("date") or "")[:10], "draft": False})
    rec = a.get("minutes") or {}
    if rec.get("path") and (board or rec.get("approved")):
        out.append({"kind": "minutes", "n": 1, "path": rec["path"], "name": rec["path"].rsplit("/", 1)[-1],
                    "date": rec.get("approved") or str(rec.get("saved") or "")[:10], "draft": not rec.get("approved")})
    return out


def draft_minutes(settings: dict, a: dict, names: dict[str, str], chair: str = "") -> str:
    """A first version of the minutes from attendance and decisions, in the current language.
    ``names``: member ID -> name, for the members who excused themselves."""
    att = a.get("attendance") or {}
    replies = a.get("replies") or {}
    excused = sorted(names.get(k, k) for k, r in replies.items()
                     if r.get("answer") == "no" and k not in (att.get("present") or []))
    lines = [_("Protokoll: %(title)s", title=a["title"]), "",
             _("Wann: %(date)s", date=when(a))]
    if a.get("location"):
        lines.append(_("Wo: %(place)s", place=a["location"]))
    lines.append(_("Anwesend: %(n)s stimmberechtigte Mitglieder, %(guests)s Gäste",
                   n=len(att.get("present") or []), guests=att.get("guests") or 0))
    if excused:
        lines.append(_("Entschuldigt: %(names)s", names=", ".join(excused)))
    lines.append(_("Vorsitz: %(name)s", name=chair))
    lines.append(_("Protokollführung: %(name)s", name=""))
    decisions = a.get("decisions") or {}
    for n, it in enumerate(a.get("agenda") or [], 1):
        lines += ["", f"{n}. {it['title']}"]
        if it.get("text"):
            lines.append(it["text"].rstrip())
        d = decisions.get(it["id"])
        if d:
            lines.append(_("Beschluss: %(text)s", text=decision_line(it, d)))
    lines += ["", _("Für das Protokoll:"), ""]
    return "\n".join(lines)


def decision_line(it: dict, d: dict) -> str:
    """``Anna Muster als Präsidentin: gewählt (Ja 20, Nein 1, Enthaltungen 2)``."""
    out = result_label(it.get("kind", "vote"), d.get("result", ""))
    if d.get("text"):
        out = f"{d['text']}: {out}"
    if d.get("yes") is not None:
        out += " (" + _("Ja %(yes)s, Nein %(no)s, Enthaltungen %(abstain)s", yes=d["yes"], no=d["no"],
                        abstain=d["abstain"]) + ")"
    if d.get("note"):
        out += f". {d['note']}"
    return out


# ---------------------------------------------------------------- personal data (Art. 25 DSG)
def personal_data(repo: DataRepo, member_id: str) -> list[dict]:
    """Per assembly: how the member was invited, their reply, whether they were present."""
    out = []
    for a in records(repo):
        invited = [("email" if member_id in (i.get("emailed") or []) else "letter")
                   for i in a.get("invitations") or []
                   if member_id in (i.get("emailed") or []) or member_id in (i.get("letters") or [])]
        reply_ = (a.get("replies") or {}).get(member_id)
        present = member_id in ((a.get("attendance") or {}).get("present") or [])
        if member_id and (invited or reply_ or present):
            out.append({"id": a["id"], "title": a["title"], "start": a["start"], "invited": invited,
                        "reply": reply_, "present": present})
    return out
