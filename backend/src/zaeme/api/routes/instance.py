"""The contract with whoever runs the instance (self-hoster, or a hosting/meta service).

* ``GET /healthz``: liveness and readiness for the proxy or orchestrator
* ``GET /api/instance``: public facts (name, languages, version, provisioned or not)
* ``POST /api/instance/provision``: create the association in an empty data directory and return
  the first administrator's invitation link. Needs ``Authorization: Bearer <provision_token>``;
  without a configured token the endpoint does not exist (404). Optionally with ``dav``: the
  CalDAV/CardDAV account the hosting service set up for the association.
* ``PUT /api/instance/dav`` / ``DELETE /api/instance/dav`` (same token): set, replace or remove that
  account later (e.g. a new app password). The board sees it read-only, as managed by the hosting
  service; the password is stored encrypted in ``.zaeme/dav.json`` (``core/dav.py``).
* ``PUT/GET/DELETE /api/instance/oidc`` (same token): the OpenID Connect client of the instance,
  when the hosting service is the provider (module ``oidc``, docs/ARCHITECTURE.md); the secret
  is write-only. ``PUT/DELETE /api/instance/oidc/links/{login}`` and ``GET …/links``: which
  provider account signs in as which login. The provisioning request may bring both.

The contract is versioned (``HOSTING_API``, in ``GET /api/instance``): new fields and routes keep
the version, a change or removal raises it.
"""

from __future__ import annotations

import secrets
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel

from ... import __version__
from ...config import PUBLIC_SOURCE
from ...core import dav, events, i18n, modules, provider
from ...core.auth import Users
from ...core.i18n import _
from ...core.repo import DataRepo
from ...core.setup import create_association
from ...modules.oidc import core as oidc
from ..deps import get_services, is_local_host
from ..schemas import Out

router = APIRouter(tags=["instance"])

HOSTING_API = 1                        # the version of this contract (docs/HOSTING.md)


class DavAccount(BaseModel):
    url: str                           # CalDAV (and CardDAV) server or discovery URL
    carddav_url: str = ""              # only when CardDAV lives elsewhere
    username: str
    password: str                      # an app password for this association's account
    auto_create: bool = True           # a calendar and an address book per group


class OidcClientIn(BaseModel):
    issuer: str                        # exactly as the provider names itself in its discovery document
    client_id: str
    client_secret: str = ""            # empty: keep the stored one (same issuer and client), or a public client
    scopes: str = ""                   # default "openid email profile"
    label: str = ""                    # the button "Anmelden mit <label>"; default: the issuer's host
    password_login: bool = True        # false: logins with a link can't use a password any more
    match_email: bool = False
    token_auth: str = ""               # client_secret_basic, client_secret_post, none; "": by the secret


class OidcSubject(BaseModel):
    issuer: str
    sub: str


class Provision(BaseModel):
    name: str
    language: str = "de"
    first_name: str
    last_name: str
    email: str = ""
    username: str = "admin"
    modules: list[str] | None = None   # optional modules to switch on; default: membership fees only
    dav: DavAccount | None = None      # optional: the association's CalDAV/CardDAV account
    oidc: OidcClientIn | None = None   # optional: the OpenID Connect client (the hosting service is the provider)
    oidc_link: OidcSubject | None = None   # optional: the provider account of the first login (no password needed)


class Health(Out):
    status: str
    provisioned: bool
    version: str


class InstanceModule(Out):
    """An external module (extension) of this instance: AGPL §13, its source is offered too."""
    key: str
    package: str
    version: str
    source_url: str
    broken: bool                       # failed to load (the reason is on the Module page, not here)


class Instance(Out):
    name: str
    language: str
    languages: dict[str, str]
    version: str
    provisioned: bool
    source_url: str                    # where this instance's source is: ZAEME_SOURCE_URL, else Zäme's own at this version
    modules: list[InstanceModule]      # the installed external modules the operator allows
    hosting_api: int                   # the version of the hosting contract (docs/HOSTING.md)


class Provisioned(Out):
    member_id: str
    username: str
    invite_link: str
    invite_needed: bool                # false: the first login signs in with the provider (oidc + oidc_link)
    password_login: bool               # the first login can also use a password (set with invite_link)


class DavManaged(Out):
    server: str                        # the host, never the password
    connected: bool


