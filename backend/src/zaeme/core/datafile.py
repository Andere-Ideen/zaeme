"""Record files of the data directory as YAML (``members/M0001.yaml``, ``settings.yaml`` …).

Only ``core/repo.py`` (``DataRepo.read_data`` / ``write_data``) uses this module: core and modules
never pick a file format themselves.

* **Reading** gives plain ``dict`` / ``list`` / ``str`` / ``int`` / ``float`` / ``bool`` / ``None``,
  nothing else (no dates, no sets, no Python objects). A plain scalar becomes a bool only for
  ``true``/``false``, ``None`` for ``null``/``~``/empty, a number only when it is written like a
  JSON number (``12``, ``-3``, ``1.5``; not ``0123``, ``1_000``, ``0x1F``, ``.inf``). Everything else
  stays text: ``NO`` (Norway), ``yes``, ``12:30``, ``2026-03-01``. ``text=True`` reads every scalar
  as text (the budget: amounts are written by hand), ``numbers=False`` numbers as text (members:
  ``house_no: 12`` typed by hand is "12"). Anchors and aliases (``&a`` / ``*a``) are
  refused: a record has no use for them, and an alias bomb would blow up into gigabytes.
* **Writing** loads an existing file in ruamel's round-trip mode, changes, adds and removes keys in
  place and writes it back: a hand-written comment, the key order and blank lines survive a save
  from the app, also in a list whose items change (items matched by ``id`` or by value). A new
  file gets ``id`` first, then the other keys in alphabetical order. Block
  style, Unicode as it is, multi-line text as ``|`` blocks, no anchors, and every text that a YAML
  1.1 or 1.2 reader would take for something else is quoted (``'NO'``, ``'0123'``, ``'2026-03-01'``).
* A broken file is a ``UserError`` that names the file and the line (422 in the API, not a 500).

Reading is the hot path (all members on most pages): it uses PyYAML's safe loader with libyaml (C)
and the rules above, and a cache keyed by the file's ``(mtime_ns, ctime_ns, size, inode)``, so a
file is parsed again only after it changed. Writing uses ruamel.yaml's round trip. Numbers:
``docs/ARCHITECTURE.md``.
"""

from __future__ import annotations

import difflib
import io
import math
import os
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

import yaml as pyyaml
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.error import CommentMark, MarkedYAMLError, YAMLError
from ruamel.yaml.representer import RoundTripRepresenter
from ruamel.yaml.resolver import VersionedResolver
from ruamel.yaml.scalarstring import DoubleQuotedScalarString, LiteralScalarString
from ruamel.yaml.tokens import CommentToken

from .errors import UserError
from .i18n import _

SUFFIX = ".yaml"
LEGACY_SUFFIX = ".json"

# --------------------------------------------------------------- what a plain scalar means
_NULL = ("tag:yaml.org,2002:null", r"^(?:~|null|Null|NULL|)$", ["~", "n", "N", ""])
_BOOL = ("tag:yaml.org,2002:bool", r"^(?:true|True|TRUE|false|False|FALSE)$", list("tTfF"))
_INT = ("tag:yaml.org,2002:int", r"^-?(?:0|[1-9][0-9]*)$", list("-0123456789"))
_FLOAT = ("tag:yaml.org,2002:float", r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+(?:[eE][-+]?[0-9]+)?|[eE][-+]?[0-9]+)$",
          list("-0123456789"))
# reading: the JSON types and nothing more
READ_RULES = (_NULL, _BOOL, _INT, _FLOAT)
# writing: a text is quoted when a YAML 1.1 or 1.2 reader (another tool, PyYAML) would take it for a
# bool, null, number or date
_NUMBERISH = r"""^(?:[-+]?(?:[0-9][0-9_]*)?\.?[0-9_]*(?:[eE][-+]?[0-9]+)?
    |[-+]?0b[0-1_]+|[-+]?0o?[0-7_]+|[-+]?0x[0-9a-fA-F_]+
    |[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+(?:\.[0-9_]*)?
    |[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$"""
