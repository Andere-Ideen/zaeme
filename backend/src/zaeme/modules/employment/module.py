"""The descriptor of the module employment (``core/modules.py``): metadata and import strings only."""

from ...core.descriptor import Module, Permission
from ...core.i18n import N_


MODULE = Module(
    "employment", N_("Anstellungen & Löhne"),
    N_("Für Vereine, die einige Personen bezahlen (Dirigent/in, Trainer/in, Reinigung): Anstellungen, Stunden "
       "und Einsätze, Lohnabrechnungen mit AHV/IV/EO, ALV, Unfallversicherung und den Regeln für geringfügige "
       "Löhne, Buchung, Auszahlung per pain.001, Lohnmeldung und Angaben für den Lohnausweis."),
    permissions={
        "employment.read": Permission(("treasurer", "auditor", "admin"),
                                      N_("Anstellungen und Lohnabrechnungen einsehen")),
        "employment.write": Permission(("treasurer", "admin"), N_("Anstellungen erfassen, Löhne abrechnen und buchen")),
    },
    jobs={"employment-archive": "zaeme.modules.employment.archive:archive_payslips"},
    records=("employment/E*", "employment/people/P*", "employment/drafts/*", "employment/payslips/*/L*",
             "employment/rates/*", "employment/entries/*/E*"),
    routers=("zaeme.modules.employment.api:router",),
    settings="zaeme.modules.employment.core:Settings",
    hooks="zaeme.modules.employment.hooks",
    ledger_links=("payslip", "employment", "person"),
)
