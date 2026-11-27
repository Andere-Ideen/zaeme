"""A small CalDAV/CardDAV server for the tests (http.server, in a thread, on 127.0.0.1).

Just enough of RFC 4918 / 4791 / 6352 / 6764 for ``core/davclient.py``: Basic auth, the
``.well-known`` redirects, ``current-user-principal``, the home sets, PROPFIND with Depth 0/1,
GET, PUT with ``If-Match`` / ``If-None-Match``, DELETE with ``If-Match``, MKCOL and MKCALENDAR.
Every request is logged (method, path, headers), so tests can see what Zäme sent where.

    with FakeDav() as srv:
        srv.url   # http://127.0.0.1:<port>/
"""

from __future__ import annotations

import base64
import itertools
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape

USER, PASSWORD = "verein", "app-pass-1234"
PRINCIPAL = "/dav/principals/verein/"
CAL_HOME, BOOK_HOME = "/dav/calendars/verein/", "/dav/addressbooks/verein/"


class FakeDav:
    def __init__(self, user: str = USER, password: str = PASSWORD):
        self.user, self.password = user, password
        self.collections: dict[str, dict] = {}     # path -> {"kind", "name", "items": {name: [text, etag]}}
        self.log: list[tuple[str, str, dict]] = []
        self.redirect_well_known: str | None = None   # a Location for /.well-known/* (default: /dav/)
        self.huge: set[str] = set()                     # paths answered with a body that is too big
        self.no_etag_header = False
        self.mkcol_allowed = True
        self._etags = itertools.count(1)

    # ------------------------------------------------------------ setup helpers
    def add_collection(self, path: str, kind: str, name: str) -> str:
        self.collections[path] = {"kind": kind, "name": name, "items": {}}
        return self.url.rstrip("/") + path

    def put_item(self, path: str, text: str) -> str:
        col, name = path.rsplit("/", 1)
        etag = self.new_etag()
        self.collections[col + "/"]["items"][name] = [text, etag]
        return etag

    def items(self, col: str) -> dict[str, str]:
        return {n: t for n, (t, __) in self.collections[col]["items"].items()}

    def new_etag(self) -> str:
        return f'"e{next(self._etags)}"'

    def requests(self, method: str | None = None) -> list[tuple[str, str, dict]]:
        return [r for r in self.log if method is None or r[0] == method]

    # ------------------------------------------------------------ lifecycle
    def __enter__(self):
        handler = type("H", (_Handler,), {"dav": self})
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


def _ms(responses: list[str]) -> bytes:
    return ('<?xml version="1.0" encoding="utf-8"?><d:multistatus xmlns:d="DAV:" '
            'xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:a="urn:ietf:params:xml:ns:carddav">'
            + "".join(responses) + "</d:multistatus>").encode()


def _resp(href: str, props: str) -> str:
    return (f"<d:response><d:href>{escape(href)}</d:href><d:propstat><d:prop>{props}</d:prop>"
            "<d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>")


