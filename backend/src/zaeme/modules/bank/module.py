"""The descriptor of the module bank (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "bank", N_("Bankimport"),
    N_("Kontoauszüge (camt.052/053/054) hochladen und Zahlungen den Rechnungen zuordnen."),
    routers=("zaeme.modules.bank.api:router",),
)
