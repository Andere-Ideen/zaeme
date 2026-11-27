"""The descriptor of the module applications (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "applications", N_("Online-Anmeldung"),
    N_("Öffentliches Formular für Beitrittsgesuche; der Vorstand nimmt sie an oder lehnt sie ab."),
    routers=("zaeme.modules.applications.api:router",),
)
