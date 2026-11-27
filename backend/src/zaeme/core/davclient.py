"""A small, careful CalDAV / CardDAV client: WebDAV (RFC 4918), CalDAV (RFC 4791), CardDAV
(RFC 6352), extended MKCOL (RFC 5689) and the discovery of RFC 6764 (``/.well-known/caldav``,
``current-user-principal``, the home sets). Standard library, plus ``defusedxml`` for the answers.
It speaks to any standard server: Nextcloud, Radicale, Baïkal, Stalwart, mailbox.org …

Only the worker uses it (network calls are jobs, never part of an API request). The URL comes
from a board member and the worker may run inside a hosting network, so:

* **https only**; http only to ``localhost`` or when the operator sets ``dav.allow_http``.
* Every host name is resolved and **each address checked**: loopback, private, link-local (also
  the cloud metadata address 169.254.169.254), shared (100.64/10), multicast and reserved ranges
  are refused unless the operator sets ``dav.allow_private`` (a Radicale on the LAN). The
  connection then goes to the checked address, so a second DNS answer can't change it.
* **TLS certificates are verified** (the default context, with the host name).
* **Requests only go to the origins of the configured URLs.** A redirect or a ``href`` pointing to
  another host is refused, so the credentials never reach anybody else. Redirects are followed
  for PROPFIND and GET only, at most ``MAX_REDIRECTS`` times.
* Timeouts on connect and read, and a cap on the size of an answer.
* Error texts never hold the password or the ``Authorization`` header.

Authentication is HTTP Basic (over TLS), which every server named above offers; an app password
is the right thing to give Zäme.
"""

from __future__ import annotations

import base64
import http.client
import ipaddress
import socket
import ssl
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.parse import quote, unquote, urljoin, urlsplit

from defusedxml import ElementTree as SafeET

MAX_REDIRECTS = 5
TIMEOUT = 20.0
MAX_BYTES = 5_000_000
USER_AGENT = "Zaeme-DAV/1"

DAV, CALDAV, CARDDAV = "DAV:", "urn:ietf:params:xml:ns:caldav", "urn:ietf:params:xml:ns:carddav"
CUP = f"{{{DAV}}}current-user-principal"
CAL_HOME = f"{{{CALDAV}}}calendar-home-set"
BOOK_HOME = f"{{{CARDDAV}}}addressbook-home-set"
RESOURCETYPE = f"{{{DAV}}}resourcetype"
DISPLAYNAME = f"{{{DAV}}}displayname"
GETETAG = f"{{{DAV}}}getetag"
COMPONENTS = f"{{{CALDAV}}}supported-calendar-component-set"
KINDS = {"caldav": ("calendar", CAL_HOME, f"{{{CALDAV}}}calendar"),
         "carddav": ("addressbook", BOOK_HOME, f"{{{CARDDAV}}}addressbook")}


class DavError(Exception):
    """The server or the network failed; the text (German, like all worker output) is shown to the
    administrator and never holds a secret."""


class Refused(DavError):
    """Zäme refuses the address (network safety): no request was sent. ``code`` says why:
    ``scheme``, ``credentials``, ``http``, ``private``, ``origin``."""

    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes
    url: str

    @property
    def etag(self) -> str:
        return self.headers.get("etag", "")


@dataclass
class Options:
    allow_private: bool = False
    allow_http: bool = False
    timeout: float = TIMEOUT
    max_bytes: int = MAX_BYTES


def _origin(url: str) -> tuple[str, str, int]:
    p = urlsplit(url)
    scheme = (p.scheme or "").lower()
    try:
        port = p.port
    except ValueError as exc:
        raise Refused(f"Ungültige Adresse: {url}", "scheme") from exc
    return scheme, (p.hostname or "").lower(), port or (443 if scheme == "https" else 80)


def is_local_name(host: str) -> bool:
    host = host.lower().rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def blocked_address(address: str) -> bool:
    """Not a public internet address (loopback, private, link-local, shared, reserved, multicast)."""
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not ip.is_global or ip.is_multicast