QUOTE_RULES = READ_RULES + (
    ("tag:yaml.org,2002:bool", r"""^(?:y|Y|yes|Yes|YES|n|N|no|No|NO|on|On|ON|off|Off|OFF)$""", list("yYnNoO")),
    ("tag:yaml.org,2002:float", _NUMBERISH, list("-+0123456789.")),
    ("tag:yaml.org,2002:timestamp", r"^[0-9][0-9][0-9][0-9]-[0-9][0-9]?-[0-9][0-9]?(?:(?:[Tt]|[ \t]+).*)?$",
     list("0123456789")),
    ("tag:yaml.org,2002:merge", r"^(?:<<)$", ["<"]),
    ("tag:yaml.org,2002:value", r"^(?:=)$", ["="]),
)


def _resolver(rules) -> type:
    compiled = {}
    for tag, regexp, first in rules:
        rx = re.compile(regexp, re.X)
        for ch in first:
            compiled.setdefault(ch, []).append((tag, rx))

    class Resolver(VersionedResolver):
        """The same rules whatever ``%YAML`` version a file claims."""

        @property
        def versioned_resolver(self) -> Any:
            return {ch: list(rs) for ch, rs in compiled.items()}

    return Resolver


_ReadResolver = _resolver(READ_RULES)
_TextResolver = _resolver(())
_QuoteResolver = _resolver(QUOTE_RULES)


def _represent_none(self, data):   # "end: null" rather than "end:"
    return self.represent_scalar("tag:yaml.org,2002:null", "null")


class _Representer(RoundTripRepresenter):
    def ignore_aliases(self, data):   # never "&id001" / "*id001", also for an object used twice
        return True


_Representer.add_representer(type(None), _represent_none)


def _yaml(typ: str, resolver: type) -> YAML:
    y = YAML(typ=typ, pure=True)
    y.Resolver = resolver
    y.allow_duplicate_keys = False
    if typ == "rt":
        y.Representer = _Representer
        y.allow_unicode = True
        y.width = 4096                     # no folding of long lines (diffs stay one line per value)
        y.indent(mapping=2, sequence=4, offset=2)
    return y


# a YAML instance is not thread-safe: one per thread and kind
_local = threading.local()


def _get(kind: str) -> YAML:
    y = getattr(_local, kind, None)
    if y is None:
        y = {"rt-read": lambda: _yaml("rt", _ReadResolver), "rt-text": lambda: _yaml("rt", _TextResolver),
             "dump": lambda: _yaml("rt", _QuoteResolver)}[kind]()
        setattr(_local, kind, y)
    return y


# Reading uses PyYAML's safe loader with the same rules (``READ_RULES``): its libyaml parser (the C
# extension of the PyYAML wheel) reads 10 to 12 times faster than ruamel's pure-Python one, which
# matters on a cold start (a hosted instance woken up). PyYAML stays a dependency anyway (the
# instance configuration file); ruamel only does the round trip when a file is written.
_SafeBase = getattr(pyyaml, "CSafeLoader", pyyaml.SafeLoader)


def _fast_loader(rules) -> type:
    class Loader(_SafeBase):
        """PyYAML's safe loader: only ``rules`` decide what a plain scalar is, and a key twice in a
        mapping is an error (PyYAML would silently keep the last)."""

        yaml_implicit_resolvers: dict = {}

        def construct_mapping(self, node, deep=False):
            seen = set()
            for key, __ in node.value:
                if key.tag == "tag:yaml.org,2002:merge":   # "!!merge <<": could multiply like an alias bomb
                    raise pyyaml.constructor.ConstructorError(
                        "while constructing a mapping", node.start_mark, "merge keys are not allowed", key.start_mark)
                if isinstance(key, pyyaml.ScalarNode):
                    if key.tag in (_INT[0], _FLOAT[0]):
                        # "1234:" typed by hand: the key is the text "1234", so that it collides with
                        # '"1234":', and "1:" / "1.0:" or "0:" / "-0:" stay two keys (as Python
                        # numbers they would be one, and the dict would silently keep the last)
                        key.tag = "tag:yaml.org,2002:str"
                    if (key.tag, key.value) in seen:
                        raise pyyaml.constructor.ConstructorError(
                            "while constructing a mapping", node.start_mark,
                            f"found duplicate key {key.value!r}", key.start_mark)
                    seen.add((key.tag, key.value))
            return super().construct_mapping(node, deep=deep)

    Loader.yaml_implicit_resolvers = {}
    for tag, regexp, first in rules:
        Loader.add_implicit_resolver(tag, re.compile(regexp, re.X), first)
    return Loader


