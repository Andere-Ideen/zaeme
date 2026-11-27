"""The descriptor of the module donations (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "donations", N_("Spenden"),
    N_("Spenden pro Spender/in buchen (Mitglieder und externe Spender/innen), Übersicht pro Jahr, jährliche Spendenbestätigung als PDF für steuerbefreite Vereine."),
    jobs={"archive-donation-receipts": "zaeme.modules.donations.tasks:archive_receipts"},
    records=("donors/D*",),
    routers=("zaeme.modules.donations.api:router",),
    hooks="zaeme.modules.donations.hooks",
)
