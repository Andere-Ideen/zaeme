"""Worker jobs of the address books module. ``provider-sync``: build the desired state (groups,
accounts, list addresses, address books, calendars) and hand it to the provider (a folder, or a
connected CalDAV/CardDAV server). ``dav-check``: test the connection to the server and list its
collections (``core/dav.py``). A handler takes the data repository, the job payload and the
instance configuration; raising means "retry later"."""

from __future__ import annotations

from ...core import dav, i18n, provider
from ...core.repo import DataRepo
from ..groups import core as G
from . import core as A


def provider_sync(repo: DataRepo, payload: dict, cfg=None) -> str:
    def build() -> dict:
        # group names and the directory's name in the association's language, like letters
        with i18n.using(repo.settings.get("language")):
            return A.Books(repo, G.Groups(repo)).state(cfg)
    return provider.run(repo, cfg, build, force=bool((payload or {}).get("full")))


def dav_check(repo: DataRepo, payload: dict, cfg=None) -> str:
    return dav.run_check(repo, cfg)


def sync_every(cfg, repo=None) -> float | None:
    """Groups, books, calendars to a folder or DAV server: only with a provider."""
    return cfg.provider.sync_every if provider.configured(cfg, repo) else None
