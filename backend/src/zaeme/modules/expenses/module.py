"""The descriptor of the module expenses (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "expenses", N_("Spesen"),
    N_("Mitglieder und externe Personen reichen Spesen mit Quittung und Abrechnungen für Arbeit ein; Kassier/in genehmigt und bucht sie und zahlt sie mit einer Zahlungsdatei (pain.001) im E-Banking aus."),
    records=("expenses/S*",),
    routers=("zaeme.modules.expenses.api:router",),
    hooks="zaeme.modules.expenses.hooks",
    member_fields_used=("iban",),    # the member enters the IBAN for the payout
    ledger_links=("claim",),
)
