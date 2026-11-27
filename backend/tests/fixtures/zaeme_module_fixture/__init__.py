"""A module developed outside Zäme, for Zäme's own tests (``tests/test_external_modules.py``): it
touches every part of the descriptor. Loaded through injected entry points, never installed."""

from zaeme.module_api import Module, N_, Permission

MODULE = Module(
    key="fixture",
    api=(1, 0),
    label=N_("Testmodul"),
    description=N_("Ein Modul für die Tests."),
    source_url="https://example.org/zaeme-module-fixture",
    requires=("invoices",),
    permissions={"fixture.manage": Permission(roles=("board", "admin"), label=N_("Testmodul verwalten"))},
    routers=("zaeme_module_fixture.api:router",),
    public=("/api/fixture/public",),
    jobs={"fixture-tick": "zaeme_module_fixture.tasks:tick"},
    schedules={"fixture-tick": "zaeme_module_fixture.tasks:every"},
    settings="zaeme_module_fixture.core:Settings",
    instance_config="zaeme_module_fixture.core:InstanceConfig",
    locale="zaeme_module_fixture:locale",
    hooks="zaeme_module_fixture.hooks",
    records=("fixture/*",),
    ledger_links=("fixture",),
    member_fields_used=("iban",),
)
