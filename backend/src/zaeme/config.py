"""Instance configuration: how this Zäme server runs (not the association's settings).

Sources, highest priority first:

1. environment variables ``ZAEME_*`` (nested keys with ``__``, e.g. ``ZAEME_SMTP__HOST``)
2. a ``.env`` file in the working directory (or ``ZAEME_ENV_FILE``)
3. the YAML file ``ZAEME_CONFIG`` (default ``config.yaml``)
4. the defaults below

Secrets (``secret_key``, ``provision_token``, ``smtp.password``, ``dav.password``, ``oidc.client_secret``) belong in the environment or
``.env``, never in the data repository. The association's own settings (name, IBAN, fees …) live
in ``settings.yaml`` inside the data repository and are edited in the app.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic_settings import (BaseSettings, NoDecode, PydanticBaseSettingsSource, SettingsConfigDict,
                               YamlConfigSettingsSource)


# Zäme's own source (AGPL §13): Help links it at the version that runs, unless ZAEME_SOURCE_URL names
# the source of a modified instance.
PUBLIC_SOURCE = "https://gitlab.com/andere-ideen/zaeme"


class SmtpConfig(BaseModel):
    host: str = ""
    port: int = 587
    user: str = ""
    password: str = ""
    sender: str = ""                   # From address; default: the association's e-mail
    starttls: bool = True
    ssl: bool = False                  # implicit TLS (port 465) instead of STARTTLS
    dry_run: bool = False              # write messages to <data_dir>/.zaeme/outbox/ instead of sending


class ProviderConfig(BaseModel):
    """Where groups, address books and calendars go (see ``core/provider.py`` and
    docs/ARCHITECTURE.md). Only with the module ``addressbooks``. ``none``: to a
    CalDAV/CardDAV server once one is connected (``dav`` below, or on the page *Kalender und
    Adressbücher*), else nowhere; ``files``: into a folder instead (for checking, or a script)."""

    kind: Literal["none", "files"] = "none"
    path: str = ""                     # files: target folder; default <data_dir>/.zaeme/provider
    domain: str = ""                   # the association's mail domain (list addresses), e.g. verein.example.ch
    sync_every: int = 3600             # seconds between scheduled syncs (changes also sync after a short delay)


class DavConfig(BaseModel):
    """A CalDAV/CardDAV server (any standard one: Nextcloud, Radicale, Baïkal, Stalwart …).

    With ``url`` set, the connection is managed by whoever runs the instance (a hosting service):
    the page shows it read-only and the password comes from here (``ZAEME_DAV__PASSWORD``, a
    secret: environment or .env only). Without it, an administrator connects a server in the app.
    The network rules are the operator's alone (``core/davclient.py``)."""

    url: str = ""                      # CalDAV (and CardDAV) server or discovery URL, e.g. https://dav.example.ch
    carddav_url: str = ""              # only when CardDAV lives at another address
    username: str = ""
    password: str = ""                 # secret
    auto_create: bool = True           # managed connection: a calendar and an address book per group
    allow_private: bool = False        # also servers in the local or a private network (Radicale on the LAN)
    allow_http: bool = False           # also unencrypted http:// (else only to localhost)
    timeout: float = 20.0              # seconds per request
    max_bytes: int = 5_000_000         # largest answer read from the server


class OidcConfig(BaseModel):
    """Login with OpenID Connect (module ``oidc``, docs/ARCHITECTURE.md): any standard provider.

    With ``issuer`` set, the client is managed by whoever runs the instance: the board's page shows
    it read-only and the secret comes from here (``ZAEME_OIDC__CLIENT_SECRET``, a secret:
    environment or .env only). Without it, a hosting service (``PUT /api/instance/oidc``) or the
    board sets it up in the app. The network rules below are the operator's alone."""

    issuer: str = ""                   # e.g. https://id.example.ch/realms/verein (exactly as the provider names it)
    client_id: str = ""
    client_secret: str = ""            # secret; empty for a public client (PKCE only)
    scopes: str = "openid email profile"
    label: str = ""                    # the button: "Anmelden mit <label>"; default: the issuer's host
    password_login: bool = True        # false: logins with a link can't use their password any more
    match_email: bool = False          # link on the first login by a verified e-mail address
    token_auth: str = ""               # client_secret_basic, client_secret_post or none ("": by the secret)
    allow_private: bool = False        # also providers in the local or a private network
    allow_http: bool = False           # also unencrypted http:// (else only to localhost)
    allow_hs256: bool = False          # ID tokens signed with the client secret (HS256); else RS256/PS256/ES256 only
    timeout: float = 10.0              # seconds per request (the login waits for it)
    max_bytes: int = 1_000_000         # largest answer read from the provider


