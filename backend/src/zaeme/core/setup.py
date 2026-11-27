"""Creating a new association: data directory plus the first administrator.

Used by ``zaeme init``, by the container entrypoint on first start (``zaeme init --if-empty``)
and by the meta service through ``POST /api/instance/provision``.
"""

from __future__ import annotations

from .auth import Users
from .members import Members
from .modules import defaults_new
from .repo import DataRepo


def create_association(path, *, name: str = "", language: str = "de", first_name: str, last_name: str,
                       email: str = "", username: str = "admin", password: str | None = None,
                       modules: dict[str, bool] | None = None) -> tuple[DataRepo, dict, str | None]:
    """Create the data directory and an admin login. Returns (repo, member, invitation token or None).

    A new association starts small (members, bookkeeping, membership fees); ``modules`` overrides that.
    """
    settings = {"language": language, "modules": modules if modules is not None else defaults_new()}
    if name:
        settings["name"] = name
    repo = DataRepo.create(path, settings)
    with repo.write("Administrator erfasst", ("Zäme", "zaeme@localhost")):
        m = Members(repo).create({"first_name": first_name, "last_name": last_name, "email": email,
                                  "function": "Administrator/in"})
        token = Users(repo).create(username or "admin", m["id"], ["admin", "board", "treasurer"], password)
    return repo, m, token