_FAST = {"read": _fast_loader(READ_RULES), "nonum": _fast_loader((_NULL, _BOOL)), "text": _fast_loader(())}
LIBYAML = _SafeBase is not pyyaml.SafeLoader


# --------------------------------------------------------------- errors and plain values
class DataFileError(UserError):
    """A data file that is not valid YAML or holds something a record cannot (names file and line)."""


def _broken(path: Path, exc: Exception, root: Path | None) -> DataFileError:
    name = _rel(path, root)
    mark = getattr(exc, "problem_mark", None) or getattr(exc, "context_mark", None)
    problem = getattr(exc, "problem", None) or str(exc).splitlines()[0]
    if mark is not None:
        return DataFileError(_("%(file)s, Zeile %(line)s: kein gültiges YAML (%(problem)s)",
                               file=name, line=mark.line + 1, problem=problem))
    return DataFileError(_("%(file)s: kein gültiges YAML (%(problem)s)", file=name, problem=problem))


def _rel(path: Path, root: Path | None) -> str:
    if root is not None:
        try:
            return str(path.relative_to(root))
        except ValueError:
            pass
    return str(path)


class _Unsupported(Exception):
    pass


def plain(value: Any, _seen: set | None = None) -> Any:
    """``value`` as plain Python types (``CommentedMap`` → ``dict`` …); anything else raises."""
    seen = set() if _seen is None else _seen
    if isinstance(value, bool) or value is None:
        return bool(value) if value is not None else None
    if isinstance(value, str):
        return str(value)
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float) and math.isfinite(value):
        return float(value)
    if isinstance(value, (dict, list)):
        if id(value) in seen:        # the same object twice: an alias
            raise _Unsupported(_("Anker und Verweise (& und *) sind nicht erlaubt"))
        seen.add(id(value))
        if isinstance(value, dict):
            out = {}
            for k, v in value.items():
                if isinstance(k, (int, float)) and not isinstance(k, bool):
                    k = str(k)       # "1234:" typed by hand: the key is the text "1234"
                if not isinstance(k, str):
                    raise _Unsupported(_("Schlüssel %(key)s ist kein Text", key=repr(k)))
                if str(k) in out:    # 1234 and "1234" in a round-trip map: never keep just the last
                    raise _Unsupported(_("Schlüssel %(key)s kommt zweimal vor", key=repr(str(k))))
                out[str(k)] = plain(v, seen)
            return out
        return [plain(v, seen) for v in value]
    raise _Unsupported(_("Wert %(value)s wird nicht unterstützt", value=repr(value)[:60]))


# --------------------------------------------------------------- reading
_cache: OrderedDict[tuple, Any] = OrderedDict()
_cache_lock = threading.Lock()
CACHE_SIZE = 20000


def _stamp(path: Path) -> tuple | None:
    try:
        st = path.stat()
    except FileNotFoundError:
        return None
    return st.st_mtime_ns, st.st_ctime_ns, st.st_size, st.st_ino


def forget() -> None:
    """Drop every parsed file (the worker after each pass: an idle worker holds no member data)."""
    with _cache_lock:
        _cache.clear()


def _copy(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _copy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_copy(v) for v in value]
    return value


RACY_NS = 2_000_000_000   # a file changed in the last 2 s may change again with the same stamp


def load(path: Path, *, text: bool = False, numbers: bool = True, root: Path | None = None) -> Any:
    """The plain data in ``path`` (missing file: ``FileNotFoundError``). A fresh copy every time.
    ``numbers=False``: a number is read as text too (records without numbers: ``house_no: 12`` typed
    by hand is "12"); ``text=True``: every scalar is text."""
    stamp = _stamp(path)
    if stamp is None:
        raise FileNotFoundError(path)
    key = (str(path), text, numbers)
    with _cache_lock:
        hit = _cache.get(key)
        if hit is not None and hit[0] == stamp:
            _cache.move_to_end(key)
            return _copy(hit[1])
    data = loads(path.read_text(encoding="utf-8"), text=text, numbers=numbers, path=path, root=root)
    # a file changed within the file system's timestamp resolution could keep its stamp: such a
    # young file is not cached (it is parsed again until it is 2 s old)
    if time.time_ns() - stamp[0] > RACY_NS and _stamp(path) == stamp:
        with _cache_lock:
            _cache[key] = (stamp, data)
            _cache.move_to_end(key)
            while len(_cache) > CACHE_SIZE:
                _cache.popitem(last=False)
        return _copy(data)
    return data


