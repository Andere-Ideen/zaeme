"""Optional modules: everything beyond members and bookkeeping can be switched on and off.

The board's choice is stored in ``settings.yaml`` as ``modules: {groups: true, ...}`` (versioned,
one commit per change). Switching a module off never deletes data: its files stay in the data
repository and come back when it is switched on again (``docs/ARCHITECTURE.md``).

Every module, built-in or external, is described by one ``Module`` object (the descriptor):
metadata plus *import strings* for everything that is code, so reading the registry imports no
router, no PDF library and none of a module's logic. The built-in ones are listed in ``BUILTIN``
(``zaeme/modules/<key>/module.py``); modules developed outside the source tree are Python
packages with an entry point in the group ``zaeme.modules``, loaded only when the operator
allows them (``modules.external`` in the instance configuration). ``activate()`` builds the
registry (``MODULES``); a module that fails to load is kept as *broken* with the reason and stays
off, the rest of the app works (``docs/MODULES-AUTHORS.md``).
"""

from __future__ import annotations

import importlib
import importlib.metadata
import importlib.resources
import logging
import re
from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path
from typing import Any

from .descriptor import API_VERSION, Module, Permission
from .errors import UserError
from .i18n import N_, _

__all__ = ["API_VERSION", "Module", "Permission", "MODULES", "BUILTIN", "activate"]

log = logging.getLogger("zaeme.modules")

GROUP = "zaeme.modules"          # the entry point group of external modules
KEY_RE = re.compile(r"[a-z][a-z0-9]{1,23}\Z")

BUILTIN = ("invoices", "reminders", "bank", "mail", "applications", "groups", "budget", "expenses",
           "assembly", "households", "donations", "inventory", "documents", "addressbooks", "tokens", "events",
           "employment", "oidc", "twint")

# names an external module can't take: the built-in keys, words of the registry, and every first
# path segment of core and the built-in modules under /api/ and in the SPA (test_external_modules.py
# checks that this list covers them)
RESERVED = frozenset(BUILTIN) | {
    "core", "api", "modules", "external", "static", "assets", "public", "zaeme", "testing",
    "admin", "auth", "calendar", "dashboard", "dates", "finance", "forgot", "healthz", "help",
    "instance", "invite", "login", "logout", "me", "meetings", "members", "meta", "reports", "session",
    "apply", "signup", "assemblies", "assembly", "docs", "openapi", "projects", "accounts", "journal",
}

# booking meta keys core copies into every storno (``Ledger.reverse()``); modules add theirs
CORE_LEDGER_LINKS = ("invoice", "member")


# The core hooks (docs/MODULES-AUTHORS.md, 5): personal_data, delete_blockers, forget_member,
# keep_until and reverse_guard run for every loaded module, also while it is switched off (its
# data is still there, so the duties stay); after_write and housekeeping only while it is on.

# the registry: built-ins always, external modules after ``activate()``; filled in place, so a
# ``from .modules import MODULES`` stays valid
MODULES: dict[str, Module] = {}
JOB_MODULE: dict[str, str] = {}      # job kind -> module, for kinds dropped while the module is off
_JOB_OWNER: dict[str, str] = {}      # every job kind of a module -> module (also those of broken ones)
_resolved: dict[str, Any] = {}
_ignored: set[str] = set()           # installed but not allowed: logged once
_builtins: dict[str, Module] = {}


# ---------------------------------------------------------------- loading
def resolve(spec: str) -> Any:
    """``"pkg.mod:attr"`` -> the attribute, ``"pkg.mod"`` -> the module (cached)."""
    if spec not in _resolved:
        mod, __, attr = spec.partition(":")
        obj: Any = importlib.import_module(mod)
        for part in attr.split(".") if attr else ():
            obj = getattr(obj, part)
        _resolved[spec] = obj
    return _resolved[spec]


def resource_dir(spec: str) -> Path | None:
    """``"pkg:dir"`` -> the folder ``dir`` inside the installed package ``pkg``, or None."""
    if not spec:
        return None
    pkg, __, sub = spec.partition(":")
    try:
        base = Path(str(importlib.resources.files(pkg)))
    except (ModuleNotFoundError, TypeError):
        return None
    path = base / sub if sub else base
    return path if path.is_dir() else None


