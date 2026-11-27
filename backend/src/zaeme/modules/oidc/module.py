"""The descriptor of the module oidc (``core/modules.py``): metadata and import strings only."""

from ...core.descriptor import Module
from ...core.i18n import N_


MODULE = Module(
    "oidc", N_("Anmeldung mit OpenID Connect"),
    N_("Mitglieder melden sich mit dem Konto eines Anmeldediensts an (Keycloak, Authentik, Nextcloud, Microsoft, "
       "Google oder dem des Hosting-Diensts), das mit ihrem Login verknüpft ist. Zäme legt dabei keine Logins an; "
       "Rollen und Zwei-Faktor-Anmeldung bleiben in Zäme."),
    routers=("zaeme.modules.oidc.api:router",),
    hooks="zaeme.modules.oidc.hooks",
)
