"""The descriptor of the module documents (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module, Permission


MODULE = Module(
    "documents", N_("Dokumente"),
    N_("Statuten, Reglemente, Protokolle und weitere Vereinsdokumente mit allen Fassungen; sichtbar für den Vorstand oder für alle Mitglieder."),
    permissions={"documents.manage": Permission(("board", "admin"), N_("Vereinsdokumente ablegen und Vorstandsdokumente lesen"))},
    records=("documents/association/*/document",),
    routers=("zaeme.modules.documents.api:router",),
)
