# The Zäme website

The project's website, in German, French and English: a start page, pages for the board, the
treasurer and members (linked from the start page), installation, frequently asked questions,
news (releases), and the feature guides and comparisons (HTML and PDF) from `docs/`. It is only
files in this repository. There is no database and no server of its own. GitLab Pages publishes it.

```
site/
  content/<lang>/<slug>.md   the pages: a YAML header (title, menu, description, order, hidden) + Markdown
  news/<lang>/<slug>.md      news and releases: a YAML header (title, date, description) + Markdown
  media/                     pictures used in the pages (/media/… in a page)
  settings.yml               name, repository and branch (links to the source)
  template.html, site.css    the frame around every page
  build.py                   python site/build.py [public]
```

German is at the root (`/`, `/install.html`), French under `/fr/` and English under `/en/`. Every
language has the same pages (`backend/tests/test_site.py` checks it). A page with `hidden: true` is
not in the menu but linked from another page (the audience pages from the start page).

News need not be in every language. A language's news list (`/news/`, `/fr/news/` …) and its
*Neuigkeiten / Actualités / News* menu entry appear with its first news, newest first. For a release,
add one news: a file such as `site/news/de/2026-12-03-zaeme-1-0.md` with `title`,
`date: 2026-12-03` and the text.

Links and pictures in a page start at the site's root, for example `/media/club.jpg`, `/docs/FEATURES.de.html` or
`/fr/install.html`. The build makes them relative, so the site works at any address.

## Building and looking at it

```bash
.venv/bin/python site/build.py /tmp/zaeme-site
python3 -m http.server 8766 --directory /tmp/zaeme-site      # http://localhost:8766
```

The build needs only `markdown` and `pyyaml` (`site/requirements.txt`): no network, no browser. The
guides' HTML and PDFs come committed from `docs/build_docs.py`, so a new screenshot is online once it
is committed.

## Publishing (GitLab Pages)

The `pages` job in `.gitlab-ci.yml` builds the site into `public/` on every push to the default
branch. It runs without waiting for the `check` job. GitLab then publishes `public/`, and the
address appears under *Deploy → Pages*.

* **Visibility.** If the project is private, set *Settings → General → Visibility → Pages* to
  *Everyone*. The site is then public while the code stays private.
* **Own domain.** Add it under *Deploy → Pages → New domain*. GitLab gets the certificate from
  Let's Encrypt.


The website itself loads nothing from outside.
