"""The descriptor of a module (``Module``), on its own so that a descriptor file imports nothing
else: ``zaeme/modules/<key>/module.py`` and external packages (through ``zaeme.module_api``).
The registry that loads them is ``core/modules.py``."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

# the version of the stable surface ``zaeme.module_api``: a minor version adds names, a major one
# removes or changes them. A module written for (1, 0) loads on (1, x), x >= 0.
# 1.1: ``forget_member`` may return a callable that runs after the deletion's commit (so a
# rolled-back deletion leaves .zaeme/ alone).
API_VERSION = (1, 1)


@dataclass(frozen=True)
class Permission:
    roles: tuple[str, ...]          # from the fixed ``auth.ROLES``
    label: str                      # an N_() text


@dataclass(frozen=True)
class Module:
    """A module's descriptor. Code is given as import strings (``"pkg.mod:attr"``), resolved on use."""

    key: str
    label: str
    description: str
    api: tuple[int, int] = API_VERSION            # the module API version it was written for
    source_url: str = ""                          # where its source is (AGPL §13); required for external ones
    requires: tuple[str, ...] = ()
    default_new: bool = False                     # on for newly created associations (built-ins only)
    permissions: Mapping[str, Permission] = field(default_factory=dict)   # hidden while the module is off
    jobs: Mapping[str, str] = field(default_factory=dict)       # worker job kind -> handler (repo, payload, cfg) -> str
    run_when_off: tuple[str, ...] = ()            # job kinds that still run while the module is off
    schedules: Mapping[str, str] = field(default_factory=dict)  # job kind -> (cfg, repo) -> seconds | None
    available: str | Callable[[Any], bool] | None = None        # (instance config) -> can it run here?
    unavailable_reason: str = ""
    # its record files in the data directory, as glob patterns without the suffix ("donors/D*"):
    # read and written with ``DataRepo.read_data`` / ``write_data`` (YAML), converted from JSON by
    # ``DataRepo.migrate()``
    records: tuple[str, ...] = ()
    routers: tuple[str, ...] = ()                 # FastAPI routers, in the order they are included
    public: tuple[str, ...] = ()                  # external: paths that need no login
    settings: str = ""                            # pydantic model of the ``<key>:`` namespace in settings.yaml
    instance_config: str = ""                     # pydantic model of ``modules.<key>`` in the instance config
    locale: str = ""                              # external: "pkg:dir" with fr/it/en.json (API texts)
    frontend: str = ""                            # external: "pkg:dir" with index.tsx (copied into the SPA build)
    hooks: str = ""                               # a Python module with the optional core hooks
    member_fields_used: tuple[str, ...] = ()      # member fields shown to the member while the module is on ("iban")
    ledger_links: tuple[str, ...] = ()            # booking meta keys a storno keeps (link to its records)
    # set by the loader, never by the module
    external: bool = False
    package: str = ""                             # distribution name and version of an external module
    version: str = ""
    broken: str = ""                              # why it could not be loaded (an N_() text), else ""
    detail: str = ""                              # the technical part of that reason (not translated)
