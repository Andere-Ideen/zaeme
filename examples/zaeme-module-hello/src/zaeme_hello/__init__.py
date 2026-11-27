"""Example module for Zäme: the board writes a greeting, members see it on the start page and say
they have read it. The descriptor holds strings only: reading it imports nothing else."""

from zaeme.module_api import Module, N_, Permission

MODULE = Module(
    key="hello",
    api=(1, 0),                                    # written for module API 1.0
    label=N_("Gruss des Vorstands"),
    description=N_("Der Vorstand schreibt einen Gruss, die Mitglieder sehen ihn auf der Startseite."),
    source_url="https://example.org/zaeme-module-hello",
    permissions={"hello.manage": Permission(roles=("board", "admin"), label=N_("Gruss verwalten"))},
    routers=("zaeme_hello.api:router",),
    jobs={"hello-tick": "zaeme_hello.tasks:tick"},
    schedules={"hello-tick": "zaeme_hello.tasks:every"},
    settings="zaeme_hello.core:Settings",          # the namespace hello: in settings.yaml
    locale="zaeme_hello:locale",                   # API texts: locale/fr.json, it.json, en.json
    frontend="zaeme_hello:frontend",               # TypeScript sources copied into the SPA build
    hooks="zaeme_hello.hooks",                     # personal_data, forget_member
    records=("hello/*",),                          # hello/read.yaml
)
