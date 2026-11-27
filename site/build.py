"""Build the Zäme website (GitLab Pages) from site/ into a folder of plain files.

    python site/build.py [public]

The pages are Markdown files with a YAML header in site/content/<lang>/<slug>.md, the news (releases
and the like, with a date) in site/news/<lang>/<slug>.md, committed to the repository (an editor in
site/admin/, if there is one, is copied to /admin/). The news list /news/ and its menu entry appear
with the first news of a language. German is at the root,
the other languages under /fr/ and /en/. The built feature guides and comparisons (docs/*.html
and *.pdf, made by docs/build_docs.py) are copied to /docs/. Links and images in the pages are
written from the site's root (/media/x.png, /docs/FEATURES.de.html) and come out relative, so the
site works at any address, also below a path like https://group.gitlab.io/zaeme/.

Needs only `markdown` and `pyyaml`; no network, no browser.
"""
from __future__ import annotations

import html
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from string import Template

import markdown
import yaml

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
DOCS = ROOT / "docs"

LANGS = ("de", "fr", "en")          # the first is the default, at the root
TEXT = {
    "de": {"news": "Neuigkeiten", "features": "Funktionen", "comparison": "Vergleich", "source": "Quellcode", "suffix": ".de"},
    "fr": {"news": "Actualités", "features": "Fonctionnalités", "comparison": "Comparaison", "source": "Code source", "suffix": ".fr"},
    "en": {"news": "News", "features": "Features", "comparison": "Comparison", "source": "Source code", "suffix": ""},
}
FRONT = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)


class SiteError(Exception):
    """A page that can't be built (shown with its file)."""


def prefix(lang: str) -> str:
    return "" if lang == LANGS[0] else f"{lang}/"


MONTHS = {
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    "en": "January February March April May June July August September October November December",
}


def menu_order(value: object, name: Path) -> int:
    """The header's `order` (0 counts; missing or empty is 99, the end of the menu)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return 99
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and re.fullmatch(r"\s*-?\d+\s*", value):
        return int(value)
    raise SiteError(f"{name}: order has to be a whole number, not {value!r}")


def read_page(path: Path, news: bool = False) -> dict:
    name = path.relative_to(ROOT)
    m = FRONT.match(path.read_text(encoding="utf-8"))
    if not m:
        raise SiteError(f"{name}: the page has to start with a header between --- lines")
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise SiteError(f"{name}: header: {e}") from None
    if not isinstance(meta, dict) or not str(meta.get("title") or "").strip():
        raise SiteError(f"{name}: the header needs a title")
    page = {"key": path.stem, "title": str(meta["title"]), "menu": str(meta.get("menu") or meta["title"]),
            "description": str(meta.get("description") or ""), "order": menu_order(meta.get("order"), name),
            "hidden": bool(meta.get("hidden")), "body": m.group(2)}
    if news:
        try:
            page["date"] = date.fromisoformat(str(meta.get("date"))[:10])
        except ValueError:
            raise SiteError(f"{name}: the header needs a date (2026-12-03)") from None
        page["key"] = f"news/{path.stem}"
    return page


def pages(lang: str) -> list[dict]:
    """The pages of a language, in menu order."""
    folder = SITE / "content" / lang
    found = [read_page(p) for p in sorted(folder.glob("*.md"))] if folder.is_dir() else []
    return sorted(found, key=lambda p: (p["order"], p["key"]))


def news(lang: str) -> list[dict]:
    """The news of a language (site/news/<lang>/), newest first."""
    folder = SITE / "news" / lang
    found = [read_page(p, news=True) for p in sorted(folder.glob("*.md"))] if folder.is_dir() else []
    return sorted(found, key=lambda p: (p["date"], p["key"]), reverse=True)


def url(lang: str, key: str) -> str:
    """The address of a page from the site's root: index, install, news/ (the list), news/<slug>."""
    if key == "index":
        return prefix(lang)
    return prefix(lang) + (key if key.endswith("/") else f"{key}.html")


def long_date(d: date, lang: str) -> str:
    month = MONTHS[lang].split()[d.month - 1]
    return f"{d.day}. {month} {d.year}" if lang == "de" else f"{d.day} {month} {d.year}"


def relative(text: str, depth: int) -> str:
    """Links and images from the site's root (`/x`, not `//host`) relative to a page `depth` folders down."""
    up = "../" * depth or "./"
    return re.sub(r'((?:href|src)=")/(?!/)', lambda m: m.group(1) + up, text)


def md(text: str) -> str:
    return markdown.markdown(text, extensions=["tables", "attr_list", "sane_lists", "fenced_code"])


def news_list(posts: list[dict], lang: str) -> str:
    items = "".join(
        f'<li><time datetime="{p["date"].isoformat()}">{long_date(p["date"], lang)}</time>'
        f'<a href="/{url(lang, p["key"])}">{html.escape(p["title"])}</a>'
        + (f'<p>{html.escape(p["description"])}</p>' if p["description"] else "") + "</li>"
        for p in posts)
    return f'<ul class="news">{items}</ul>'


