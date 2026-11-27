"""The stable surface for modules developed outside Zäme's source tree (``docs/MODULES-AUTHORS.md``).

An external module imports from here and nothing else in Zäme: anything else may change in any
release. ``API_VERSION`` follows the rules in ``core/descriptor.py``: a minor version adds names,
a major version removes or changes them (listed in the release notes).

The descriptor types are imported at once and cost nothing, so a package's ``__init__.py`` can
hold its ``MODULE = Module(...)``; everything else is imported on first use (PEP 562), so reading
a descriptor never loads FastAPI routers, the ledger or the PDF library.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

from .core.descriptor import API_VERSION, Module, Permission
from .core.i18n import N_, translator

# name -> "module:attribute" (or "module" for a whole module), imported when first used
_LAZY = {
    # API
    "Ctx": "zaeme.api.deps:Ctx",
    "require": "zaeme.api.deps:require",
    "reader": "zaeme.api.deps:reader",
    # a logged-in user (a session): never an API token, which reads only what its scope names
    "login": "zaeme.api.deps:user_dep",
    "ctx_dep": "zaeme.api.deps:ctx_dep",
    "schemas": "zaeme.api.schemas",
    "Out": "zaeme.api.schemas:Out",
    "Partial": "zaeme.api.schemas:Partial",
    "Open": "zaeme.api.schemas:Open",
    "MessageOut": "zaeme.api.schemas:MessageOut",
    "file": "zaeme.api.schemas:file",
    "serialize": "zaeme.api.serialize",
    "UserError": "zaeme.core.errors:UserError",
    # data
    "DataRepo": "zaeme.core.repo:DataRepo",
    "Ledger": "zaeme.core.ledger:Ledger",
    "members": "zaeme.core.members",
    "events": "zaeme.core.events",
    "projects": "zaeme.core.projects",
    "pdf": "zaeme.core.pdf",
    "jobs": "zaeme.core.jobs",
    "mail": "zaeme.modules.mail.core",
    # settings of a module
    "module_settings": "zaeme.core.module_settings:read",
    "save_module_settings": "zaeme.core.module_settings:save",
    "module_config": "zaeme.core.module_settings:instance",
}

__all__ = ["API_VERSION", "Module", "Permission", "N_", "translator", *_LAZY]


def __getattr__(name: str) -> Any:
    spec = _LAZY.get(name)
    if spec is None:
        raise AttributeError(f"zaeme.module_api has no {name!r}: modules may use only {', '.join(__all__)}")
    mod, __, attr = spec.partition(":")
    obj = importlib.import_module(mod)
    value = getattr(obj, attr) if attr else obj
    globals()[name] = value
    return value


if TYPE_CHECKING:   # for type checkers and editors: the same names, imported directly
    from .api import schemas, serialize  # noqa: F401
    from .api.deps import Ctx, ctx_dep, reader, require  # noqa: F401
    from .api.deps import user_dep as login  # noqa: F401
    from .api.schemas import MessageOut, Open, Out, Partial, file  # noqa: F401
    from .core import events, jobs, members, pdf, projects  # noqa: F401
    from .core.errors import UserError  # noqa: F401
    from .core.ledger import Ledger  # noqa: F401
    from .core.module_settings import instance as module_config  # noqa: F401
    from .core.module_settings import read as module_settings  # noqa: F401
    from .core.module_settings import save as save_module_settings  # noqa: F401
    from .core.repo import DataRepo  # noqa: F401
    from .modules.mail import core as mail  # noqa: F401
