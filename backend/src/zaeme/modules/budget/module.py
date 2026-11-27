"""The descriptor of the module budget (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "budget", N_("Budget"),
    N_("Budget pro Geschäftsjahr; die Jahresrechnung zeigt Budget und Abweichung neben den Ist-Zahlen."),
    routers=("zaeme.modules.budget.api:router",),
)
