"""The descriptor of the module mail (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module, Permission


def smtp_configured(config) -> bool:
    from .core import enabled
    return enabled(getattr(config, "smtp", None))


MODULE = Module(
    "mail", N_("E-Mail"),
    N_("Rechnungen, Mahnungen, Einladungen, Gruppennachrichten und Rundschreiben per E-Mail versenden."),
    permissions={"mail.send": Permission(("board", "admin"), N_("Rundschreiben per E-Mail senden"))},
    jobs={"mail": "zaeme.modules.mail.tasks:send_mail",
          "password-reset": "zaeme.modules.mail.tasks:password_reset",
          "mail-log": "zaeme.modules.mail.tasks:mail_log"},
    run_when_off=("mail-log",),      # a delivery that happened is recorded in the event log in any case
    available=smtp_configured,
    unavailable_reason=N_("Auf diesem Server ist kein E-Mail-Versand (SMTP) eingerichtet."),
    routers=("zaeme.modules.mail.api:router",),
)