class OidcManaged(Out):
    configured: bool                   # a client is set (by the hosting service, the operator or the board)
    managed: str                       # "hosting", "env" (instance configuration) or "" (the board, or none)
    enabled: bool                      # the module oidc is on
    issuer: str
    client_id: str
    secret_set: bool                   # never the secret
    scopes: str
    label: str
    password_login: bool
    match_email: bool
    token_auth: str
    redirect_uri: str                  # to register at the provider
    post_logout_redirect_uri: str
    backchannel_logout_uri: str


class OidcLinkOut(Out):
    login: str
    member_id: str | None
    issuer: str
    sub: str
    linked_at: str
    by: str                            # "hosting", "member" or "email"
    active: bool                       # the login is active


class OidcLinks(Out):
    version: int
    links: list[OidcLinkOut]


class OidcUnlinked(Out):
    login: str
    unlinked: bool                     # false: there was no link


@router.get("/healthz", response_model=Health)
def healthz(request: Request):
    services = get_services(request.app)
    return {"status": "ok", "provisioned": services is not None, "version": __version__}


def source_url(configured: str) -> str:
    """The source of this instance (AGPL §13): the operator's, or Zäme's own at the running version."""
    return configured or f"{PUBLIC_SOURCE}/-/tree/v{__version__}"


@router.get("/api/instance", response_model=Instance)
def instance(request: Request):
    services = get_services(request.app)
    cfg = services.repo.settings if services else {}
    return {"name": cfg.get("name", ""), "language": cfg.get("language", i18n.DEFAULT),
            "languages": i18n.LANGUAGES, "version": __version__, "provisioned": services is not None,
            "source_url": source_url(request.app.state.config.source_url), "modules": modules.sources(),
            "hosting_api": HOSTING_API}


def provision_token(request: Request, authorization: str = Header("")) -> None:
    """The hosting service's token. A dependency, so it is checked before the body: without the
    token the answer is 404 (no token configured) or 401, never a validation error."""
    config = request.app.state.config
    if not config.provision_token:
        raise HTTPException(404)
    token = authorization.removeprefix("Bearer ").strip()
    if not token or not secrets.compare_digest(token, config.provision_token):
        raise HTTPException(401)


@router.post("/api/instance/provision", status_code=201, response_model=Provisioned,
             dependencies=[Depends(provision_token)])
def provision(request: Request, body: Provision):
    config = request.app.state.config
    if DataRepo.is_data_dir(config.data_dir):
        raise HTTPException(409, "already provisioned")
    if body.dav:
        dav.validate(config, body.dav.url, body.dav.carddav_url, body.dav.username, body.dav.password)
    if body.oidc:
        if oidc.env_managed(config):
            raise HTTPException(409, "managed by ZAEME_OIDC__ISSUER")
        _validate_oidc(config, body.oidc, new=True)
    if body.oidc_link:
        oidc.check_subject(body.oidc_link.issuer, body.oidc_link.sub)
    chosen = None if body.modules is None else modules.parse(",".join(body.modules) or "none")
    if body.oidc or body.oidc_link:
        chosen = {**(chosen if chosen is not None else modules.defaults_new()), "oidc": True}
    with i18n.using(body.language):
        repo, member, invite = create_association(
            config.data_dir, name=body.name, language=body.language, first_name=body.first_name,
            last_name=body.last_name, email=body.email, username=body.username, modules=chosen)
    if body.dav:
        _set_dav(repo, config, body.dav)
    if body.oidc:
        _set_oidc(repo, config, body.oidc)
    user = Users(repo).get((body.username or "admin").strip().lower())
    if body.oidc_link:
        _link(repo, user, body.oidc_link)
    request.app.state.services = None  # picked up on the next request
    base = config.base_url or str(request.base_url)
    # the same rules as the invitation page: linked to a usable provider whose sign-in can start
    # (it needs the public address), so the invitation is not needed to get in; with password
    # login on it sets an optional fallback password, with it off it only leads to the provider
    on = "oidc" in modules.enabled(repo.settings, config)
    public = bool(config.base_url) or is_local_host(request.url.hostname)
    client = oidc.provider_for(repo, config, user, member) if on and public else None
    refused = oidc.password_refused(repo, config, user["username"]) if on else None
    return {"member_id": member["id"], "username": body.username,
            "invite_link": f"{base.rstrip('/')}/invite/{invite}",
            "invite_needed": client is None, "password_login": refused is None}