def _load_builtin(key: str) -> Module:
    if key not in _builtins:
        m = resolve(f"zaeme.modules.{key}.module:MODULE")
        assert isinstance(m, Module) and m.key == key, key
        _builtins[key] = m
    return _builtins[key]


def installed() -> list:
    """The installed external modules (``[project.entry-points."zaeme.modules"]``)."""
    return list(importlib.metadata.entry_points(group=GROUP))


def allowlist(config) -> list[str]:
    mods = getattr(config, "modules", None)
    return list(getattr(mods, "external", None) or [])


def _broken(m: Module, reason: str, detail: str = "") -> Module:
    return replace(m, broken=reason, detail=detail)


def _stub(key: str, package: str = "", version: str = "") -> Module:
    """A placeholder for a module whose descriptor could not be read."""
    return Module(key=key, label=key, description="", external=True, package=package, version=version)


def _distribution(ep) -> tuple[str, str]:
    dist = getattr(ep, "dist", None)
    return (dist.name, dist.version) if dist is not None else ("", "")


def load_external(ep) -> Module:
    """One entry point -> its descriptor, validated; any problem makes it *broken*, never an exception."""
    package, version = _distribution(ep)
    try:
        m = ep.load()
    except Exception as exc:  # noqa: BLE001 - a broken package must not stop the app
        log.exception("Modul %s konnte nicht geladen werden", ep.name)
        return _broken(_stub(ep.name, package, version), N_("Das Modul lässt sich nicht laden."), f"{type(exc).__name__}: {exc}")
    if not isinstance(m, Module):
        return _broken(_stub(ep.name, package, version), N_("Das Modul hat keine gültige Beschreibung."),
                       f"{ep.value} ist kein zaeme.module_api.Module")
    if m.key != ep.name:   # registered under the entry point's name: a descriptor can't claim another
        return _broken(_stub(ep.name, package, version), N_("Die Beschreibung des Moduls ist ungültig."),
                       f"key {m.key!r} != entry point {ep.name!r}")
    m = replace(m, external=True, package=package or m.package, version=version or m.version, default_new=False)
    problem = validate(m, ep.name)
    if problem:
        log.error("Modul %s abgelehnt: %s", ep.name, problem[1] or problem[0])
        return _broken(m, *problem)
    return m


def validate(m: Module, name: str) -> tuple[str, str] | None:
    """(reason, detail) when an external descriptor breaks a rule, else None."""
    from .auth import ROLES

    bad = N_("Die Beschreibung des Moduls ist ungültig.")
    if m.key != name:
        return bad, f"key {m.key!r} != entry point {name!r}"
    from .settings import AssociationSettings

    if not KEY_RE.match(m.key) or m.key in RESERVED or m.key in AssociationSettings.model_fields:
        return N_("Der Name des Moduls ist nicht erlaubt."), m.key   # also: the settings namespace is free
    try:
        major, minor = m.api
    except (TypeError, ValueError):
        return N_("Das Modul passt nicht zu dieser Zäme-Version."), f"api={m.api!r}"
    if major != API_VERSION[0] or minor > API_VERSION[1]:
        return (N_("Das Modul passt nicht zu dieser Zäme-Version."),
                f"api {major}.{minor}, Zäme {API_VERSION[0]}.{API_VERSION[1]}")
    if not re.match(r"https?://\S+\Z", m.source_url or ""):
        return bad, "source_url fehlt (AGPL §13)"
    for perm, p in m.permissions.items():
        if not perm.startswith(m.key + ".") or not isinstance(p, Permission) or not p.roles \
                or not set(p.roles) <= set(ROLES):
            return bad, f"permission {perm!r}"
    for kind in (*m.jobs, *m.schedules, *m.run_when_off):
        if not kind.startswith(m.key + "-"):
            return bad, f"job {kind!r}"
    if not set(m.schedules) <= set(m.jobs) or not set(m.run_when_off) <= set(m.jobs):
        return bad, "schedules / run_when_off ohne job"
    for pattern in m.records:
        if not pattern.startswith(m.key + "/"):
            return bad, f"records {pattern!r}"
    for link in m.ledger_links:
        if link in ("kind", "reverses", "user", *CORE_LEDGER_LINKS):
            return bad, f"ledger_links {link!r}"
    for path in m.public:
        if not _under(path, m.key):
            return bad, f"public {path!r}"
    return None