class WorkerConfig(BaseModel):
    interval: float = 5.0           # seconds between queue checks
    housekeeping_every: int = 3600  # seconds


class ModulesConfig(BaseModel):
    """Modules developed outside Zäme (Python packages, docs/MODULES-AUTHORS.md). ``external``: the
    ones the operator allows; an installed package that is not listed stays inert. Each module's own
    part is a section named after it, validated by the module (``ZAEME_MODULES__HELLO__URL=…``).
    The API and the worker must see the same list."""

    model_config = ConfigDict(extra="allow")

    # ZAEME_MODULES__EXTERNAL=hello,tournament (pydantic-settings would read a list only as JSON)
    external: Annotated[list[str], NoDecode] = []

    @field_validator("external", mode="before")
    @classmethod
    def _split(cls, value):
        if isinstance(value, str):
            return [k.strip() for k in value.split(",") if k.strip()]
        return value


class SeedConfig(BaseModel):
    """Values for the first start with an empty data directory (``zaeme init --if-empty``)."""

    name: str = ""
    language: str = "de"
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    username: str = "admin"


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ZAEME_", env_nested_delimiter="__", extra="ignore")

    data_dir: Path = Path("data")
    base_url: str = ""                 # public URL, e.g. https://verein.example.ch (invitation links)
    host: str = "127.0.0.1"
    port: int = 8000
    forwarded_allow_ips: str = "127.0.0.1"
    secret_key: str = ""               # empty: generated once in <data_dir>/.zaeme/secret_key
    session_max_age: int = 8 * 3600
    log_level: str = "info"
    provision_token: str = ""          # enables POST /api/instance/provision (meta service)
    api_docs: bool = False             # serve /api/openapi.json and /api/docs (development only)
    source_url: str = ""               # where the source of this instance is, if modified (AGPL §13); "" = PUBLIC_SOURCE
    smtp: SmtpConfig = SmtpConfig()
    provider: ProviderConfig = ProviderConfig()
    dav: DavConfig = DavConfig()
    oidc: OidcConfig = OidcConfig()
    worker: WorkerConfig = WorkerConfig()
    seed: SeedConfig = SeedConfig()
    modules: ModulesConfig = ModulesConfig()

    @property
    def secure_cookies(self) -> bool:
        return self.base_url.startswith("https://")

    @classmethod
    def settings_customise_sources(cls, settings_cls: type[BaseSettings], init_settings: PydanticBaseSettingsSource,
                                   env_settings: PydanticBaseSettingsSource, dotenv_settings: PydanticBaseSettingsSource,
                                   file_secret_settings: PydanticBaseSettingsSource):
        yaml_file = os.environ.get("ZAEME_CONFIG", "config.yaml")
        sources = [init_settings, env_settings, dotenv_settings]
        if Path(yaml_file).is_file():
            sources.append(YamlConfigSettingsSource(settings_cls, yaml_file=yaml_file))
        return (*sources, file_secret_settings)


def load_config(**overrides) -> Config:
    """Read the configuration. Keyword arguments (e.g. from the command line) win over everything."""
    env_file = os.environ.get("ZAEME_ENV_FILE", ".env")
    return Config(_env_file=env_file if Path(env_file).is_file() else None,
                  **{k: v for k, v in overrides.items() if v is not None})