def loads(raw: str, *, text: bool = False, numbers: bool = True, path: Path | None = None,
          root: Path | None = None) -> Any:
    try:
        data = pyyaml.load(raw, Loader=_FAST["text" if text else "read" if numbers else "nonum"])
        return plain(data)
    except (pyyaml.YAMLError, _Unsupported, ValueError, RecursionError) as exc:
        raise _broken(path or Path("?"), exc, root) from None


# --------------------------------------------------------------- writing
PRIORITY = ("id", "key", "number", "name", "title", "first_name", "last_name", "status")


def _order(key: str) -> tuple:
    return (PRIORITY.index(key), "") if key in PRIORITY else (len(PRIORITY), key)


def _fresh(value: Any, literal: bool = True) -> Any:
    """A new YAML node for plain ``value``: keys in ``_order``, multi-line text as ``|`` block."""
    if isinstance(value, dict):
        out = CommentedMap()
        for k in sorted(value, key=_order):
            out[k] = _fresh(value[k], literal)
        return out
    if isinstance(value, (list, tuple)):
        return CommentedSeq(_fresh(v, literal) for v in value)
    if isinstance(value, str) and _YAML_BREAKS.search(value):
        return DoubleQuotedScalarString(value)     # escaped (\N, \L, \P): never a raw line break
    if literal and isinstance(value, str) and "\n" in value and _LITERAL_OK.fullmatch(value):
        return LiteralScalarString(value)
    return value


# line breaks for YAML besides \n and \r, which the emitter would write as they are
_YAML_BREAKS = re.compile("[\x85\u2028\u2029]")


# text that reads back the same from a | block: no carriage return or other control characters, no
# trailing spaces on a line (anything else is written in quotes with escapes)
_LITERAL_OK = re.compile(r"(?:[^\x00-\x08\x0b-\x1f\x7f\x85\u2028\u2029\ufeff \t\n]|[ \t]+(?=[^ \t\n])|\n)*", re.S)


def _merge(old: Any, new: Any, where: tuple | None = None) -> Any:
    """``new`` (plain), reusing the nodes of ``old`` (round-trip) so their comments stay (``where``:
    the map around ``old`` and its key)."""
    if isinstance(old, CommentedMap) and isinstance(new, dict):
        for k in [k for k in old if k not in new]:
            _drop_key(old, k)
        for k, v in new.items():
            if k in old:
                merged = _merge(old[k], v, (old, k))
                if merged is not old[k]:
                    old[k] = merged
            else:
                _insert_key(old, k, v)
        return old
    if isinstance(old, CommentedSeq) and isinstance(new, (list, tuple)):
        return _merge_seq(old, new, where)
    if _same(old, new):
        return old           # an unchanged scalar keeps its quoting and style
    return _fresh(new)


def _ident(value: Any) -> Any:
    """What makes two list items the same item: the ``id`` of a record, else the whole value."""
    try:
        value = plain(value)
    except _Unsupported:
        return object()
    if isinstance(value, dict) and value.get("id") is not None:
        return ("id", repr(value["id"]))
    return ("value", repr(value))


