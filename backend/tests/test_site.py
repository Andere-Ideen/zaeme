"""The website (site/build.py): it builds from the committed pages, and every link inside it resolves."""
import importlib.util
import re
import shutil
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"


def load_build():
    spec = importlib.util.spec_from_file_location("site_build", SITE / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "public"
    load_build().build(out)
    return out


def test_every_language_has_the_same_pages():
    build = load_build()
    slugs = {lang: [p["key"] for p in build.pages(lang)] for lang in build.LANGS}
    assert slugs["de"][0] == "index"
    assert all(s == slugs["de"] for s in slugs.values()), slugs


def test_pages_and_docs_are_there(built):
    paths = ["index.html", "install.html", "fr/index.html", "en/install.html", "site.css",
             "docs/FEATURES.de.html", "docs/COMPARISON.fr.pdf", "docs/assets/wordmark.svg"]
    for path in paths:
        assert (built / path).is_file(), path
    page = (built / "fr" / "index.html").read_text()
    assert '<html lang="fr">' in page and 'href="../site.css"' in page
    assert '<a href="../fr/" class="on">Accueil</a>' in page


def test_every_local_link_resolves(built):
    """Links from the root (/x) come out relative, so the site works below any path."""
    for page in built.rglob("*.html"):
        if page.parent.name == "docs" and page.parent.parent == built:
            continue                                # the guides: built by docs/build_docs.py
        if page.parent.name == "admin":
            continue
        base = "http://site/" + page.relative_to(built).as_posix()
        for ref in re.findall(r'(?:href|src)="([^"#]*)', page.read_text()):
            url = urlparse(urljoin(base, ref))
            if url.netloc != "site" or not ref:
                continue
            assert not ref.startswith("/"), (page, ref)
            target = built / url.path.lstrip("/")
            if url.path.endswith("/"):
                target = target / "index.html"
            assert target.is_file(), (page, ref)


def test_guides_link_the_repository_instead_of_markdown_files(built):
    text = (built / "docs" / "FEATURES.html").read_text()
    assert not re.search(r'href="[\w.-]+\.md', text)
    branch = yaml.safe_load((SITE / "settings.yml").read_text())["branch"]
    assert f"/-/blob/{branch}/docs/HOSTING.md" in text


def test_a_page_without_title_is_a_clear_error(tmp_path, monkeypatch):
    build = load_build()
    site = tmp_path / "site"
    shutil.copytree(SITE, site, ignore=shutil.ignore_patterns("__pycache__"))
    (site / "content" / "de" / "broken.md").write_text("---\nmenu: x\n---\ntext\n")
    monkeypatch.setattr(build, "SITE", site)
    monkeypatch.setattr(build, "ROOT", tmp_path)
    with pytest.raises(build.SiteError, match="broken.md: the header needs a title"):
        build.pages("de")
    (site / "content" / "de" / "broken.md").write_text("no header\n")
    with pytest.raises(build.SiteError, match="broken.md: the page has to start with a header"):
        build.pages("de")




@pytest.fixture
def site_copy(tmp_path, monkeypatch):
    """A copy of site/ to change, with the build pointed at it."""
    build = load_build()
    site = tmp_path / "site"
    shutil.copytree(SITE, site, ignore=shutil.ignore_patterns("__pycache__", "news"))
    monkeypatch.setattr(build, "SITE", site)
    monkeypatch.setattr(build, "ROOT", tmp_path)
    return build, site


def test_no_news_no_menu_entry(site_copy, tmp_path):
    build, site = site_copy
    build.build(tmp_path / "out")
    assert not (tmp_path / "out" / "news").exists()
    assert "Neuigkeiten" not in (tmp_path / "out" / "index.html").read_text()


def test_news_list_and_posts(site_copy, tmp_path):
    build, site = site_copy
    (site / "news" / "de").mkdir(parents=True)
    (site / "news" / "de" / "2026-12-03-release-1.md").write_text(
        "---\ntitle: Zäme 1.0\ndate: 2026-12-03\ndescription: Die erste Version.\n---\nEndlich da.\n")
    (site / "news" / "de" / "2026-11-01-vorschau.md").write_text("---\ntitle: Vorschau\ndate: '2026-11-01'\n---\nBald.\n")
    (site / "news" / "en").mkdir(parents=True)
    (site / "news" / "en" / "2026-12-03-release-1.md").write_text("---\ntitle: Zäme 1.0\ndate: 2026-12-03\n---\nHere.\n")
    out = tmp_path / "out"
    build.build(out)
    listing = (out / "news" / "index.html").read_text()
    assert listing.index("Zäme 1.0") < listing.index("Vorschau")                 # newest first
    assert "3. Dezember 2026" in listing and "Die erste Version." in listing
    assert 'href="../news/2026-12-03-release-1.html"' in listing and 'href="../site.css"' in listing
    post = (out / "news" / "2026-12-03-release-1.html").read_text()
    assert "Endlich da." in post and '<a href="../news/" class="on">Neuigkeiten</a>' in post
    # the same post in English; the preview only in German
    assert 'hreflang="en"' in post
    assert 'hreflang="en"' not in (out / "news" / "2026-11-01-vorschau.html").read_text()
    assert "3 December 2026" in (out / "en" / "news" / "index.html").read_text()
    # French has no news: no list, no menu entry
    assert not (out / "fr" / "news").exists() and "Actualités" not in (out / "fr" / "index.html").read_text()
    assert '<a href="./news/">Neuigkeiten</a>' in (out / "index.html").read_text()


def test_menu_order_keeps_zero_and_rejects_text(site_copy):
    build, site = site_copy
    page = site / "content" / "de" / "zzz-first.md"
    page.write_text("---\ntitle: Zuerst\norder: 0\n---\ntext\n")
    found = build.pages("de")
    assert found[0]["key"] == "zzz-first" and found[0]["order"] == 0
    for empty in ("", "order:\n", "order: ''\n"):
        page.write_text(f"---\ntitle: Ohne\n{empty}---\ntext\n")
        assert next(p for p in build.pages("de") if p["key"] == "zzz-first")["order"] == 99
    page.write_text("---\ntitle: Quote\norder: '3'\n---\ntext\n")
    assert next(p for p in build.pages("de") if p["key"] == "zzz-first")["order"] == 3
    for bad in ("zwei", "1.5", "true", "[1]"):
        page.write_text(f"---\ntitle: Kaputt\norder: {bad}\n---\ntext\n")
        with pytest.raises(build.SiteError, match="zzz-first.md: order has to be a whole number"):
            build.pages("de")


def test_news_needs_a_date(site_copy):
    build, site = site_copy
    (site / "news" / "de").mkdir(parents=True)
    (site / "news" / "de" / "x.md").write_text("---\ntitle: Ohne Datum\n---\ntext\n")
    with pytest.raises(build.SiteError, match="x.md: the header needs a date"):
        build.news("de")
