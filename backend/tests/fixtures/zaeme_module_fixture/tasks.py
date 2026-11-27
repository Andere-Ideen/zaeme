"""Worker job of the fixture module."""

CALLS = []


def tick(repo, payload, cfg=None) -> str:
    CALLS.append(payload)
    return "tick"


def every(cfg, repo=None) -> float:
    return 60
