#!/usr/bin/env python3
"""Build the feature guide: screenshots + HTML + PDF.

    .venv/bin/pip install -e 'backend[docs]'
    .venv/bin/python docs/build_docs.py              # build the SPA, screenshots + HTML + PDF
    .venv/bin/python docs/build_docs.py --no-shots   # only rebuild HTML + PDF after editing the .md

The guide exists in three languages: ``FEATURES.md`` (English), ``FEATURES.de.md`` (German) and
``FEATURES.fr.md`` (French). Edit the Markdown, then re-run. Images use the Markdown title as caption:
``![alt text](screenshots/en/x.png "Caption shown under the image")``.

Screenshots are taken per language (``screenshots/<lang>/``) from a demo association created in that
language, so the UI in each guide matches its text.

Screenshots show the real SPA (``frontend/dist``, built with ``npm run build`` unless ``--no-build``)
against the API running in-process on a freshly generated demo association, so they never contain
real member data. Needs a Chromium/Chrome binary (``--chrome`` or $CHROME, default: chromium) and,
for the PDF letter, ``pdftoppm`` (poppler-utils).
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
FRONTEND = ROOT / "frontend"
DIST = FRONTEND / "dist"
SHOTS = DOCS / "screenshots"
SOURCES = {"en": DOCS / "FEATURES.md", "de": DOCS / "FEATURES.de.md", "fr": DOCS / "FEATURES.fr.md"}
COMPARISONS = {"en": DOCS / "COMPARISON.md", "de": DOCS / "COMPARISON.de.md", "fr": DOCS / "COMPARISON.fr.md"}
YEAR = dt.date.today().year
PASSWORD = "demo-passwort-1"
APPLICANT = "M0007"  # the application added to the demo below
HOST = "verein.example.ch"  # shown instead of 127.0.0.1:<port> (e.g. the /apply link in the settings)
LOCALES = {"de": "de-CH", "fr": "fr-CH", "en": "en-GB"}  # Swiss date formats in date inputs

# (file name, login, SPA path, width, height). Width 0: the path is a PDF from the API, and its
# first page rendered with pdftoppm instead.
PAGES = [
    ("01-login", None, "/login", 1280, 640),
    ("02-dashboard-admin", "anna", "/", 1420, 660),
    ("03-me", "dario", "/me", 1280, 900),
    ("04-resign", "dario", "/me/resign", 1280, 560),
    ("05-members", "anna", "/members", 1420, 640),
    ("06-member-detail", "anna", "/members/M0004", 1420, 1080),
    ("07-finance", "beat", "/finance", 1280, 820),
    ("08-book-expense", "beat", "/finance/book?kind=expense", 1280, 700),
    ("09-account-ledger", "beat", "/finance/journal?account={bank}", 1280, 600),
    ("10-voucher", "beat", f"/finance/txn/{YEAR}-0001", 1280, 560),
    ("11-invoices", "beat", "/invoices?status=all", 1280, 760),
    ("12-invoice-qr", "dario", f"/invoices/R{YEAR}-0001", 1280, 1000),
    ("13-annual-accounts", "beat", "/reports", 1280, 1240),
    ("14-year-close", "beat", "/finance/close", 1280, 640),
    ("15-logins-roles", "anna", "/admin/users", 1420, 900),
    ("16-settings", "anna", "/admin/settings", 1420, 1260),
    ("17-data-backup", "anna", "/admin/data", 1420, 760),
    ("18-mobile", "dario", "/", 390, 700),
    ("19-forbidden", "dario", "/members", 1280, 420),
    ("20-reminders", "beat", "/invoices/reminders", 1280, 640),
    ("21-invoice-pdf", "beat", f"/api/invoices/R{YEAR}-0001/pdf", 0, 0),
    ("22-apply", None, "/apply", 1280, 1100),
    ("23-application", "anna", f"/members/{APPLICANT}", 1420, 1000),
    ("24-groups", "anna", "/groups", 1420, 700),
    ("25-group", "carla", "/groups/fest", 1280, 1180),
    ("26-meeting", "dario", "/groups/fest/meetings/{meeting}", 1280, 1000),
    ("27-poll", "beat", "/groups/fest/meetings/{poll}", 1280, 860),
    ("28-dates", "dario", "/dates", 1280, 560),
    ("29-budget", "beat", "/finance/budget", 1280, 980),
    ("30-bank", "beat", "/finance/bank", 1280, 600),
    ("31-modules", "anna", "/admin/modules", 1420, 1080),
    ("32-households", "anna", "/households", 1420, 640),
    ("33-projects", "beat", "/finance/projects", 1280, 760),
    ("34-circular", "anna", "/members/mail", 1420, 920),
    ("35-assembly", "anna", "/assembly/{assembly}", 1420, 1180),
    ("36-expenses", "beat", "/finance/expenses", 1280, 740),
    ("37-donations", "beat", "/donations", 1280, 860),
    ("38-inventory", "anna", "/inventory", 1420, 760),
    ("39-documents", "anna", "/documents", 1420, 700),
    ("40-events", "anna", "/events", 1420, 640),
    ("41-event", "anna", "/events/{event}", 1420, 1000),
    ("42-signup", None, "/signup/{event}", 1280, 1000),
    ("43-address-books", "anna", "/address-books", 1420, 760),
    ("44-dav", "anna", "/admin/dav", 1420, 1000),
    ("45-employment", "beat", "/employment", 1280, 700),
    ("46-payslip", "beat", f"/employment/payslips/L{YEAR}-0001", 1280, 1100),
    ("47-employment-year", "beat", f"/employment/year/{YEAR}", 1280, 900),
    ("48-tokens", "anna", "/tokens", 1420, 700),
    ("49-oidc", "anna", "/admin/oidc", 1420, 900),
]


def chrome(binary: str, profile: Path, *args: str, locale: str = "") -> None:
    cmd = [binary, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
           "--no-default-browser-check", f"--user-data-dir={profile}", "--force-color-profile=srgb",
           "--run-all-compositor-stages-before-draw", "--virtual-time-budget=8000", *args]
    env = {**os.environ, "LANGUAGE": locale.replace("-", "_"), "LANG": f"{locale.replace('-', '_')}.UTF-8"} \
        if locale else None  # headless Chromium ignores --lang; the locale sets date formats
    subprocess.run(cmd, check=True, capture_output=True, timeout=120, env=env)


def build_frontend() -> None:
    print("Building the frontend …")
    subprocess.run(["npm", "run", "build"], cwd=FRONTEND, check=True, capture_output=True)


def demo_data(work: Path, lang: str) -> Path:
    """A fresh demo association in ``lang``, with the online application open and one applicant."""
    from zaeme.cli import main as zaeme
    from zaeme.modules.applications import core as applications
    from zaeme.core.repo import DataRepo

    data = work / f"demo-{lang}"
    assert zaeme(["demo", str(data), "--lang", lang]) == 0
    repo = DataRepo(data)
    with repo.write("Doku: Online-Anmeldung"):
        modules = {**repo.settings.get("modules", {}), "applications": True}
        repo.save_settings({**repo.settings, "modules": modules,
                            "statutes_url": "https://example.ch/statuten.pdf",
                            "privacy_url": "https://example.ch/datenschutz"})
        m = applications.submit(repo, {
            "first_name": "Lea", "last_name": "Neumann", "street": "Seeweg", "house_no": "3",
            "postcode": "8000", "city": "Zürich", "email": "lea@example.ch", "category": "aktiv",
            "language": lang, "message": "", "consent_privacy": True, "consent_statutes": True})
    assert m["id"] == APPLICANT, m["id"]
    return data


class Site:
    """Serves the built SPA and answers /api with the app in-process, logged in as one user.

    Headless Chromium can't sign in, so each user gets their own port: the server holds that user's
    session and the browser only loads pages, like a visitor who is already logged in.
    """

    def __init__(self, app, user: str | None, lang: str):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        from fastapi.testclient import TestClient

        self.client = TestClient(app, base_url=f"https://{HOST}")
        self.lock = threading.Lock()
        if user:
            csrf = self.client.get("/api/session").json()["csrf"]
            r = self.client.post("/api/auth/login", json={"username": user, "password": PASSWORD},
                                 headers={"X-CSRF-Token": csrf})
            assert r.status_code == 200, r.text
        site = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path.startswith("/api/") or self.path == "/healthz":
                    with site.lock:
                        r = site.client.get(self.path, headers={"Accept-Language": lang})
                    self.reply(r.status_code, r.headers.get("content-type", ""), r.content)
                    return
                file = (DIST / self.path.split("?")[0].lstrip("/")).resolve()
                if not file.is_file() or DIST.resolve() not in file.parents:
                    file = DIST / "index.html"  # SPA fallback, as in the Caddyfile
                ctype = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
                # the language cookie the SPA and the API share, as if the visitor had picked it
                self.reply(200, ctype, file.read_bytes(), f"zaeme_lang={lang}; Path=/; SameSite=Strict")

            def reply(self, status, ctype, body, cookie=""):
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                if cookie:
                    self.send_header("Set-Cookie", cookie)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.client.close()


def pdf_shot(site: Site, path: str, out: Path, work: Path) -> None:
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        print(f"  skipped {out.relative_to(ROOT)} (needs pdftoppm from poppler-utils)")
        return
    r = site.client.get(path)
    assert r.status_code == 200, r.text
    pdf = work / out.with_suffix(".pdf").name
    pdf.write_bytes(r.content)
    subprocess.run([pdftoppm, "-png", "-r", "90", "-f", "1", "-l", "1", "-singlefile", str(pdf),
                    str(out.with_suffix(""))], check=True)


def take_screenshots(binary: str, work: Path, lang: str) -> None:
    from zaeme.api.app import create_app
    from zaeme.config import Config, SmtpConfig
    from zaeme.core.ledger import Ledger
    from zaeme.core.repo import DataRepo

    data = demo_data(work, lang)
    app = create_app(Config(data_dir=data, base_url=f"https://{HOST}",
                            smtp=SmtpConfig(host="mail.example.ch", dry_run=True)))
    bank = urllib.parse.quote(Ledger(DataRepo(data)).by_number(1020))
    repo = DataRepo(data)
    meetings = {repo.read_data("groups", "fest", "meetings", f.name)["status"]: f.stem
                for f in repo.data_files("groups", "fest", "meetings")}
    assemblies = repo.data_files("assembly", pattern="A*")
    records = {f.stem: repo.read_data("assembly", f.name) for f in assemblies}
    closed = [s for s, a in records.items() if (a.get("minutes") or {}).get("approved_at") or a.get("minutes_approved")]
    ids = {"bank": bank, "meeting": meetings["planned"], "poll": meetings["poll"],
           "assembly": closed[0] if closed else assemblies[0].stem,
           "event": sorted(p.name for p in (data / "events").iterdir() if p.is_dir())[0]}
    shots = SHOTS / lang
    shots.mkdir(parents=True, exist_ok=True)
    sites: dict[str | None, Site] = {}
    try:
        for name, user, path, width, height in PAGES:
            if user not in sites:
                sites[user] = Site(app, user, lang)
            site, out = sites[user], shots / f"{name}.png"
            if not width:  # a PDF from the API
                pdf_shot(site, path, out, work)
            else:
                chrome(binary, work / f"profile-{lang}", f"--window-size={width},{height}",
                       f"--screenshot={out}", f"--lang={LOCALES[lang]}",
                       f"--host-resolver-rules=MAP {HOST} 127.0.0.1:{site.port}",
                       f"http://{HOST}{path.format(**ids)}", locale=LOCALES[lang])
            if out.exists():
                print(f"  screenshot {out.relative_to(ROOT)}")
    finally:
        for site in sites.values():
            site.close()


MARKS = {"✓": "yes", "◐": "part", "–": "no", "?": "unknown"}
HTML_SIBLINGS = (
    "FEATURES.md", "FEATURES.de.md", "FEATURES.fr.md",
    "COMPARISON.md", "COMPARISON.de.md", "COMPARISON.fr.md",
)


def _add_class(tag: str, cls: str) -> str:
    if 'class="' in tag:
        return re.sub(r'class="([^"]*)"', lambda m: f'class="{m.group(1)} {cls}"', tag, count=1)
    return tag[:-1] + f' class="{cls}">'


def mark_cells(body: str) -> str:
    """Colour feature-matrix cells by their leading symbol (✓ ◐ – ?)."""
    def cell(m):
        content = re.sub("<[^>]+>", "", m.group(2)).strip()
        cls = MARKS.get(content[:1])
        return f'<td{m.group(1)} class="mark {cls}">{m.group(2)}</td>' if cls else m.group(0)
    return re.sub(r'<td( style="text-align: center;")>(.*?)</td>', cell, body)


def highlight_zaeme(body: str) -> str:
    """Highlight the Zäme column in feature matrices and the Zäme row in the product overview."""
    def style_table(m):
        tbl = m.group(0)
        ths = re.findall(r"<th[^>]*>(.*?)</th>", tbl, flags=re.S)
        if len(ths) >= 2 and re.sub("<[^>]+>", "", ths[1]).strip() == "Zäme":
            def mark_second(row_m):
                row = row_m.group(0)
                idx = 0

                def repl(cell_m):
                    nonlocal idx
                    idx += 1
                    if idx == 2:
                        return _add_class(cell_m.group(1), "zaeme-col") + cell_m.group(2)
                    return cell_m.group(0)

                return re.sub(r"(<t[hd][^>]*>)(.*?</t[hd]>)", repl, row, flags=re.S)

            return re.sub(r"<tr[^>]*>.*?</tr>", mark_second, tbl, flags=re.S)
        return re.sub(r"<tr>(\s*<td><strong>Zäme</strong></td>)", r'<tr class="zaeme-row">\1', tbl)

    return re.sub(r"<table>.*?</table>", style_table, body, flags=re.S)


def wrap_hero(body: str) -> str:
    """Wrap the leading title, subtitle, badge strip and language bar into a styled hero header."""
    m = re.match(r"(<h1[^>]*>.*?</h1>(?:\s*<p(?:\s+class=\"(?:badges|lang)\")?>.*?</p>)*)", body, flags=re.S)
    if not m:
        return body
    brand = '<img class="doc-brand" src="assets/wordmark.svg" alt="Zäme">'
    return f'<header class="doc-hero">\n{brand}\n{m.group(1)}\n</header>' + body[m.end():]


def rewrite_sibling_links(body: str) -> str:
    """Point links to sibling built docs (.md -> .html) when rendering HTML."""
    for name in HTML_SIBLINGS:
        stem = name[:-3]
        body = re.sub(rf'href="{re.escape(name)}(#[^"]*)?"', rf'href="{stem}.html\1"', body)
    return body


def markdown_to_html(md_text: str, lang: str = "en", wide: bool = False) -> str:
    import markdown

    body = markdown.markdown(md_text, extensions=["tables", "toc", "attr_list", "sane_lists", "fenced_code"],
                             extension_configs={"toc": {"permalink": False, "toc_depth": "2-3"}})

    # images with a title become figures with a caption
    def figure(m):
        attrs = m.group(1)
        title = re.search(r'title="([^"]*)"', attrs)
        cap = f"<figcaption>{title.group(1)}</figcaption>" if title else ""
        return f"<figure><img{attrs}>{cap}</figure>"

    body = re.sub(r"<p>\s*<img([^>]*)/?>\s*</p>", figure, body)
    # python-markdown attaches {: .highlights } to the last <li> and {: .warn/.note } to <p> inside <blockquote>
    body = re.sub(r"<ul>((?:(?!<ul>).)*?)<li class=\"highlights\">", r'<ul class="highlights">\1<li>', body, flags=re.S)
    body = re.sub(
        r'<ul class="highlights">(.*?)</ul>',
        lambda m: '<ul class="highlights">' + re.sub(r"(<li><strong>.*?</strong>)\s*[—–-]\s*", r"\1 ", m.group(1), flags=re.S) + "</ul>",
        body,
        flags=re.S,
    )
    body = re.sub(r"<blockquote>\s*<p class=\"(warn|note)\">", r'<blockquote class="\1"><p>', body)
    body = re.sub(r"~~(.+?)~~", r"<del>\1</del>", body)
    body = mark_cells(body)
    body = highlight_zaeme(body)
    # wide tables scroll sideways on small screens instead of overflowing the page
    body = re.sub(r"<table>(.*?)</table>", r'<div class="table-wrap"><table>\1</table></div>', body, flags=re.S)
    body = wrap_hero(body)
    body = rewrite_sibling_links(body)
    title = re.search(r"<h1[^>]*>(.*?)</h1>", body)
    title = re.sub("<[^>]+>", "", title.group(1)) if title else "Zäme"
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="icon" href="assets/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/docs.css">
</head>
<body>
<main class="doc{' wide' if wide else ''}">
{body}
</main>
</body>
</html>
"""


