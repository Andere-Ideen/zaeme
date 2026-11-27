"""iCalendar (RFC 5545) for meetings, standard library only.

Meetings are stored in local time (Europe/Zurich, ``YYYY-MM-DDTHH:MM``). A calendar carries a
static ``VTIMEZONE`` for Europe/Zurich (CET/CEST, EU rule since 1996), so every calendar app shows
the right time without a time-zone database on the server. The same EU rule gives the Swiss
local time here (``now_local``), independent of the server's own time zone.

Rules: CRLF line ends, lines folded at 75 octets, text values escaped (backslash, semicolon,
comma, newline).

A meeting series (``repeat: {"freq", "until", "skip"}``) is one VEVENT with ``RRULE`` (``COUNT``,
so no UTC conversion of the end date is needed) and ``EXDATE`` for the skipped dates in a single
calendar file; the personal feed expands it into one VEVENT per occurrence (``expand()``), so every
calendar app shows the same dates as Zäme.
"""

from __future__ import annotations

import datetime as dt
from urllib.parse import urlparse

TZID = "Europe/Zurich"
PRODID = "-//Zaeme//Zaeme Vereinsverwaltung//DE"
LOCAL_FORMAT = "%Y-%m-%dT%H:%M"

VTIMEZONE = [
    "BEGIN:VTIMEZONE",
    f"TZID:{TZID}",
    "BEGIN:DAYLIGHT",
    "TZOFFSETFROM:+0100",
    "TZOFFSETTO:+0200",
    "TZNAME:CEST",
    "DTSTART:19810329T020000",
    "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU",
    "END:DAYLIGHT",
    "BEGIN:STANDARD",
    "TZOFFSETFROM:+0200",
    "TZOFFSETTO:+0100",
    "TZNAME:CET",
    "DTSTART:19961027T030000",
    "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU",
    "END:STANDARD",
    "END:VTIMEZONE",
]


# ---------------------------------------------------------------- Swiss local time
def _last_sunday(year: int, month: int) -> dt.date:
    day = dt.date(year, month, 31)          # March and October both have 31 days
    return day - dt.timedelta(days=(day.weekday() + 1) % 7)


def zurich_offset(utc: dt.datetime) -> dt.timedelta:
    """UTC offset of Europe/Zurich at the given UTC time (summer time: last Sunday of March to
    last Sunday of October, switching at 01:00 UTC)."""
    utc = utc.replace(tzinfo=None) if utc.tzinfo is None else utc.astimezone(dt.timezone.utc).replace(tzinfo=None)
    start = dt.datetime.combine(_last_sunday(utc.year, 3), dt.time(1))
    end = dt.datetime.combine(_last_sunday(utc.year, 10), dt.time(1))
    return dt.timedelta(hours=2 if start <= utc < end else 1)


def now_aware() -> dt.datetime:
    """The current time in Switzerland, with its UTC offset."""
    utc = dt.datetime.now(dt.timezone.utc)
    off = zurich_offset(utc)
    return (utc + off).replace(tzinfo=dt.timezone(off))


def now_local() -> dt.datetime:
    """The current Swiss local time, naive (comparable with stored meeting times)."""
    return now_aware().replace(tzinfo=None)


def now_iso() -> str:
    return now_aware().isoformat(timespec="seconds")


def parse_local(value: str) -> dt.datetime:
    return dt.datetime.strptime(value, LOCAL_FORMAT)


# ---------------------------------------------------------------- series (weekly, monthly)
FREQS = ("weekly", "biweekly", "monthly", "monthly-day")
MAX_OCCURRENCES = 104
_DAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")


def _nth_weekday(start: dt.date) -> int:
    """Which weekday of its month ``start`` is: 1–4, or -1 for the last (the fifth is always the last)."""
    n = (start.day - 1) // 7 + 1
    return -1 if n == 5 else n