def _set_dav(repo: DataRepo, config, account: DavAccount) -> str:
    url, __, __ = dav.validate(config, account.url, account.carddav_url, account.username, account.password)
    server = urlsplit(url).hostname or ""
    with repo.write("Kalender- und Adressbuch-Server eingerichtet [hosting]"):
        events.append(repo, "dav-connection-set", "hosting", server=server, password_changed=True, enabled=True)
        dav.save(repo, config, url, account.carddav_url, account.username, account.password,
                 enabled=True, auto_create=account.auto_create, managed="hosting")
    provider.forget(repo)
    repo.jobs.enqueue(dav.CHECK_JOB, unique=True)
    provider.request(repo, config)
    return server


def _provisioned_repo(request: Request) -> DataRepo:
    services = get_services(request.app)
    if services is None:
        raise HTTPException(409, "not provisioned")
    return services.repo


@router.put("/api/instance/dav", response_model=DavManaged, dependencies=[Depends(provision_token)])
def set_dav(request: Request, body: DavAccount):
    """The hosting service connects the association's CalDAV/CardDAV account (or gives it a new
    password). Replaces a connection an administrator set up in the app."""
    if dav.env_managed(request.app.state.config):
        raise HTTPException(409, "managed by ZAEME_DAV__URL")
    return {"server": _set_dav(_provisioned_repo(request), request.app.state.config, body), "connected": True}


@router.delete("/api/instance/dav", response_model=DavManaged, dependencies=[Depends(provision_token)])
def remove_dav(request: Request):
    """Remove the connection the hosting service set; one the board set up in the app stays."""
    repo = _provisioned_repo(request)
    conn = dav.load(repo, request.app.state.config, decrypt=False)
    if conn and conn.managed == "hosting":
        with repo.write("Kalender- und Adressbuch-Server entfernt [hosting]"):
            events.append(repo, "dav-connection-removed", "hosting")
            dav.remove(repo)
        provider.forget(repo)
        conn = None
    return {"server": conn.server if conn else "", "connected": conn is not None}


# ---------------------------------------------------------------- OpenID Connect (module oidc)
def _validate_oidc(config, body: OidcClientIn, new: bool = False) -> None:
    """Everything that can be checked before anything is written; ``new``: no secret is stored
    yet (provisioning), so one the token_auth needs must come with the request."""
    oidc.validate(config, body.issuer, body.client_id, body.scopes, body.label, body.token_auth, body.client_secret or None)
    if new and body.token_auth.strip() in ("client_secret_basic", "client_secret_post") and not body.client_secret:
        raise oidc.OidcSettingsError(_("Für diese Art der Client-Anmeldung braucht es ein Client-Secret."))


def _set_oidc(repo: DataRepo, config, body: OidcClientIn) -> None:
    """Store the client as the hosting service's and switch the module on (one commit)."""
    host = urlsplit(body.issuer.strip()).hostname or ""
    with repo.write("Anmeldung mit OpenID Connect eingerichtet [hosting]"):
        events.append(repo, "oidc-configured", "hosting", issuer=host, secret_changed=bool(body.client_secret))
        oidc.save(repo, config, issuer=body.issuer, client_id=body.client_id, client_secret=body.client_secret or None,
                  scopes=body.scopes, label=body.label, password_login=body.password_login,
                  match_email=body.match_email, token_auth=body.token_auth, managed="hosting")
        chosen = modules.chosen(repo.settings)
        if "oidc" not in chosen:
            repo.save_settings({**repo.settings, "modules": {
                **(repo.settings.get("modules") or {}), **{k: k in chosen for k in modules.MODULES}, "oidc": True}})


def _oidc_state(request: Request, repo: DataRepo) -> dict:
    config = request.app.state.config
    c = oidc.load(repo, config, decrypt=False)
    base = (config.base_url or str(request.base_url)).rstrip("/")
    return {"configured": c is not None, "managed": c.managed if c else "",
            "enabled": "oidc" in modules.enabled(repo.settings, config),
            "issuer": c.issuer if c else "", "client_id": c.client_id if c else "", "secret_set": bool(c and c.secret_set),
            "scopes": c.scopes if c else "", "label": c.label if c else "", "password_login": c.password_login if c else True,
            "match_email": c.match_email if c else False, "token_auth": c.token_auth if c else "",
            "redirect_uri": oidc.redirect_uri(base), "post_logout_redirect_uri": base + "/",
            "backchannel_logout_uri": base + oidc.BACKCHANNEL_PATH}


