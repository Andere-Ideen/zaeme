"""The descriptor of the module addressbooks (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "addressbooks", N_("Adressbücher"),
    N_("Adressbuch (vCard) pro Gruppe zum Herunterladen; jedes Mitglied bestimmt, wer ausser dem Vorstand seine Kontaktdaten sieht. Schreibt Adressbücher und Kalender der Gruppen auf einen CalDAV- und CardDAV-Server (Nextcloud, Radicale, Baïkal …), wenn einer verbunden ist."),
    requires=("groups",),
    jobs={"provider-sync": "zaeme.modules.addressbooks.tasks:provider_sync",
          "dav-check": "zaeme.modules.addressbooks.tasks:dav_check"},
    schedules={"provider-sync": "zaeme.modules.addressbooks.tasks:sync_every"},
    routers=("zaeme.modules.addressbooks.api:router", "zaeme.modules.addressbooks.dav_api:router"),
    hooks="zaeme.modules.addressbooks.hooks",
)
