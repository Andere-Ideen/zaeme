"""The descriptor of the module twint (``core/modules.py``): metadata and import strings only."""

from ...core.descriptor import Module, Permission
from ...core.i18n import N_


MODULE = Module(
    "twint", N_("TWINT"),
    N_("TWINT-Codes aus dem TWINT-Portal für Gruppen, Anlässe und Spenden: QR-Code zum Ausdrucken und auf der Seite des Anlasses; die Auszahlungen von TWINT werden pro Code mit Gebühren und Projekt gebucht."),
    permissions={"twint.manage": Permission(("treasurer", "admin"), N_("TWINT-Codes mit Konto und Projekt verwalten"))},
    records=("twint/T*",),
    routers=("zaeme.modules.twint.api:router", "zaeme.modules.twint.api:public_router"),
    ledger_links=("twint",),
)