def _in_month(year: int, month: int, weekday: int, n: int) -> dt.date | None:
    first = dt.date(year, month, 1)
    if n == -1:
        nxt = dt.date(year + month // 12, month % 12 + 1, 1)
        last = nxt - dt.timedelta(days=1)
        return last - dt.timedelta(days=(last.weekday() - weekday) % 7)
    day = first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    return day if day.month == month else None


def series_dates(start: dt.date, freq: str, until: dt.date, limit: int = MAX_OCCURRENCES + 1) -> list[dt.date]:
    """The dates of a series from ``start`` to ``until`` (inclusive), as the RRULE generates them
    (skipped dates included): months without the day (31st, 5th Tuesday) have none."""
    out: list[dt.date] = []
    if freq in ("weekly", "biweekly"):
        step = dt.timedelta(days=7 if freq == "weekly" else 14)
        day = start
        while day <= until and len(out) < limit:
            out.append(day)
            day += step
        return out
    n, weekday = _nth_weekday(start), start.weekday()
    k = 0
    while len(out) < limit:
        year, month = start.year + (start.month - 1 + k) // 12, (start.month - 1 + k) % 12 + 1
        k += 1
        if dt.date(year, month, 1) > until:
            break
        if freq == "monthly":
            try:
                day = dt.date(year, month, start.day)
            except ValueError:
                continue
        else:
            day = _in_month(year, month, weekday, n)
            if day is None:
                continue
        if start <= day <= until:
            out.append(day)
    return out


def occurrences(meeting: dict) -> list[tuple[dt.datetime, dt.datetime]]:
    """(start, end) of every date of a planned meeting: one, or each of a series without the skipped ones."""
    if not meeting.get("start"):
        return []
    start = parse_local(meeting["start"])
    length = (parse_local(meeting["end"]) - start) if meeting.get("end") else dt.timedelta(hours=1)
    rep = meeting.get("repeat") or {}
    if not rep.get("freq"):
        return [(start, start + length)]
    skip = set(rep.get("skip") or [])
    days = series_dates(start.date(), rep["freq"], dt.date.fromisoformat(rep["until"]))
    out = []
    for day in days:
        if day.isoformat() not in skip:
            s = dt.datetime.combine(day, start.time())
            out.append((s, s + length))
    return out


def rrule(meeting: dict) -> str:
    """The ``RRULE`` value of a series ("" for a single meeting)."""
    rep = meeting.get("repeat") or {}
    if not rep.get("freq") or not meeting.get("start"):
        return ""
    start = parse_local(meeting["start"])
    count = len(series_dates(start.date(), rep["freq"], dt.date.fromisoformat(rep["until"])))
    rule = {"weekly": "FREQ=WEEKLY", "biweekly": "FREQ=WEEKLY;INTERVAL=2", "monthly": "FREQ=MONTHLY",
            "monthly-day": f"FREQ=MONTHLY;BYDAY={_nth_weekday(start.date())}{_DAYS[start.weekday()]}"}[rep["freq"]]
    return f"{rule};COUNT={count}"


def expand(meeting: dict, since: dt.datetime | None = None) -> list[dict]:
    """A series as single meetings (``id`` with the date, ``series`` the meeting's own id, no ``repeat``) ending at or after
    ``since``; a single meeting as itself."""
    if not (meeting.get("repeat") or {}).get("freq"):
        return [meeting]
    out = []
    for s, e in occurrences(meeting):
        if since is None or e >= since:
            out.append({**{k: v for k, v in meeting.items() if k != "repeat"},
                        "id": f"{meeting['id']}-{s:%Y%m%d}", "series": meeting["id"], "start": s.strftime(LOCAL_FORMAT),
                        "end": e.strftime(LOCAL_FORMAT)})
    return out


# ---------------------------------------------------------------- RFC 5545 basics
def escape(text: str) -> str:
    """Escape a TEXT value (RFC 5545 section 3.3.11)."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    return (text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n"))


def fold(line: str, limit: int = 75) -> str:
    """Fold a content line at ``limit`` octets (UTF-8), never inside a character."""
    parts, current, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > limit:
            parts.append(current)
            current, size = " ", 1
        current += ch
        size += n
    parts.append(current)
    return "\r\n".join(parts)


def _local_stamp(value: str) -> str:
    return parse_local(value).strftime("%Y%m%dT%H%M%S")


def host_of(base_url: str) -> str:
    return urlparse(base_url or "").hostname or "zaeme"


def event(meeting: dict, group_key: str, group_name: str, base_url: str = "", link: str = "",
          stamp: dt.datetime | None = None) -> list[str]:
    """Content lines of one VEVENT (unfolded). ``link`` goes into the description; it is also the
    ``URL`` when ``base_url`` is set."""
    start = parse_local(meeting["start"])
    end = parse_local(meeting["end"]) if meeting.get("end") else start + dt.timedelta(hours=1)
    stamp = (stamp or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
    lines = [
        "BEGIN:VEVENT",
        f"UID:zaeme-{group_key}-{meeting['id']}@{host_of(base_url)}",
        f"DTSTAMP:{stamp:%Y%m%dT%H%M%SZ}",
        f"DTSTART;TZID={TZID}:{start:%Y%m%dT%H%M%S}",
        f"DTEND;TZID={TZID}:{end:%Y%m%dT%H%M%S}",
        f"SEQUENCE:{int(meeting.get('sequence') or 0)}",
        f"SUMMARY:{escape(f'{group_name}: {meeting.get('title', '')}' if group_name else meeting.get('title', ''))}",
    ]
    rule = rrule(meeting)
    if rule:
        lines.append(f"RRULE:{rule}")
        skipped = sorted((meeting.get("repeat") or {}).get("skip") or [])
        if skipped:
            lines.append(f"EXDATE;TZID={TZID}:" + ",".join(
                f"{dt.date.fromisoformat(d):%Y%m%d}T{start:%H%M%S}" for d in skipped))
    if meeting.get("location"):
        lines.append(f"LOCATION:{escape(meeting['location'])}")
    description = "\n\n".join(p for p in ((meeting.get("agenda") or "").strip(), link) if p)
    if description:
        lines.append(f"DESCRIPTION:{escape(description)}")
    if base_url and link:
        lines.append(f"URL:{link}")
    lines.append("STATUS:" + ("CANCELLED" if meeting.get("status") == "cancelled" else "CONFIRMED"))
    lines.append("END:VEVENT")
    return lines


def calendar(events: list[list[str]], name: str = "", method: str | None = "PUBLISH") -> str:
    """A complete VCALENDAR (``METHOD:PUBLISH``) with the Europe/Zurich time zone. A calendar
    object on a CalDAV server has no ``METHOD`` (RFC 4791 §4.1): ``method=None``."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{PRODID}", "CALSCALE:GREGORIAN"]
    if method:
        lines.append(f"METHOD:{method}")
    if name:
        lines.append(f"X-WR-CALNAME:{escape(name)}")
    lines.append(f"X-WR-TIMEZONE:{TZID}")
    lines += VTIMEZONE
    for ev in events:
        lines += ev
    lines.append("END:VCALENDAR")
    return "".join(fold(line) + "\r\n" for line in lines)
