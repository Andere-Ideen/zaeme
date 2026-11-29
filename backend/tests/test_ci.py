"""The GitLab CI file (.gitlab-ci.yml): it can't run here, so check its structure and its pins."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def ci() -> dict:
    return yaml.safe_load((ROOT / ".gitlab-ci.yml").read_text())


def from_lines(dockerfile: str) -> list[str]:
    return re.findall(r"^FROM (\S+)", (ROOT / "docker" / dockerfile).read_text(), re.M)


def from_line(dockerfile: str) -> str:
    return from_lines(dockerfile)[0]


def test_jobs_and_stages():
    d = ci()
    assert d["stages"] == ["check", "smoke", "deploy"]
    for name in ("check", "smoke"):
        job = d[name]
        assert job["stage"] in d["stages"]
        assert re.fullmatch(r"[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}", job["image"]), job["image"]
        assert all(isinstance(line, str) for line in job["before_script"] + job["script"])
    assert d["check"]["script"] == ["scripts/check.sh"]
    assert d["smoke"]["script"] == ["scripts/smoke.sh"]
    for script in ("check.sh", "smoke.sh"):
        assert (ROOT / "scripts" / script).stat().st_mode & 0o111


def test_same_python_and_node_as_the_images():
    d = ci()
    assert d["check"]["image"] == from_line("backend.Dockerfile") == from_line("worker.Dockerfile")
    # the frontend image: a Python stage (the external modules' sources, same image), then Node
    python, node_image = [f for f in from_lines("frontend.Dockerfile") if not f.startswith("caddy:")]
    assert python == from_line("backend.Dockerfile")
    node = re.match(r"node:(\d+\.\d+\.\d+)-", node_image).group(1)
    assert d["check"]["variables"]["NODE_VERSION"] == node
    assert re.fullmatch(r"[0-9a-f]{64}", d["check"]["variables"]["NODE_SHA256"])
    assert any("sha256sum -c" in line for line in d["check"]["before_script"])
    # the pin check in scripts/check.sh compares the .venv with docker/constraints.txt
    assert any("-c docker/constraints.txt" in line for line in d["check"]["before_script"])


def test_when_it_runs():
    d = ci()
    rules = " ".join(r["if"] for r in d["workflow"]["rules"])
    for source in ("merge_request_event", "push", "schedule"):
        assert source in rules
    assert '$CI_DEFAULT_BRANCH' in rules and '"main"' in rules
    smoke = d["smoke"]
    assert smoke["services"][0]["name"].startswith("docker:") and "-dind@sha256:" in smoke["services"][0]["name"]
    assert smoke["services"][0]["alias"] == "docker" and smoke["variables"]["ZAEME_SMOKE_HOST"] == "docker"
    # by hand from a merge request or a push, without blocking the pipeline; on its own on a schedule
    assert {"when": "manual", "allow_failure": True} in smoke["rules"]
    assert any("schedule" in r.get("if", "") for r in smoke["rules"])


def test_pages_job():
    """The website: GitLab publishes the folder public/ of the job named pages."""
    job = ci()["pages"]
    assert job["stage"] == "deploy" and job["image"] == ci()["check"]["image"]
    assert job["needs"] == [] and job["artifacts"]["paths"] == ["public"]
    assert job["script"][-1] == "python site/build.py public"
    assert "$CI_DEFAULT_BRANCH" in job["rules"][0]["if"]
    # exact pins; PyYAML the same as in the images
    pins = dict(line.split("==") for line in (ROOT / "site" / "requirements.txt").read_text().splitlines()
                if line and not line.startswith("#"))
    assert set(pins) == {"markdown", "pyyaml"}
    constraints = (ROOT / "docker" / "constraints.txt").read_text()
    assert f"pyyaml=={pins['pyyaml']}" in constraints


def test_one_version_everywhere():
    """The API, the worker and the SPA are released together under one version, which Help shows and
    the source link names (the tag v<version>); a release without its CHANGELOG section is refused."""
    import json

    from zaeme import __version__
    version = re.search(r'^version = "(.+)"', (ROOT / "backend" / "pyproject.toml").read_text(), re.M).group(1)
    assert __version__ == version
    assert re.search(rf'^version = "{re.escape(version)}"$', (ROOT / "worker" / "pyproject.toml").read_text(), re.M)
    assert json.loads((ROOT / "frontend" / "package.json").read_text())["version"] == version
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text())
    assert lock["version"] == lock["packages"][""]["version"] == version
    assert re.search(rf"^## {re.escape(version)}( |$)", (ROOT / "CHANGELOG.md").read_text(), re.M)


def test_the_check_job_can_read_pdfs():
    """scripts/check.sh may check the PDFs in docs/ with pdftotext: the check job installs
    poppler-utils, like every job that runs publish/build.py."""
    d = ci()
    def installs(job):
        return any("apt-get install" in line and "poppler-utils" in line for line in job.get("before_script", []))
    assert installs(d["check"])
    for name, job in d.items():
        if isinstance(job, dict) and any("publish/" in line for line in job.get("script", [])):
            assert installs(job), name


def test_the_check_job_can_run_the_licence_check():
    """scripts/check.sh runs reuse, which tells text from binary files with libmagic."""
    assert any("apt-get install" in line and "libmagic1" in line for line in ci()["check"]["before_script"])
    assert "reuse --root" in (ROOT / "scripts" / "check.sh").read_text()
