"""The descriptor of the module households (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "households", N_("Haushalte"),
    N_("Mitglieder zu Haushalten verbinden (z.B. Familien): der Beitragslauf stellt pro Haushalt eine Rechnung an die Kontaktperson, Kategorien mit Haushaltsbeitrag zählen einmal."),
    requires=("invoices",),
    records=("households/H*",),
    routers=("zaeme.modules.households.api:router",),
    hooks="zaeme.modules.households.hooks",
)