def _merge_seq(old: CommentedSeq, new: list | tuple, where: tuple | None = None) -> CommentedSeq:
    """The list ``new`` in the node ``old``: items that stay keep their comments (matched by ``id``
    or by value, in order), a changed record without ``id`` at the same place is merged. The
    comment lines between two items introduce the next one and move with it; those above a removed
    item and those after the last item (they introduce the next key) stay where they were."""
    if _same(old, new):
        return old
    if not len(old):
        return _fresh(list(new))           # also a hand-written "[]": block style from now on
    slot = where[0].ca.items.get(where[1]) if where else None
    items = list(old)
    lead = [""] + [_take_following(old, i) for i in range(len(items) - 1)]
    tail = _take_following(old, len(items) - 1)
    notes = [old.ca.items.get(i) for i in range(len(items))]
    del old[:]
    old.ca.items.clear()
    pending = ""

    def add(value: Any, note: Any = None, before: str = "") -> None:
        nonlocal pending
        text, pending = pending + before, ""
        if text and len(old):
            _give_following(old, len(old) - 1, text)
        elif text:      # above the first item: where the key's comments are, if it has some
            token = CommentToken(text, CommentMark(0))
            if slot is not None and len(slot) > 3 and slot[3]:
                slot[3] = list(slot[3]) + [token]
            else:
                if old.ca.comment is None:
                    old.ca.comment = [None, []]
                old.ca.comment[1] = list(old.ca.comment[1] or []) + [token]
        old.append(value)
        if note is not None:
            old.ca.items[len(old) - 1] = note

    ops = difflib.SequenceMatcher(None, [_ident(o) for o in items], [_ident(v) for v in new],
                                  autojunk=False).get_opcodes()
    for tag, i1, i2, j1, j2 in ops:
        for k in range(max(i2 - i1, j2 - j1)):
            oi, ni = i1 + k, j1 + k
            if oi < i2 and ni < j2 and (tag == "equal" or (
                    isinstance(items[oi], CommentedMap) and isinstance(new[ni], dict) and "id" not in new[ni])):
                add(_merge(items[oi], new[ni]), notes[oi], lead[oi])
                continue
            if oi < i2:                     # a removed item: the lines above it stay
                pending += lead[oi]
            if ni < j2:
                add(_fresh(new[ni]))
    if len(old):
        _give_following(old, len(old) - 1, pending + tail)
        return old
    out = _fresh([])                        # now empty: "key: []", the lines after it stay
    if where and pending + tail:
        holder, key = where
        holder[key] = out
        _give_following(holder, key, pending + tail)
    return out


def _same(old: Any, new: Any) -> bool:
    try:
        return plain(old) == new and type(plain(old)) is type(new)
    except _Unsupported:
        return False


def _comment_slot(node: CommentedMap | CommentedSeq, key: Any, create: bool = False) -> tuple[list, int] | None:
    """Where the comment lines after the value of ``node[key]`` are kept, as (list, position): on
    the key (map: position 2) or item (list: position 0) itself, or for a nested map or list on its
    last key or item (ruamel keeps a comment line with the value before it)."""
    value = node[key]
    if isinstance(value, CommentedMap) and value:
        return _comment_slot(value, list(value)[-1], create)
    if isinstance(value, CommentedSeq) and value:
        return _comment_slot(value, len(value) - 1, create)
    pos = 2 if isinstance(node, CommentedMap) else 0
    slot = node.ca.items.get(key)
    if slot is None:
        if not create:
            return None
        slot = node.ca.items[key] = [None, None, None, None]
    while len(slot) <= pos:
        slot.append(None)
    return slot, pos


def _split_following(slot: list, pos: int) -> str:
    """Remove and return the comment lines after a value's line from ``slot[pos]``; a comment at the
    end of the value's own line stays."""
    if slot[pos] is None:
        return ""
    value = slot[pos].value
    if value.startswith("#"):
        eol, __, rest = value.partition("\n")
        eol += "\n"
    else:
        eol, rest = None, value[1:] if value.startswith("\n") else value
    if not rest:
        return ""
    slot[pos] = None if eol is None else CommentToken(eol, slot[pos].start_mark)
    return rest


def _take_following(node: CommentedMap | CommentedSeq, key: Any) -> str:
    """Remove and return the comment lines after ``node[key]``'s line (they introduce the next key
    or item); a comment at the end of the value's own line stays."""
    where = _comment_slot(node, key)
    return _split_following(*where) if where else ""


def _take_following_note(note: list | None, value: Any) -> str:
    """The comment lines after a list item that is removed (``note``: its comments in the list)."""
    if isinstance(value, (CommentedMap, CommentedSeq)) and value:
        return _take_following(value, list(value)[-1] if isinstance(value, CommentedMap) else len(value) - 1)
    return _split_following(note, 0) if note else ""


def _give_following(node: CommentedMap | CommentedSeq, key: Any, rest: str) -> None:
    """Put comment lines ``rest`` after ``node[key]``'s line (after what is there already)."""
    if not rest:
        return
    where = _comment_slot(node, key, create=True)
    if where is None:
        return
    slot, pos = where
    if slot[pos] is None:
        slot[pos] = CommentToken("\n" + rest, CommentMark(0))
    else:
        slot[pos] = CommentToken(slot[pos].value + rest, slot[pos].start_mark)