def _under(path: str, key: str) -> bool:
    return path == f"/api/{key}" or path.startswith(f"/api/{key}/")


def activate(config=None, entry_points: Iterable | None = None) -> dict[str, Module]:
    """Build the registry: the built-in modules, then the external ones the operator allows.

    ``entry_points`` replaces the discovered ones (tests). Returns ``MODULES``."""
    from . import i18n

    found: dict[str, Module] = {k: _load_builtin(k) for k in BUILTIN}
    allowed = set(allowlist(config))
    candidates: dict[str, list[Module]] = {}
    for ep in (installed() if entry_points is None else entry_points):
        if ep.name not in allowed:
            if ep.name not in _ignored:
                _ignored.add(ep.name)
                log.info("Modul %s ist installiert, aber nicht freigegeben (modules.external)", ep.name)
            continue
        candidates.setdefault(ep.name, []).append(load_external(ep))
    for key, mods in candidates.items():
        if key in found:          # a built-in key always wins
            log.error("Modul %s: der Name gehört einem eingebauten Modul", key)
            continue
        if len(mods) > 1:         # neither is more legitimate than the other
            log.error("Modul %s: der Name ist doppelt vergeben (%s)", key, ", ".join(m.package for m in mods))
            found[key] = _broken(replace(mods[0], package=", ".join(m.package for m in mods if m.package)),
                                 N_("Name doppelt vergeben."))
        else:
            found[key] = mods[0]
    _check_requires(found)
    MODULES.clear()
    MODULES.update(found)
    _index()
    i18n.DOMAINS.clear()
    for m in MODULES.values():
        if m.external and (path := resource_dir(m.locale)):
            i18n.DOMAINS[m.key] = path
    i18n.catalog.cache_clear()
    return MODULES


def _check_requires(found: dict[str, Module]) -> None:
    """A module that needs an unknown or broken one is broken too (also for cycles)."""
    changed = True
    while changed:
        changed = False
        for key, m in list(found.items()):
            if m.broken:
                continue
            missing = [r for r in m.requires if r not in found or found[r].broken]
            if missing or _cycle(found, key):
                found[key] = _broken(m, N_("Ein Modul, das es braucht, fehlt."), ", ".join(missing) or "Zyklus")
                changed = True


def _cycle(found: dict[str, Module], start: str) -> bool:
    seen, todo = set(), list(found[start].requires)
    while todo:
        k = todo.pop()
        if k == start:
            return True
        if k in seen or k not in found:
            continue
        seen.add(k)
        todo.extend(found[k].requires)
    return False


def _index() -> None:
    JOB_MODULE.clear()
    _JOB_OWNER.clear()
    for m in MODULES.values():
        for kind in m.jobs:
            _JOB_OWNER[kind] = m.key
            # a broken module's jobs are not dropped as "off": they wait until it loads again
            if kind not in m.run_when_off and not m.broken:
                JOB_MODULE[kind] = m.key
    from . import auth

    for perm in [p for p in auth.PERMISSIONS if p not in auth.CORE_PERMISSIONS]:
        del auth.PERMISSIONS[perm]
        auth.PERMISSION_LABELS.pop(perm, None)
    for m in loaded():
        for perm, p in m.permissions.items():
            auth.PERMISSIONS[perm] = set(p.roles)
            auth.PERMISSION_LABELS[perm] = p.label


def mark_broken(key: str, reason: str, detail: str = "") -> None:
    """A problem found after loading (a router that doesn't import or breaks a rule)."""
    m = MODULES[key]
    if not m.external:
        raise RuntimeError(f"eingebautes Modul {key}: {detail or reason}")
    log.error("Modul %s abgelehnt: %s", key, detail or reason)
    MODULES[key] = _broken(m, reason, detail)
    _check_requires(MODULES)
    _index()