def _settings_error(exc: oidc.OidcSettingsError) -> HTTPException:
    return HTTPException(422, str(exc))


@router.get("/api/instance/oidc", response_model=OidcManaged, dependencies=[Depends(provision_token)])
def get_oidc(request: Request):
    return _oidc_state(request, _provisioned_repo(request))


@router.put("/api/instance/oidc", response_model=OidcManaged, dependencies=[Depends(provision_token)])
def set_oidc(request: Request, body: OidcClientIn):
    """The hosting service sets the instance's OpenID Connect client (or a new secret) and
    switches the module on. Replaces a client the board set up in the app."""
    config = request.app.state.config
    if oidc.env_managed(config):
        raise HTTPException(409, "managed by ZAEME_OIDC__ISSUER")
    repo = _provisioned_repo(request)
    _validate_oidc(config, body)
    _set_oidc(repo, config, body)
    return _oidc_state(request, repo)


@router.delete("/api/instance/oidc", response_model=OidcManaged, dependencies=[Depends(provision_token)])
def remove_oidc(request: Request):
    """Remove the hosting service's client (one the board set up stays); the links stay too."""
    repo = _provisioned_repo(request)
    c = oidc.load(repo, request.app.state.config, decrypt=False)
    if c and c.managed == "hosting":
        with repo.write("Anmeldung mit OpenID Connect entfernt [hosting]"):
            events.append(repo, "oidc-removed", "hosting")
            oidc.remove(repo)
    return _oidc_state(request, repo)


def _link_out(name: str, ln: dict, users: Users) -> dict:
    u = users.get(name) or {}
    return {"login": name, "member_id": ln.get("member_id"), "issuer": ln.get("issuer", ""), "sub": ln.get("sub", ""),
            "linked_at": ln.get("at", ""), "by": ln.get("by", ""), "active": bool(u.get("active"))}


def _link(repo: DataRepo, user: dict, body: OidcSubject) -> dict:
    issuer, sub = oidc.check_subject(body.issuer, body.sub)
    other = oidc.find(repo, issuer, sub)
    if other and other != user["username"]:
        raise oidc.OidcLinkTaken(other)
    with repo.write(f"Anmeldung mit OpenID Connect verknüpft [hosting] [{user['username']}]"):
        events.append(repo, "oidc-linked", "hosting", login=user["username"], member=user.get("member_id"),
                      by="hosting", issuer=urlsplit(issuer).hostname or "")
        return oidc.set_link(repo, user["username"], user.get("member_id"), issuer, sub, "hosting")


@router.get("/api/instance/oidc/links", response_model=OidcLinks, dependencies=[Depends(provision_token)])
def oidc_links(request: Request):
    """Every link, for the hosting service to reconcile with its accounts."""
    repo = _provisioned_repo(request)
    users = Users(repo)
    return {"version": HOSTING_API,
            "links": [_link_out(n, ln, users) for n, ln in sorted(oidc.links(repo).items())]}


@router.put("/api/instance/oidc/links/{login}", response_model=OidcLinkOut, dependencies=[Depends(provision_token)])
def put_oidc_link(login: str, request: Request, body: OidcSubject):
    """Link a login to a provider account (replaces the login's link); 409 when that account is
    another login's (remove that link first)."""
    repo = _provisioned_repo(request)
    users = Users(repo)
    user = users.get(login.strip().lower())
    if not user:
        raise HTTPException(404, "no such login")
    try:
        ln = _link(repo, user, body)
    except oidc.OidcLinkTaken as exc:   # also when set_link finds it under the lock (a race)
        raise HTTPException(409, f"linked to another login: {exc.login}") from None
    except oidc.OidcSettingsError as exc:
        raise _settings_error(exc) from None
    return _link_out(user["username"], ln, users)


@router.delete("/api/instance/oidc/links/{login}", response_model=OidcUnlinked, dependencies=[Depends(provision_token)])
def delete_oidc_link(login: str, request: Request):
    repo = _provisioned_repo(request)
    name = login.strip().lower()
    ln = oidc.link_of(repo, name)
    if ln:
        with repo.write(f"Anmeldung mit OpenID Connect gelöst [hosting] [{name}]"):
            events.append(repo, "oidc-unlinked", "hosting", login=name, member=ln.get("member_id"), by="hosting")
            oidc.remove_link(repo, name)
    return {"login": name, "unlinked": bool(ln)}
