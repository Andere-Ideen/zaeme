"""Worker job ``hello-tick``: once a day, how many have read the greeting (worker output is German)."""

from __future__ import annotations

from . import core


def tick(repo, payload, cfg=None) -> str:
    return f"{len(core.marks(repo))} haben den Gruss gelesen"


def every(cfg, repo=None) -> float:
    return 24 * 3600