def check_url(url: str, options: Options) -> str:
    """The URL if Zäme may use it, else :class:`Refused` (the checks that need no network: scheme,
    credentials in the URL, an address literal). Returns it without a fragment."""
    url = (url or "").strip()
    p = urlsplit(url)
    scheme, host, __ = _origin(url)
    if scheme not in ("https", "http") or not host:
        raise Refused(f"Bitte eine Adresse mit https:// angeben: {url}", "scheme")
    if p.username or p.password:
        raise Refused("Benutzername und Passwort gehören nicht in die Adresse.", "credentials")
    if scheme == "http" and not (options.allow_http or is_local_name(host)):
        raise Refused(f"Nur verschlüsselte Verbindungen (https://): {url}", "http")
    try:
        literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        literal = None
    if literal is not None and not options.allow_private and blocked_address(str(literal)):
        raise Refused(f"Adressen im lokalen oder privaten Netz sind auf diesem Server gesperrt: {host}", "private")
    return p._replace(fragment="").geturl()


class _HTTP(http.client.HTTPConnection):
    def __init__(self, host, port, address, timeout):
        super().__init__(host, port, timeout=timeout)
        self._address = address

    def connect(self):
        self.sock = socket.create_connection((self._address, self.port), self.timeout)


class _HTTPS(http.client.HTTPSConnection):
    def __init__(self, host, port, address, timeout, context):
        super().__init__(host, port, timeout=timeout, context=context)
        self._address = address

    def connect(self):
        sock = socket.create_connection((self._address, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def _clark(tag: str) -> tuple[str, str]:
    ns, __, name = tag[1:].partition("}")
    return ns, name


def _xml(root_tag: str, children: list[ET.Element]) -> bytes:
    prefixes = {DAV: "d", CALDAV: "c", CARDDAV: "a"}
    for ns, prefix in prefixes.items():
        ET.register_namespace(prefix, ns)
    root = ET.Element(root_tag)
    root.extend(children)
    return b'<?xml version="1.0" encoding="utf-8"?>' + ET.tostring(root, encoding="utf-8", xml_declaration=False)


def _prop(*tags: str) -> ET.Element:
    prop = ET.Element(f"{{{DAV}}}prop")
    for t in tags:
        ET.SubElement(prop, t)
    return prop


def normal(url: str) -> str:
    """For comparing collection URLs: no trailing slash, the path decoded."""
    p = urlsplit(url)
    return p._replace(path=unquote(p.path).rstrip("/"), query="", fragment="").geturl()


class Client:
    """One account on one server. ``bases``: the configured URLs (CalDAV and CardDAV); requests go
    only to their origins."""

    def __init__(self, username: str, password: str, bases: list[str], options: Options | None = None,
                 resolve=socket.getaddrinfo):
        self.options = options or Options()
        self.origins = {_origin(check_url(b, self.options)) for b in bases if b}
        self._auth = "Basic " + base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        self._resolve = resolve
        self._context = ssl.create_default_context()

    # ------------------------------------------------------------ transport
    def _address(self, host: str, port: int) -> str:
        try:
            infos = self._resolve(host, port, type=socket.SOCK_STREAM)
        except (OSError, UnicodeError) as exc:
            raise DavError(f"Server {host} nicht gefunden") from exc
        addresses = [info[4][0] for info in infos]
        if not addresses:
            raise DavError(f"Server {host} nicht gefunden")
        if not self.options.allow_private and any(blocked_address(a) for a in addresses):
            raise Refused(f"{host} liegt im lokalen oder privaten Netz; das ist auf diesem Server gesperrt.", "private")
        return addresses[0]

    def request(self, method: str, url: str, body: bytes | None = None, headers: dict | None = None,
                follow: bool = False) -> Response:
        for __ in range(MAX_REDIRECTS + 1):
            url = check_url(url, self.options)
            origin = _origin(url)
            if origin not in self.origins:
                raise Refused(f"Zäme schickt die Zugangsdaten nur an den eingerichteten Server, nicht an {origin[1]}.",
                              "origin")
            scheme, host, port = origin
            address = self._address(host, port)
            p = urlsplit(url)
            target = (p.path or "/") + (f"?{p.query}" if p.query else "")
            if scheme == "https":
                conn = _HTTPS(host, port, address, self.options.timeout, self._context)
            else:
                conn = _HTTP(host, port, address, self.options.timeout)
            h = {"Authorization": self._auth, "User-Agent": USER_AGENT, **(headers or {})}
            try:
                conn.request(method, target, body=body, headers=h)
                resp = conn.getresponse()
                data = self._read(resp)
                status, got = resp.status, {k.lower(): v for k, v in resp.getheaders()}
            except DavError:
                raise
            except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
                reason = "Zeitüberschreitung" if isinstance(exc, (socket.timeout, TimeoutError)) else type(exc).__name__
                detail = f": {exc.reason}" if isinstance(exc, ssl.SSLError) and getattr(exc, "reason", None) else ""
                raise DavError(f"Verbindung zu {host} fehlgeschlagen ({reason}{detail})") from None
            finally:
                conn.close()
            if follow and status in (301, 302, 303, 307, 308) and got.get("location"):
                url = urljoin(url, got["location"])
                continue
            if status == 401:
                raise DavError(f"{host}: Anmeldung abgelehnt (401). Benutzername und Passwort (App-Passwort) prüfen.")
            return Response(status, got, data, url)
        raise DavError("Zu viele Weiterleitungen")

    def _read(self, resp) -> bytes:
        limit = self.options.max_bytes
        length = resp.getheader("Content-Length")
        if length and length.isdigit() and int(length) > limit:
            raise DavError(f"Antwort des Servers zu gross (über {limit // 1_000_000} MB)")
        data = resp.read(limit + 1)
        if len(data) > limit:
            raise DavError(f"Antwort des Servers zu gross (über {limit // 1_000_000} MB)")
        return data

    # ------------------------------------------------------------ WebDAV
    def propfind(self, url: str, props: list[str], depth: str = "0") -> tuple[str, dict[str, dict[str, ET.Element]]]:
        """(final URL, {absolute href: {property: element}}) of the properties found (status 200)."""
        body = _xml(f"{{{DAV}}}propfind", [_prop(*props)])
        r = self.request("PROPFIND", url, body, {"Depth": depth, "Content-Type": "application/xml; charset=utf-8"},
                         follow=True)
        if r.status != 207:
            raise DavError(f"PROPFIND {urlsplit(r.url).path}: Antwort {r.status}")
        return r.url, self.multistatus(r.body, r.url)

    def multistatus(self, data: bytes, base: str) -> dict[str, dict[str, ET.Element]]:
        try:
            root = SafeET.fromstring(data)
        except Exception as exc:  # noqa: BLE001 - defusedxml raises several kinds
            raise DavError("Unlesbare Antwort des Servers (kein WebDAV-XML)") from exc
        out: dict[str, dict[str, ET.Element]] = {}
        for resp in root.iter(f"{{{DAV}}}response"):
            href = resp.findtext(f"{{{DAV}}}href")
            if not href:
                continue
            found: dict[str, ET.Element] = {}
            for ps in resp.findall(f"{{{DAV}}}propstat"):
                status = ps.findtext(f"{{{DAV}}}status") or ""
                if " 200 " not in f"{status} ":
                    continue
                for prop in ps.findall(f"{{{DAV}}}prop"):
                    for el in prop:
                        found[el.tag] = el
            out[urljoin(base, href.strip())] = found
        return out

    def href_in(self, el: ET.Element | None, base: str) -> str | None:
        """The URL in a property that holds a ``<d:href>`` (principal, home set)."""
        if el is None:
            return None
        text = el.findtext(f"{{{DAV}}}href")
        return urljoin(base, text.strip()) if text and text.strip() else None

    def etags(self, collection: str) -> dict[str, str]:
        """{normalised resource URL: ETag} of the resources in a collection (Depth 1)."""
        __, found = self.propfind(collection, [GETETAG], "1")
        own = normal(collection)
        return {normal(h): (props[GETETAG].text or "").strip() for h, props in found.items()
                if normal(h) != own and GETETAG in props}

    def etag_of(self, url: str) -> str | None:
        try:
            __, found = self.propfind(url, [GETETAG], "0")
        except DavError:
            return None
        for props in found.values():
            if GETETAG in props:
                return (props[GETETAG].text or "").strip() or None
        return None

    def get(self, url: str) -> Response:
        return self.request("GET", url, follow=True)

    def put(self, url: str, text: str, content_type: str, etag: str | None = None) -> Response:
        """Create (``If-None-Match: *``) or replace exactly the version ``etag`` (``If-Match``)."""
        cond = {"If-Match": etag} if etag else {"If-None-Match": "*"}
        return self.request("PUT", url, text.encode("utf-8"),
                            {"Content-Type": f"{content_type}; charset=utf-8", **cond})

    def delete(self, url: str, etag: str | None) -> Response:
        return self.request("DELETE", url, headers={"If-Match": etag} if etag else {})

    def make_collection(self, url: str, kind: str, name: str) -> None:
        """A new address book (extended MKCOL) or calendar (MKCALENDAR). An existing collection of
        the same kind at ``url`` is fine (created by an earlier run)."""
        dn = ET.Element(DISPLAYNAME)
        dn.text = name
        if kind == "calendar":
            comps = ET.Element(COMPONENTS)
            ET.SubElement(comps, f"{{{CALDAV}}}comp", name="VEVENT")
            prop = _prop()
            prop.extend([dn, comps])
            setter = ET.Element(f"{{{DAV}}}set")
            setter.append(prop)
            body, method = _xml(f"{{{CALDAV}}}mkcalendar", [setter]), "MKCALENDAR"
        else:
            rt = ET.Element(RESOURCETYPE)
            ET.SubElement(rt, f"{{{DAV}}}collection")
            ET.SubElement(rt, f"{{{CARDDAV}}}addressbook")
            prop = _prop()
            prop.extend([rt, dn])
            setter = ET.Element(f"{{{DAV}}}set")
            setter.append(prop)
            body, method = _xml(f"{{{DAV}}}mkcol", [setter]), "MKCOL"
        r = self.request(method, url, body, {"Content-Type": "application/xml; charset=utf-8"})
        if r.status in (200, 201, 204):
            return
        if r.status == 405 and self.kind_of(url) == kind:
            return
        raise DavError(f"{method} {urlsplit(url).path}: Antwort {r.status} (legt der Server keine neuen Sammlungen an?)")

    def kind_of(self, url: str) -> str | None:
        try:
            __, found = self.propfind(url, [RESOURCETYPE], "0")
        except DavError:
            return None
        for props in found.values():
            rt = props.get(RESOURCETYPE)
            if rt is not None:
                tags = {child.tag for child in rt}
                if f"{{{CALDAV}}}calendar" in tags:
                    return "calendar"
                if f"{{{CARDDAV}}}addressbook" in tags:
                    return "addressbook"
        return None

    # ------------------------------------------------------------ discovery (RFC 6764)
    def discover(self, url: str, kind: str) -> dict:
        """``{"principal", "home", "collections": [{"href", "name"}]}`` for ``caldav`` or ``carddav``."""
        label = "CalDAV" if kind == "caldav" else "CardDAV"
        coll_kind, home_prop, rt_tag = KINDS[kind]
        p = urlsplit(url)
        origin = f"{p.scheme}://{p.netloc}"
        starts = [url] if p.path not in ("", "/") else []
        starts += [f"{origin}/.well-known/{kind}", f"{origin}/"]
        principal, last_error = None, None
        for start in starts:
            try:
                final, found = self.propfind(start, [CUP], "0")
            except Refused:
                raise
            except DavError as exc:
                last_error = exc
                continue
            for props in found.values():
                principal = principal or self.href_in(props.get(CUP), final)
            if principal:
                break
        if not principal:
            raise DavError(f"Kein {label}-Konto gefunden" + (f" ({last_error})" if last_error else ""))
        final, found = self.propfind(principal, [home_prop], "0")
        home = next((h for props in found.values() if (h := self.href_in(props.get(home_prop), final))), None)
        if not home:
            raise DavError(f"Der Server nennt kein {label}-Verzeichnis für dieses Konto")
        final, found = self.propfind(home, [RESOURCETYPE, DISPLAYNAME, COMPONENTS], "1")
        collections = []
        for href, props in found.items():
            rt = props.get(RESOURCETYPE)
            if normal(href) == normal(home) or rt is None or rt.find(rt_tag) is None:
                continue
            comps = props.get(COMPONENTS)
            if kind == "caldav" and comps is not None and comps.find(f"{{{CALDAV}}}comp[@name='VEVENT']") is None:
                continue                  # a task list, not a calendar for events
            name = (props[DISPLAYNAME].text or "").strip() if DISPLAYNAME in props else ""
            collections.append({"href": href, "name": name or unquote(urlsplit(href).path.rstrip("/").rsplit("/", 1)[-1]),
                                "kind": coll_kind})
        return {"principal": principal, "home": home, "collections": sorted(collections, key=lambda c: c["href"])}


def resource_name(uid: str, ext: str) -> str:
    """The file name of a card or event in its collection: from the UID, only safe characters."""
    safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in uid.removeprefix("urn:uuid:"))
    return quote(safe.strip("._")[:120] or "x") + ext


def uid_of(text: str) -> str | None:
    """The UID of a vCard or iCalendar resource (first UID line, unfolded)."""
    unfolded = text.replace("\r\n ", "").replace("\r\n\t", "").replace("\n ", "")
    for line in unfolded.splitlines():
        if line.upper().startswith("UID:"):
            return line[4:].strip()
    return None


__all__ = ["Client", "DavError", "Options", "Refused", "Response", "check_url", "blocked_address",
           "resource_name", "uid_of", "normal"]