def _drop_key(cm: CommentedMap, key: str) -> None:
    """Remove ``key``; the comment lines after its value belong to the next key: they stay."""
    keys = list(cm)
    idx = keys.index(key)
    rest = _take_following(cm, key)
    del cm[key]
    cm.ca.items.pop(key, None)
    if rest and idx > 0:
        _give_following(cm, keys[idx - 1], rest)


def _insert_key(cm: CommentedMap, key: str, value: Any) -> None:
    """Add ``key`` where it sorts (``_order``) among the keys there; the comment lines that
    introduce the next key stay right above it."""
    keys = list(cm)
    pos = next((i for i, existing in enumerate(keys) if _order(existing) > _order(key)), len(keys))
    rest = _take_following(cm, keys[pos - 1]) if 0 < pos < len(keys) else ""
    cm.insert(pos, key, _fresh(value))
    _give_following(cm, key, rest)


def _jsonish(value: Any) -> Any:
    """What ``json.dump`` accepted before: plain types, tuples as lists, int keys as text."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if isinstance(k, int) and not isinstance(k, bool):
                k = str(k)
            if not isinstance(k, str):
                raise TypeError(f"key {k!r} is not text")
            if str(k) in out:        # {1: …, "1": …}: one would be lost
                raise TypeError(f"key {k!r} twice")
            out[str(k)] = _jsonish(v)
        return out
    if isinstance(value, (list, tuple)):
        return [_jsonish(v) for v in value]
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        return str(value)
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float) and math.isfinite(value):
        return float(value)
    raise TypeError(f"{type(value).__name__} is not a plain value: {value!r}"[:200])


def _textify(value: Any) -> Any:
    """``value`` as ``text=True`` reads it back (every scalar a text, null stays None)."""
    if isinstance(value, dict):
        return {k: _textify(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_textify(v) for v in value]
    if isinstance(value, bool):
        return "true" if value else "false"
    return value if value is None or isinstance(value, str) else str(value)


def _emit(node: Any) -> str:
    buf = io.StringIO()
    _get("dump").dump(node, buf)
    out = buf.getvalue()
    return out if out.endswith("\n") else out + "\n"


def dumps(data: Any, existing: str | None = None, *, header: str = "", text: bool = False) -> str:
    """The YAML text for plain ``data``: ``existing`` (the file as it is) updated in place, or new.

    The text is read back before it is returned: it must give ``data`` again (else the file is
    written fresh without ``|`` blocks; a value that still does not come back is a bug: ``ValueError``).
    """
    data = _jsonish(data)
    node = None
    if existing is not None and existing.strip():
        try:
            node = _get("rt-text" if text else "rt-read").load(existing)
        except (YAMLError, MarkedYAMLError, ValueError, RecursionError):
            node = None      # a broken file is rewritten from scratch (only reachable after a hand edit)
    if isinstance(node, CommentedMap) and isinstance(data, dict):
        node = _merge(node, data)
    else:
        node = _fresh(data)
        if header and isinstance(node, CommentedMap) and node:
            node.yaml_set_start_comment(header)
    expect = _textify(data) if text else data
    out = _emit(node)
    if _reads_back(out, expect, text):
        return out
    node = _fresh(data, literal=False)
    if header and isinstance(node, CommentedMap) and node:
        node.yaml_set_start_comment(header)
    out = _emit(node)
    if not _reads_back(out, expect, text):
        raise ValueError("YAML output does not read back the same")
    return out


def _reads_back(out: str, expect: Any, text: bool) -> bool:
    try:
        return loads(out, text=text) == expect
    except DataFileError:
        return False


def tmp_name(path: Path) -> Path:
    # unique per writer: two processes writing the same file must not share a temp file
    return path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")


def save(path: Path, data: Any, *, header: str = "", text: bool = False) -> None:
    """Write ``data`` to ``path`` atomically (``dumps`` on what is there now)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else None
    out = dumps(data, existing, header=header, text=text)
    tmp = tmp_name(path)
    tmp.write_text(out, encoding="utf-8")
    os.replace(tmp, path)
