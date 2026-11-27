"""The greeting (association settings, namespace ``hello:``) and who has read it
(``hello/read.yaml``: member ID -> when). Every change goes through ``ctx.write()``."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel

from zaeme.module_api import translator

_, N_ = translator("hello")

READ = "hello/read.yaml"


class Settings(BaseModel):
    greeting: str = ""
    until: str = ""          # ISO date; empty: no end


def marks(repo) -> dict[str, str]:
    return (repo.read_data(READ) or {}).get("read", {})


def mark_read(repo, member_id: str) -> None:
    """Call inside ``ctx.write()``."""
    data = repo.read_data(READ) or {"read": {}}
    data.setdefault("read", {})[member_id] = dt.datetime.now().isoformat(timespec="seconds")
    repo.write_data(READ, data)


def forget(repo, member_id: str) -> None:
    data = repo.read_data(READ)
    if data and member_id in data.get("read", {}):
        del data["read"][member_id]
        repo.write_data(READ, data)


def current(settings: Settings, today: dt.date | None = None) -> str:
    """The greeting while it is shown, else ""."""
    today = today or dt.date.today()
    if settings.until and settings.until < today.isoformat():
        return ""
    return settings.greeting


def saved_message() -> str:
    return _("Gruss gespeichert.")
