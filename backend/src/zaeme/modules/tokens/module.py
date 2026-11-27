"""The descriptor of the module tokens (``core/modules.py``): metadata and import strings only."""

from ...core.i18n import N_
from ...core.descriptor import Module, Permission


MODULE = Module(
    "tokens", N_("API-Tokens"),
    N_("Andere Programme (Tabelle, Skript, Website) lesen Mitglieder- oder Buchhaltungsdaten mit einem Token: nur lesen, mit Ablaufdatum, jederzeit widerrufbar."),
    permissions={"tokens.manage": Permission(("board", "treasurer", "admin"), N_("API-Tokens für andere Programme erstellen (nur lesen)"))},
    routers=("zaeme.modules.tokens.api:router",),
    hooks="zaeme.modules.tokens.hooks",
)