def render(page: dict, lang: str, site: dict[str, dict], settings: dict, template: Template) -> str:
    """One page in the frame: menu of its language, links to the same page in the other languages."""
    text = TEXT[lang]
    key = page["key"]
    on = lambda yes: ' class="on"' if yes else ""  # noqa: E731
    menu = [f'<a href="/{url(lang, p["key"])}"{on(p["key"] == key)}>{html.escape(p["menu"])}</a>'
            for p in site[lang]["pages"] if not p["hidden"]]
    if site[lang]["news"]:
        menu.append(f'<a href="/{url(lang, "news/")}"{on(key.startswith("news/"))}>{text["news"]}</a>')
    menu += [f'<a href="/docs/FEATURES{text["suffix"]}.html">{text["features"]}</a>',
             f'<a href="/docs/COMPARISON{text["suffix"]}.html">{text["comparison"]}</a>']
    langs, alternates = [], []
    for other in LANGS:
        if key in site[other]["keys"]:
            langs.append(f'<a href="/{url(other, key)}" hreflang="{other}"{on(other == lang)}>{other}</a>')
            alternates.append(f'<link rel="alternate" hreflang="{other}" href="/{url(other, key)}">')
    pdfs = (f'<a href="/docs/FEATURES{text["suffix"]}.pdf">{text["features"]}</a> · '
            f'<a href="/docs/COMPARISON{text["suffix"]}.pdf">{text["comparison"]}</a>')
    if key == "news/":
        body = news_list(site[lang]["news"], lang)
    elif "date" in page:
        body = (f'<p class="date"><time datetime="{page["date"].isoformat()}">{long_date(page["date"], lang)}'
                f'</time> · <a href="/{url(lang, "news/")}">{text["news"]}</a></p>') + md(page["body"])
    else:
        body = md(page["body"])
    out = template.substitute(
        lang=lang, title=html.escape(page["title"]), name=html.escape(settings["name"]),
        description=html.escape(page["description"]), home="/" + url(lang, "index"), menu="".join(menu),
        langs="".join(langs), alternates="\n".join(alternates), body=body, pdfs=pdfs,
        repo=html.escape(settings["repo"]), source=text["source"])
    return relative(out, url(lang, key).count("/"))


def copy_docs(out: Path, settings: dict) -> None:
    """The built guides and comparisons with their pictures; links to other .md files go to the repository."""
    target = out / "docs"
    target.mkdir(parents=True, exist_ok=True)
    blob = f'{settings["repo"]}/-/blob/{settings["branch"]}/docs/'
    for name in ("FEATURES", "COMPARISON"):
        for suffix in (TEXT[lang]["suffix"] for lang in LANGS):
            for ext in ("html", "pdf"):
                src = DOCS / f"{name}{suffix}.{ext}"
                if not src.exists():
                    raise SiteError(f"docs/{src.name} is missing: build it with docs/build_docs.py")
                if ext == "html":
                    text = src.read_text(encoding="utf-8")
                    text = re.sub(r'href="([\w.-]+\.md)(#[^"]*)?"', lambda m: f'href="{blob}{m.group(1)}{m.group(2) or ""}"', text)
                    (target / src.name).write_text(text, encoding="utf-8")
                else:
                    shutil.copy2(src, target / src.name)
    for folder in ("assets", "screenshots"):
        shutil.copytree(DOCS / folder, target / folder, dirs_exist_ok=True)


def build(out: Path) -> list[Path]:
    settings = yaml.safe_load((SITE / "settings.yml").read_text(encoding="utf-8")) or {}
    for key in ("name", "repo", "branch"):
        if not settings.get(key):
            raise SiteError(f"site/settings.yml: {key} is missing")
    template = Template((SITE / "template.html").read_text(encoding="utf-8"))
    site = {}
    for lang in LANGS:
        lang_pages, lang_news = pages(lang), news(lang)
        index = [{"key": "news/", "title": TEXT[lang]["news"], "description": ""}] if lang_news else []
        everything = lang_pages + lang_news + index
        site[lang] = {"pages": lang_pages, "news": lang_news, "all": everything,
                      "keys": {p["key"] for p in everything}}
    if "index" not in site[LANGS[0]]["keys"]:
        raise SiteError(f"site/content/{LANGS[0]}/index.md is missing: it is the start page")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    written = []
    for lang in LANGS:
        for page in site[lang]["all"]:
            path = out / url(lang, page["key"])
            if page["key"].endswith("/") or page["key"] == "index":
                path = path / "index.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render(page, lang, site, settings, template), encoding="utf-8")
            written.append(path)
    shutil.copy2(SITE / "site.css", out / "site.css")
    shutil.copytree(SITE / "media", out / "media", ignore=shutil.ignore_patterns(".gitkeep"))
    if (SITE / "admin").is_dir():
        shutil.copytree(SITE / "admin", out / "admin")
    copy_docs(out, settings)
    return written


def main(argv: list[str]) -> int:
    out = Path(argv[1] if len(argv) > 1 else ROOT / "public").resolve()
    try:
        written = build(out)
    except SiteError as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 1
    print(f"{len(written)} Seiten in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