def loaded() -> list[Module]:
    """The modules that loaded (on or off), in registry order."""
    return [m for m in MODULES.values() if not m.broken]


def translate(m: Module, text: str, **params) -> str:
    """A text of a module's descriptor or code in the current language: its own catalog first."""
    from . import i18n

    return i18n.translate_in(m.key if m.external else None, text, **params)


def permission_label(perm: str) -> str:
    from .auth import PERMISSION_LABELS

    m = MODULES.get(perm.split(".")[0])
    label = PERMISSION_LABELS.get(perm, perm)
    return translate(m, label) if m and perm in m.permissions else _(label)


# ---------------------------------------------------------------- hooks, jobs, schedules
def hook(m: Module, name: str) -> Callable | None:
    """The module's hook ``name``, or None. Raises when the hooks module doesn't import."""
    if not m.hooks:
        return None
    return getattr(resolve(m.hooks), name, None)


def hooks(name: str, keys: Iterable[str] | None = None) -> list[tuple[Module, Callable]]:
    """(module, function) for every loaded module (or those in ``keys``) that has the hook ``name``.

    A hooks module that doesn't import counts as a hook that raises: the caller decides (an
    export notes the module as incomplete, a deletion is refused)."""
    out = []
    for m in loaded():
        if keys is not None and m.key not in keys:
            continue
        try:
            fn = hook(m, name)
        except Exception as exc:  # noqa: BLE001
            if not m.external:
                raise
            log.exception("Modul %s: Hooks nicht ladbar", m.key)
            fn = _raiser(exc)
        if fn is not None:
            out.append((m, fn))
    return out


def _raiser(exc: Exception) -> Callable:
    def fn(*args, **kwargs):
        raise exc
    return fn


def handler(kind: str) -> Callable | None:
    """The worker handler of a module's job kind; None for an unknown kind or a broken module."""
    key = _JOB_OWNER.get(kind)
    m = MODULES.get(key) if key else None
    if m is None or m.broken:
        return None
    try:
        return resolve(m.jobs[kind])
    except Exception as exc:  # noqa: BLE001
        if not m.external:
            raise
        mark_broken(key, N_("Das Modul lässt sich nicht laden."), f"{type(exc).__name__}: {exc}")
        return None


def schedules(config, repo=None) -> dict[str, float]:
    """Job kind -> interval for every loaded module's schedules (None: not on this instance)."""
    out = {}
    for m in loaded():
        for kind, spec in m.schedules.items():
            try:
                every = resolve(spec)(config, repo)
            except Exception:  # noqa: BLE001
                if not m.external:
                    raise
                log.exception("Modul %s: Zeitplan %s fehlerhaft", m.key, kind)
                continue
            if every:
                out[kind] = float(every)
    return out


def member_fields_used(on: set[str]) -> set[str]:
    return {f for k in on if k in MODULES for f in MODULES[k].member_fields_used}


def ledger_links() -> tuple[str, ...]:
    return CORE_LEDGER_LINKS + tuple(link for m in MODULES.values() for link in m.ledger_links)


# ---------------------------------------------------------------- the board's choice
def _is_available(m: Module, config) -> bool:
    if config is None or m.available is None:
        return True
    try:
        fn = resolve(m.available) if isinstance(m.available, str) else m.available
        return bool(fn(config))
    except Exception:  # noqa: BLE001
        if not m.external:
            raise
        log.exception("Modul %s: available() fehlerhaft", m.key)
        return False


def chosen(settings: dict) -> set[str]:
    """The modules the board switched on (whether or not they can run on this instance).

    Settings without a ``modules`` key come from a version without modules: every built-in stays
    on, so an update never takes a feature away. The public application form stays as it was, and
    API tokens, public events and login with OpenID Connect (new ways in), payroll (new, and the most sensitive data) and TWINT are
    off until the board switches them on, as is every external module.
    """
    raw = settings.get("modules")
    if raw is None:
        on = {k for k, m in MODULES.items() if not m.external} - {"applications", "tokens", "events", "employment", "oidc", "twint"}
        if settings.get("applications_open"):
            on.add("applications")
        return on
    return {k for k, v in raw.items() if v and k in MODULES}


