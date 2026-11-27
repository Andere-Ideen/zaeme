"""Core hooks of the address books module (``core/modules.py``, ``Module.hooks``)."""

from __future__ import annotations

from ...core import provider


def after_write(repo, config) -> None:
    """After each commit the provider gets the new state soon (only with a provider configured;
    ``core/provider.py`` skips it when nothing it cares about changed)."""
    provider.request(repo, config)
