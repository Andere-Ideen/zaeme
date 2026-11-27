"""The descriptor of the module reminders (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module


MODULE = Module(
    "reminders", N_("Mahnwesen"),
    N_("Mahnstufen mit Fristen und Gebühren, Mahnbriefe als PDF."),
    requires=("invoices",),
    routers=("zaeme.modules.reminders.api:router",),
)
