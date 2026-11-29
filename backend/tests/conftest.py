"""Zäme's own test fixtures: the shared ones come from the test kit ``zaeme.testing`` (also used
by modules developed outside Zäme); the demo here starts without groups and events."""

import os
import shutil

import pytest

# The tests run with no git configuration of this computer, as on a CI runner: no global identity,
# no signing, no hooks from ~/.gitconfig. A test that commits by hand passes its own identity.
os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
# nor settings the shell hands down (git -c … in GIT_CONFIG_PARAMETERS, e.g. safe.bareRepository)
for name in ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT"):
    os.environ.pop(name, None)

from zaeme.cli import main as cli_main
from zaeme.core.repo import DataRepo
from zaeme.testing import *  # noqa: F401,F403 - fixtures (client_for, demo …) and helpers (Client, make_app, PW)
from zaeme.testing import PW, Client, make_app  # noqa: F401 - imported by the test files from conftest


@pytest.fixture(scope="session")
def demo_template(tmp_path_factory):
    """The demo association, built once per test process (``zaeme demo`` takes about a second);
    every test gets its own copy of it, git repository included."""
    path = tmp_path_factory.mktemp("template") / "demo"
    assert cli_main(["demo", str(path)]) == 0
    repo = DataRepo(path)
    with repo.write("Demo-Gruppe entfernt"):   # the group and event tests start without groups and events
        shutil.rmtree(path / "groups")
        shutil.rmtree(path / "events")
    return path


def run_reset_jobs(repo) -> list[str]:
    """Run the waiting "forgot password" jobs (oldest first) as the worker does (``mail/tasks.py``)."""
    from zaeme.modules.mail import tasks
    out = []
    for job in sorted(repo.jobs.pending(include_running=False), key=lambda j: j.id):
        if job.kind == tasks.RESET_JOB:
            out.append(tasks.password_reset(repo, job.payload))
            (repo.jobs.queue / f"{job.id}.json").unlink()
    return out
