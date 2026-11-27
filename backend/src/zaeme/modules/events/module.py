"""The descriptor of the module events (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module, Permission


MODULE = Module(
    "events", N_("Anlässe"),
    N_("Öffentliche Anlässe (Konzert, Kurs, Fest) mit Anmeldung auch für Nichtmitglieder: Plätze, Warteliste, Anmeldeliste als CSV, Bestätigung per E-Mail; die Daten der Nichtmitglieder werden nach dem Anlass gelöscht."),
    requires=("groups",),
    permissions={"events.manage": Permission(("board", "admin"), N_("Anlässe ausschreiben und Anmeldelisten sehen"))},
    jobs={"events-cleanup": "zaeme.modules.events.tasks:cleanup"},
    schedules={"events-cleanup": "zaeme.modules.events.tasks:cleanup_every"},   # sign-ups of non-members (DSG)
    records=("events/*/event", "events/*/signups"),
    routers=("zaeme.modules.events.api:router", "zaeme.modules.events.api:public_router"),
    hooks="zaeme.modules.events.hooks",
)
