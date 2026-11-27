"""A module's own settings: the namespace ``<key>:`` in ``settings.yaml`` (the association's,
versioned) and ``modules.<key>`` in the instance configuration (the operator's: server addresses,
secrets). Each is validated with the pydantic model the descriptor names (``Module.settings``,
``Module.instance_config``) when the module reads or saves it, never by core: a module upgraded
with a stricter model, or a broken one, never stops the board from saving core settings."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError

from . import modules
from .errors import UserError
from .i18n import _


def _model(key: str, field: str) -> type[BaseModel]:
    m = modules.MODULES.get(key)
    spec = getattr(m, field, "") if m else ""
    if not spec:
        raise LookupError(f"Modul {key} hat kein {field}")
    return modules.resolve(spec)


def _problem(key: str, exc: ValidationError) -> UserError:
    where = "; ".join(".".join(str(p) for p in (key, *e.get("loc", ()))) + ": " + e.get("msg", "") for e in exc.errors())
    return UserError(_("Die Einstellungen des Moduls %(module)s sind ungültig: %(problem)s",
                       module=modules.label(key), problem=where))


def read(ctx_or_repo: Any, key: str) -> BaseModel:
    """The module's namespace of ``settings.yaml``, parsed (defaults for missing fields)."""
    raw = ctx_or_repo.settings.get(key) or {}
    try:
        return _model(key, "settings").model_validate(raw)
    except ValidationError as exc:
        raise _problem(key, exc) from None


def save(ctx: Any, key: str, value: BaseModel | dict) -> BaseModel:
    """Validate and store the namespace in one commit ("Einstellungen geändert: <key>")."""
    model = _model(key, "settings")
    try:
        parsed = model.model_validate(value.model_dump() if isinstance(value, BaseModel) else value)
    except ValidationError as exc:
        raise _problem(key, exc) from None
    with ctx.write(f"Einstellungen geändert: {key}"):
        new = dict(ctx.repo.settings)
        new[key] = parsed.model_dump(mode="json")
        ctx.repo.save_settings(new)
    return parsed


def instance(config: Any, key: str) -> BaseModel:
    """``modules.<key>`` of the instance configuration (``ZAEME_MODULES__<KEY>__…``), parsed."""
    mods = getattr(config, "modules", None)
    raw = (getattr(mods, "model_extra", None) or {}).get(key) or {}
    return _model(key, "instance_config").model_validate(raw)
