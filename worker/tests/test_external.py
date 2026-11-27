"""The worker and modules developed outside Zäme (docs/MODULES-AUTHORS.md): a
module's jobs and schedules come from its descriptor; a job whose module is not installed (or
broken) waits in the queue instead of failing; a job of a switched-off module is dropped."""

import shutil
import sys
import time
from pathlib import Path

import pytest

from zaeme.cli import main as cli_main
from zaeme.config import Config
from zaeme.core import modules
from zaeme.core.repo import DataRepo
from zaeme.testing import entry_point, switch_on
from zaeme_worker import main
from zaeme_worker.main import run_once

sys.path.insert(0, str(Path(__file__).parents[2] / "backend" / "tests" / "fixtures"))

from zaeme_module_fixture import hooks as fixture_hooks  # noqa: E402
from zaeme_module_fixture import tasks as fixture_tasks  # noqa: E402

FIXTURE = entry_point("fixture", "zaeme_module_fixture:MODULE")


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setenv("ZAEME_CONFIG", str(tmp_path / "none.yaml"))
    monkeypatch.setenv("ZAEME_ENV_FILE", str(tmp_path / "none.env"))
    assert cli_main(["demo", str(tmp_path / "demo")]) == 0
    yield DataRepo(tmp_path / "demo")
    modules.activate(None, entry_points=())


def cfg_for(repo, allowed=("fixture",)):
    cfg = Config(data_dir=repo.path, modules={"external": list(allowed)})
    modules.activate(cfg, entry_points=[FIXTURE])
    return cfg


def test_a_modules_job_runs_and_its_schedule_follows_the_switch(demo):
    cfg = cfg_for(demo)
    assert "fixture-tick" not in main.schedules(cfg, modules.enabled(demo.settings), demo)
    switch_on(demo, "fixture")
    assert main.schedules(cfg, modules.enabled(demo.settings), demo)["fixture-tick"] == 60
    fixture_tasks.CALLS.clear()
    results = dict(run_once(demo, cfg))
    assert "tick" in results.values() and fixture_tasks.CALLS == [{}]


def test_a_job_of_a_missing_module_waits_in_the_queue(demo):
    cfg = cfg_for(demo, allowed=())          # installed but not allowed: the module is unknown here
    jid = demo.jobs.enqueue("fixture-tick", {"n": 1})
    results = dict(run_once(demo, cfg))
    assert results[jid].startswith("deferred")
    (job,) = [j for j in demo.jobs.pending() if j.id == jid]
    assert job.attempts == 0 and job.not_before > time.time() + 3000 and not demo.jobs.failed()
    assert jid not in dict(run_once(demo, cfg))         # not claimed again at once, in a loop
    cfg = cfg_for(demo)                                  # back again (and switched on): it runs
    switch_on(demo, "fixture")
    fixture_tasks.CALLS.clear()
    assert dict(run_once(demo, cfg, now=time.time() + 4000))[jid] == "tick"


def test_a_job_of_a_broken_module_waits_too(demo):
    cfg = cfg_for(demo)
    switch_on(demo, "fixture")
    modules.mark_broken("fixture", "kaputt", "Test")      # e.g. its router no longer imports
    jid = demo.jobs.enqueue("fixture-tick")
    assert dict(run_once(demo, cfg))[jid].startswith("deferred")
    assert not demo.jobs.failed() and [j for j in demo.jobs.pending() if j.id == jid]


def test_a_job_of_a_switched_off_module_is_dropped(demo):
    cfg = cfg_for(demo)
    jid = demo.jobs.enqueue("fixture-tick")
    assert dict(run_once(demo, cfg))[jid] == "dropped: module fixture is off"


def test_housekeeping_runs_each_enabled_modules_hook(demo):
    from zaeme_worker.tasks import housekeeping

    cfg = cfg_for(demo)
    fixture_hooks.STATE["housekeeping"] = 0
    housekeeping(demo, {}, cfg)
    assert fixture_hooks.STATE["housekeeping"] == 0             # off
    switch_on(demo, "fixture")
    assert "fixture: aufgeräumt" in housekeeping(demo, {}, cfg)
    assert fixture_hooks.STATE["housekeeping"] == 1


def test_the_worker_loads_the_allowed_modules(demo, monkeypatch):
    monkeypatch.setattr(modules, "installed", lambda: [FIXTURE])
    monkeypatch.setenv("ZAEME_MODULES__EXTERNAL", "fixture")
    assert main.main([str(demo.path), "--once"]) == 0
    assert "fixture" in modules.MODULES
    shutil.rmtree(demo.local / "jobs", ignore_errors=True)
