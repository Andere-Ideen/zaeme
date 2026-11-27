"""The descriptor of the module inventory (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module, Permission


MODULE = Module(
    "inventory", N_("Inventar"),
    N_("Instrumente, Kostüme und Material mit Seriennummer, Wert und Standort; Ausleihe an Mitglieder mit Geschichte."),
    permissions={"inventory.manage": Permission(("board", "admin"), N_("Inventar führen und ausleihen"))},
    records=("inventory/I*",),
    routers=("zaeme.modules.inventory.api:router",),
    hooks="zaeme.modules.inventory.hooks",
)
