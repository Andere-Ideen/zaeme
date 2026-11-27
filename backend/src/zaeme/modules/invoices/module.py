"""The descriptor of the module invoices (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "invoices", N_("Mitgliederbeiträge"),
    N_("Beitragsrechnungen mit QR-Einzahlungsschein, PDF-Briefe, Zahlungen erfassen."),
    default_new=True,
    jobs={"archive-invoices": "zaeme.modules.invoices.tasks:archive_invoices"},
    routers=("zaeme.modules.invoices.api:router",),
)