def enabled(settings: dict, config=None) -> set[str]:
    """The modules that are on and can run: chosen, loaded, available, and with what they need."""
    on = {k for k in chosen(settings) if not MODULES[k].broken and _is_available(MODULES[k], config)}
    changed = True
    while changed:  # a module whose requirement is off is off too
        changed = False
        for k in sorted(on):
            if not set(MODULES[k].requires) <= on:
                on.discard(k)
                changed = True
    return on


def missing(settings: dict) -> list[str]:
    """Modules switched on in ``settings.yaml`` that are not installed (any more)."""
    raw = settings.get("modules") or {}
    return sorted(k for k, v in raw.items() if v and k not in MODULES)


def unreadable(repo, settings: dict) -> list[str]:
    """Modules with data (``<key>/`` in the data directory) whose hooks can't run: no longer
    installed, or broken. The export names them as incomplete, a member deletion waits for them."""
    keys = {k for k in (settings.get("modules") or {}) if k not in MODULES}
    keys |= {k for k, m in MODULES.items() if m.broken}
    return sorted(k for k in keys if KEY_RE.match(k) and (repo.path / k).is_dir())


def defaults_new() -> dict[str, bool]:
    return {k: m.default_new for k, m in MODULES.items()}


def parse(spec: str) -> dict[str, bool]:
    """``"invoices,groups"`` / ``"all"`` / ``"none"`` (CLI) -> settings value."""
    spec = (spec or "").strip().lower()
    if spec == "all":
        keys = {k for k, m in MODULES.items() if not m.broken}
    elif spec in ("", "none"):
        keys = set()
    else:
        keys = {k.strip() for k in spec.split(",") if k.strip()}
        unknown = keys - set(MODULES)
        if unknown:
            raise UserError(_("Unbekanntes Modul: %(key)s", key=", ".join(sorted(unknown))))
    check_change(keys)
    return {k: k in keys for k in MODULES}


def check_change(new: set[str]) -> None:
    """Refuse a selection in which a module is on without what it needs."""
    for k in sorted(new):
        for req in MODULES[k].requires:
            if req not in new:
                raise UserError(_("%(module)s braucht %(required)s. Bitte zuerst %(required)s einschalten.",
                                   module=label(k), required=label(req)))


def label(key: str) -> str:
    m = MODULES.get(key)
    return translate(m, m.label) if m else key


def dependants(key: str) -> list[str]:
    return [m.key for m in MODULES.values() if key in m.requires]


def hidden_permissions(settings: dict, config=None) -> set[str]:
    on = enabled(settings, config)
    return {p for m in MODULES.values() if m.key not in on for p in m.permissions}


def describe(settings: dict, config=None) -> list[dict]:
    """All modules with labels in the current language and their state (admin page)."""
    choice, on = chosen(settings), enabled(settings, config)
    out = []
    for m in MODULES.values():
        avail = not m.broken and _is_available(m, config)
        reason = "" if avail else \
            (translate(m, m.broken) + (f" ({m.detail})" if m.detail else "")) if m.broken else translate(m, m.unavailable_reason)
        out.append({
            "key": m.key, "label": translate(m, m.label), "description": translate(m, m.description),
            "requires": [{"key": r, "label": label(r)} for r in m.requires],
            "required_by": [{"key": d, "label": label(d)} for d in dependants(m.key)],
            "chosen": m.key in choice, "enabled": m.key in on, "available": avail,
            "unavailable_reason": reason,
            "external": m.external, "broken": bool(m.broken), "package": m.package, "version": m.version,
            "source_url": m.source_url,
            "permissions": [translate(m, p.label) for p in m.permissions.values()] if m.external else [],
        })
    return out


def sources() -> list[dict]:
    """Every external module with version and source (AGPL §13: ``/api/instance``, *Help*)."""
    return [{"key": m.key, "package": m.package, "version": m.version, "source_url": m.source_url,
             "broken": bool(m.broken)} for m in MODULES.values() if m.external]


def _boot() -> None:
    """The built-ins at import time: the registry is never empty."""
    activate(None, entry_points=())


_boot()
