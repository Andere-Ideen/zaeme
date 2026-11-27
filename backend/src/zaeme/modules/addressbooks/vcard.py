"""vCard 4.0 (RFC 6350): one card per member, standard library only.

Only what an address book needs: name, e-mail, phone, postal address and the association as
organisation. Never birth date, notes, IBAN or anything financial (DSG, data minimisation).
"""

from __future__ import annotations

import re

CRLF = "\r\n"
PRODID = "-//Zaeme//Adressbuch 1//DE"
LINE_OCTETS = 75                  # RFC 6350 §3.2: lines SHOULD NOT be longer than 75 octets
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")   # control characters except tab and line feed


def escape(value) -> str:
    """A text value (RFC 6350 §3.4): backslash, comma and semicolon get a backslash, line breaks
    become ``\\n``; other control characters are dropped."""
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL.sub("", text)
    return (text.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n"))


def compound(*parts) -> str:
    """A structured value (N, ADR): the components escaped, separated by unescaped semicolons."""
    return ";".join(escape(p) for p in parts)


def fold(line: str) -> str:
    """Fold a content line after 75 octets (§3.2), never inside a UTF-8 character: the next line
    starts with a space, which counts towards its 75 octets."""
    if len(line.encode("utf-8")) <= LINE_OCTETS:
        return line
    out, cur, size = [], [], 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        limit = LINE_OCTETS if not out else LINE_OCTETS - 1
        if size + n > limit:
            out.append("".join(cur))
            cur, size = [], 0
        cur.append(ch)
        size += n
    out.append("".join(cur))
    return (CRLF + " ").join(out)


def card(uid: str, first: str, last: str, *, email: str = "", phone: str = "", street: str = "",
         postcode: str = "", city: str = "", country: str = "", org: str = "") -> str:
    """One vCard. Empty values are left out; the formatted name falls back to the UID."""
    fn = f"{first or ''} {last or ''}".strip() or uid
    lines = ["BEGIN:VCARD", "VERSION:4.0", f"PRODID:{PRODID}", f"UID:{uid}", "KIND:individual",
             "FN:" + escape(fn), "N:" + compound(last, first, "", "", "")]
    if email:
        lines.append("EMAIL;TYPE=home:" + escape(email))
    if phone:
        lines.append("TEL;VALUE=text:" + escape(phone))
    if street or postcode or city:
        # post office box; extended address; street; locality; region; postal code; country
        lines.append("ADR;TYPE=home:" + compound("", "", street, city, "", postcode, country))
    if org:
        lines.append("ORG:" + escape(org))
    lines.append("END:VCARD")
    return "".join(fold(line) + CRLF for line in lines)


def unfold(text: str) -> list[str]:
    """The content lines of a vCard text (for tests and readers): folds joined, CRLF split."""
    return text.replace(CRLF + " ", "").replace(CRLF + "\t", "").split(CRLF)
