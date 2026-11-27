"""Logic of the fixture module: one note per member in ``fixture/<member>.yaml``."""

from pydantic import BaseModel

from zaeme.module_api import translator

_, N_ = translator("fixture")


class Settings(BaseModel):
    greeting: str = "Hallo"
    limit: int = 3


class InstanceConfig(BaseModel):
    url: str = ""


def path(member_id: str) -> str:
    return f"fixture/{member_id}.yaml"


def note(repo, member_id: str) -> dict | None:
    return repo.read_data(path(member_id)) if (repo.path / path(member_id)).exists() else None


def hello() -> str:
    return _("Grüezi vom Testmodul")


def shared() -> str:
    return _("Nicht gefunden.")   # translated by core's catalog: the module needs no entry of its own