# Links in the PDFs: a PDF is read away from this folder, so a relative link would become a file://
# path of the computer that printed it. They point to the published guides and the repository.
SITE_DOCS = "https://andere-ideen.gitlab.io/zaeme/docs/"
REPO_BLOB = "https://gitlab.com/andere-ideen/zaeme/-/blob/main/"


def absolute_links(body: str) -> str:
    """The HTML for printing: relative links made absolute (guides on the site, files in the repository)."""
    def repl(m):
        ref = m.group(1)
        if re.match(r"^[a-z][a-z0-9+.-]*:|^#|^/", ref, re.I):
            return m.group(0)
        path, sep, frag = ref.partition("#")
        target = os.path.normpath(os.path.join("docs", path)).replace(os.sep, "/")
        if target.startswith("docs/") and target.endswith(".html") and "/" not in target[5:]:
            url = SITE_DOCS + target[5:]
        else:
            url = REPO_BLOB + target
        return f'href="{url}{sep}{frag}"'
    return re.sub(r'href="([^"]+)"', repl, body)


def print_pdf(binary: str, profile: Path, out_html: Path, out_pdf: Path) -> None:
    printable = out_html.with_name(out_html.stem + ".print.html")
    printable.write_text(absolute_links(out_html.read_text(encoding="utf-8")), encoding="utf-8")
    try:
        chrome(binary, profile, "--no-pdf-header-footer", f"--print-to-pdf={out_pdf}", printable.as_uri())
    finally:
        printable.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-shots", action="store_true", help="keep existing screenshots")
    ap.add_argument("--no-pdf", action="store_true")
    ap.add_argument("--no-build", action="store_true", help="use the existing frontend/dist")
    ap.add_argument("--lang", action="append", choices=list(SOURCES),
                    help="only this language (repeatable; default: all)")
    ap.add_argument("--chrome", default=os.environ.get("CHROME") or shutil.which("chromium")
                    or shutil.which("google-chrome") or shutil.which("chromium-browser") or "chromium")
    args = ap.parse_args()

    if not args.no_shots and not args.no_build:
        build_frontend()
    with tempfile.TemporaryDirectory(prefix="zaeme-docs-") as tmp:
        work = Path(tmp)
        for lang in args.lang or list(SOURCES):
            source = SOURCES[lang]
            if not args.no_shots:
                print(f"Taking screenshots ({lang}) …")
                take_screenshots(args.chrome, work, lang)
            out_html = source.with_suffix(".html")
            out_html.write_text(markdown_to_html(source.read_text(encoding="utf-8"), lang), encoding="utf-8")
            print(f"  wrote {out_html.relative_to(ROOT)}")
            if not args.no_pdf:
                out_pdf = source.with_suffix(".pdf")
                print_pdf(args.chrome, work / "profile", out_html, out_pdf)
                print(f"  wrote {out_pdf.relative_to(ROOT)}")
        for lang in args.lang or list(COMPARISONS):
            source = COMPARISONS[lang]
            out_html = source.with_suffix(".html")
            out_html.write_text(markdown_to_html(source.read_text(encoding="utf-8"), lang, wide=True),
                                encoding="utf-8")
            print(f"  wrote {out_html.relative_to(ROOT)}")
            if not args.no_pdf:
                out_pdf = source.with_suffix(".pdf")
                print_pdf(args.chrome, work / "profile", out_html, out_pdf)
                print(f"  wrote {out_pdf.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
