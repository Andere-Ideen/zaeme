"""Translations (German / French / Italian / English).

These are the API's own texts (error messages, labels the API sends, defaults written into a
new association); the web app's texts live in ``frontend/src/locale/``.

German is the source language: every user-visible string is written in German and
wrapped in ``_()``. ``locale/fr.json``, ``locale/it.json`` and ``locale/en.json`` map the German
text to its translation; a missing entry falls back to German.

Placeholders use Python's ``%(name)s`` syntax so that word order can differ between
languages: ``_("Rechnung %(number)s erstellt.", number=no)``.

The current language lives in a context variable that the web layer sets for each
request (see :class:`LanguageMiddleware`); outside a request it is the default.
Module-level labels (statuses, roles, chart of accounts …) are marked with ``N_()``
and translated where they are shown.
"""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs

LANGUAGES = {"de": "Deutsch", "fr": "Français", "it": "Italiano", "en": "English"}
DEFAULT = "de"
COOKIE = "zaeme_lang"
LOCALE_DIR = Path(__file__).parent.parent / "locale"

_current: ContextVar[str] = ContextVar("zaeme_lang", default=DEFAULT)

# translation domains of the external modules: key -> folder with fr/it/en.json (set by
# ``modules.activate()``). A domain's catalog is never merged into core's.
DOMAINS: dict[str, Path] = {}


@lru_cache(maxsize=None)
def catalog(lang: str, domain: str | None = None) -> dict[str, str]:
    folder = DOMAINS.get(domain) if domain else LOCALE_DIR
    path = folder / f"{lang}.json" if folder else None
    if lang == DEFAULT or path is None or not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def get_lang() -> str:
    return _current.get()


def set_lang(lang: str | None) -> str:
    lang = normalize(lang) or DEFAULT
    _current.set(lang)
    return lang


@contextmanager
def using(lang: str | None):
    """Temporarily switch the language (e.g. to create data in the association's language)."""
    token = _current.set(normalize(lang) or DEFAULT)
    try:
        yield
    finally:
        _current.reset(token)


def normalize(lang: str | None) -> str | None:
    lang = (lang or "").strip().lower()[:2]
    return lang if lang in LANGUAGES else None


def gettext(message: str) -> str:
    """Translate without formatting (used by Jinja's i18n extension, which formats itself)."""
    if not message:
        return message
    return catalog(get_lang()).get(message) or message


def _(message: str, **params) -> str:
    text = gettext(message)
    return text % params if params else text


def N_(message: str) -> str:
    """Mark a string for translation without translating it (translated where it is shown)."""
    return message


def translate_in(domain: str | None, message: str, **params) -> str:
    """Translate in a module's domain: its catalog first, then core's, then the German source."""
    if not message:
        return message
    lang = get_lang()
    text = (catalog(lang, domain).get(message) if domain else None) or catalog(lang).get(message) or message
    return text % params if params else text


def translator(domain: str):
    """``(_, N_)`` for an external module: ``_ , N_ = translator("hello")`` in its code."""
    def gettext_in(message: str, **params) -> str:
        return translate_in(domain, message, **params)
    return gettext_in, N_


def pick_language(query: str | None, cookie: str | None, accept: str | None, default: str | None) -> str:
    """?lang= beats the cookie, the cookie beats the browser, the browser beats the association default."""
    for candidate in (query, cookie):
        if normalize(candidate):
            return normalize(candidate)  # type: ignore[return-value]
    for part in (accept or "").split(","):
        lang = normalize(part.split(";")[0])
        if lang:
            return lang
    return normalize(default) or DEFAULT


class LanguageMiddleware:
    """ASGI middleware: choose the language for each request and remember a ``?lang=`` choice in a cookie.

    It must run in the same task as the app so the context variable reaches the handlers.
    """

    def __init__(self, app, default=lambda: DEFAULT):
        self.app = app
        self.default = default

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        requested = normalize((parse_qs(scope.get("query_string", b"").decode("latin-1")).get("lang") or [""])[0])
        cookie = SimpleCookie()
        try:
            cookie.load(headers.get("cookie", ""))
        except Exception:  # malformed cookie header
            pass
        saved = cookie[COOKIE].value if COOKIE in cookie else None
        lang = set_lang(pick_language(requested, saved, headers.get("accept-language"), self.default()))
        scope.setdefault("state", {})["lang"] = lang

        async def send_with_cookie(message):
            if message["type"] == "http.response.start" and requested and requested != saved:
                value = f"{COOKIE}={requested}; Path=/; Max-Age=31536000; SameSite=Lax"
                message.setdefault("headers", []).append((b"set-cookie", value.encode("latin-1")))
            await send(message)

        await self.app(scope, receive, send_with_cookie)


# ---------------------------------------------------------------- catalog maintenance
def source_messages(root: Path | None = None) -> set[str]:
    """All German source strings used in the code (``_()``/``N_()`` calls; UI texts are in frontend/)."""
    import ast

    root = root or Path(__file__).parent.parent
    found: set[str] = set()
    for path in root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, str):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
                if name in ("_", "N_"):
                    found.add(node.args[0].value)
    return found


def check_catalogs(root: Path | None = None, locale: Path | None = None) -> dict[str, dict[str, list[str]]]:
    """Missing and unused entries per language, and entries whose placeholders differ.

    With ``root`` and ``locale``: an external module's package against its own catalogs; texts
    that core's catalog translates count as translated (the lookup falls back to core)."""
    msgs = source_messages(root)
    report = {}
    for lang in LANGUAGES:
        if lang == DEFAULT:
            continue
        if locale is None:
            cat, core = catalog(lang), {}
        else:
            path = locale / f"{lang}.json"
            cat = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            core = catalog(lang)
        report[lang] = {
            "missing": sorted(msgs - set(cat) - set(core)),
            "unused": sorted(set(cat) - msgs),
            "placeholders": sorted(k for k, v in cat.items() if _placeholders(k) != _placeholders(v)),
        }
    return report


def module_paths(package: str) -> tuple[Path, Path]:
    """The source folder of an installed module package and its ``locale/`` folder."""
    import importlib.util

    spec = importlib.util.find_spec(package)
    if spec is None or not spec.submodule_search_locations:
        raise SystemExit(f"Paket {package} nicht gefunden")
    root = Path(next(iter(spec.submodule_search_locations)))
    return root, root / "locale"


def _placeholders(text: str) -> set[str]:
    return set(re.findall(r"%\((\w+)\)", text))


if __name__ == "__main__":  # python -m zaeme.core.i18n [--module <package>] -> what the catalogs are missing
    import sys

    problems = 0
    args = sys.argv[1:]
    report = check_catalogs(*module_paths(args[1])) if args[:1] == ["--module"] and len(args) == 2 else check_catalogs()
    for lang, rep in report.items():
        for kind, items in rep.items():
            for item in items:
                problems += kind != "unused"
                print(f"{lang} {kind}: {item}")
    sys.exit(1 if problems else 0)