class _Handler(BaseHTTPRequestHandler):
    dav: FakeDav
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _send(self, status: int, body: bytes = b"", headers: dict | None = None):
        self.send_response(status)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def _authorized(self) -> bool:
        want = "Basic " + base64.b64encode(f"{self.dav.user}:{self.dav.password}".encode()).decode()
        return self.headers.get("Authorization") == want

    def _handle(self):
        d = self.dav
        body = self._body()
        d.log.append((self.command, self.path, dict(self.headers)))
        if self.path in d.huge:
            return self._send(207, b"<x>" + b"a" * 6_000_000 + b"</x>")
        if not self._authorized():
            return self._send(401, b"", {"WWW-Authenticate": 'Basic realm="dav"'})
        if self.path.startswith("/.well-known/"):
            return self._send(301, b"", {"Location": d.redirect_well_known or "/dav/"})
        getattr(self, f"_{self.command.lower()}")(body)

    do_GET = do_PUT = do_DELETE = do_PROPFIND = do_MKCOL = do_MKCALENDAR = _handle

    # ------------------------------------------------------------ methods
    def _find(self):
        path = self.path
        if path in self.dav.collections:
            return path, None
        col, __, name = path.rpartition("/")
        return col + "/", name

    def _propfind(self, body: bytes):
        d, path, depth = self.dav, self.path, self.headers.get("Depth", "0")
        out = []
        if path in ("/dav/", "/", PRINCIPAL):
            out.append(_resp(path, f"<d:current-user-principal><d:href>{PRINCIPAL}</d:href></d:current-user-principal>"
                                   f"<c:calendar-home-set><d:href>{CAL_HOME}</d:href></c:calendar-home-set>"
                                   f"<a:addressbook-home-set><d:href>{BOOK_HOME}</d:href></a:addressbook-home-set>"))
            return self._send(207, _ms(out), {"Content-Type": "application/xml"})
        if path in (CAL_HOME, BOOK_HOME):
            out.append(_resp(path, "<d:resourcetype><d:collection/></d:resourcetype>"))
            if depth == "1":
                for p, c in sorted(d.collections.items()):
                    if p.startswith(path) and p != path:
                        rt = "<c:calendar/>" if c["kind"] == "calendar" else "<a:addressbook/>"
                        comps = ('<c:supported-calendar-component-set><c:comp name="VEVENT"/>'
                                 '</c:supported-calendar-component-set>') if c["kind"] == "calendar" else ""
                        out.append(_resp(p, f"<d:resourcetype><d:collection/>{rt}</d:resourcetype>"
                                            f"<d:displayname>{escape(c['name'])}</d:displayname>{comps}"))
            return self._send(207, _ms(out), {"Content-Type": "application/xml"})
        col, name = self._find()
        if col not in d.collections:
            return self._send(404)
        c = d.collections[col]
        if name:
            if name not in c["items"]:
                return self._send(404)
            out.append(_resp(path, f"<d:getetag>{escape(c['items'][name][1])}</d:getetag>"))
        else:
            rt = "<c:calendar/>" if c["kind"] == "calendar" else "<a:addressbook/>"
            out.append(_resp(col, f"<d:resourcetype><d:collection/>{rt}</d:resourcetype>"))
            if depth == "1":
                for n, (__, etag) in sorted(c["items"].items()):
                    out.append(_resp(col + n, f"<d:getetag>{escape(etag)}</d:getetag>"))
        self._send(207, _ms(out), {"Content-Type": "application/xml"})

    def _get(self, body: bytes):
        col, name = self._find()
        item = self.dav.collections.get(col, {}).get("items", {}).get(name or "")
        if not item:
            return self._send(404)
        self._send(200, item[0].encode(), {"ETag": item[1]})

    def _put(self, body: bytes):
        d = self.dav
        col, name = self._find()
        if col not in d.collections or not name:
            return self._send(409)
        items = d.collections[col]["items"]
        if self.headers.get("If-None-Match") == "*" and name in items:
            return self._send(412)
        if self.headers.get("If-Match") and (name not in items or items[name][1] != self.headers["If-Match"]):
            return self._send(412)
        existed = name in items
        etag = d.new_etag()
        items[name] = [body.decode(), etag]
        self._send(204 if existed else 201, b"", {} if d.no_etag_header else {"ETag": etag})

    def _delete(self, body: bytes):
        col, name = self._find()
        items = self.dav.collections.get(col, {}).get("items", {})
        if name not in items:
            return self._send(404)
        if self.headers.get("If-Match") and items[name][1] != self.headers["If-Match"]:
            return self._send(412)
        del items[name]
        self._send(204)

    def _mkcol(self, body: bytes, kind: str = "addressbook"):
        d = self.dav
        if not d.mkcol_allowed:
            return self._send(403)
        if self.path in d.collections:
            return self._send(405)
        home = CAL_HOME if kind == "calendar" else BOOK_HOME
        if not self.path.startswith(home):
            return self._send(409)
        text = body.decode()
        name = text.split("displayname>", 1)[1].split("<", 1)[0] if "displayname>" in text else ""
        d.collections[self.path] = {"kind": kind, "name": name, "items": {}}
        self._send(201)

    def _mkcalendar(self, body: bytes):
        self._mkcol(body, "calendar")
