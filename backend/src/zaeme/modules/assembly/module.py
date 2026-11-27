"""The descriptor of the module assembly (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module, Permission


MODULE = Module(
    "assembly", N_("Generalversammlung"),
    N_("Einladung mit Traktanden und Frist an alle Mitglieder, Präsenzliste, Abstimmungen und Wahlen, Protokoll."),
    permissions={"assembly.manage": Permission(("board", "admin"), N_("Generalversammlung vorbereiten und protokollieren"))},
    records=("assembly/A*",),
    routers=("zaeme.modules.assembly.api:router",),
    hooks="zaeme.modules.assembly.hooks",
)
