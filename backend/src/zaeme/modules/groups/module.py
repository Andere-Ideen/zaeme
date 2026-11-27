"""The descriptor of the module groups (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module, Permission


MODULE = Module(
    "groups", N_("Gruppen & Termine"),
    N_("Arbeitsgruppen mit Nachrichten, Sitzungen, Terminumfragen und Kalender-Abo."),
    permissions={"groups.manage": Permission(("board", "admin"), N_("Gruppen verwalten"))},
    records=("groups/*/group", "groups/*/messages/*", "groups/*/meetings/*"),
    routers=("zaeme.modules.groups.api:router", "zaeme.modules.groups.api:meetings_router"),
    hooks="zaeme.modules.groups.hooks",
)
