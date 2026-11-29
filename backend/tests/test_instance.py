"""Configuration and the contract with a hosting / meta service (health, provisioning)."""

import subprocess

from zaeme.cli import main as cli_main
from zaeme.config import load_config
from zaeme.core.repo import DataRepo

from conftest import Client, make_app


def test_config_priority(tmp_path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text("data_dir: /from-yaml\nport: 9000\nsmtp:\n  host: yaml-host\n  port: 25\n")
    env = tmp_path / ".env"
    env.write_text("ZAEME_PORT=9100\nZAEME_SMTP__USER=dotenv\n")
    monkeypatch.setenv("ZAEME_CONFIG", str(cfg))
    monkeypatch.setenv("ZAEME_ENV_FILE", str(env))
    monkeypatch.setenv("ZAEME_SMTP__HOST", "env-host")
    c = load_config()
    assert str(c.data_dir) == "/from-yaml" and c.port == 9100
    assert (c.smtp.host, c.smtp.port, c.smtp.user) == ("env-host", 25, "dotenv")
    assert load_config(port=1, host=None).port == 1


def test_healthz_and_instance_info(client_for):
    c = client_for()
    assert c.get("/healthz").json()["status"] == "ok"
    info = c.get("/api/instance").json()
    assert info["provisioned"] and info["name"] == "Musikverein Zäme" and "fr" in info["languages"]
    # AGPL §13: without ZAEME_SOURCE_URL, Help links Zäme's own source at the version that runs
    assert info["source_url"] == f"https://gitlab.com/andere-ideen/zaeme/-/tree/v{info['version']}"


def test_unprovisioned_instance_is_provisioned_once(tmp_path):
    data = tmp_path / "verein"
    c = Client(make_app(data, provision_token="tok-123", base_url="https://verein.example.ch"))
    assert c.get("/healthz").json()["provisioned"] is False
    assert c.get("/api/session").status_code == 503
    body = {"name": "Turnverein Test", "language": "fr", "first_name": "Ida", "last_name": "Admin",
            "email": "ida@example.ch", "username": "ida"}
    assert c.c.post("/api/instance/provision", json=body).status_code == 401
    assert c.c.post("/api/instance/provision", json=body, headers={"Authorization": "Bearer nope"}).status_code == 401
    r = c.c.post("/api/instance/provision", json=body, headers={"Authorization": "Bearer tok-123"})
    assert r.status_code == 201, r.text
    link = r.json()["invite_link"]
    assert link.startswith("https://verein.example.ch/invite/")
    assert c.c.post("/api/instance/provision", json=body, headers={"Authorization": "Bearer tok-123"}).status_code == 409
    repo = DataRepo(data)
    assert repo.settings["name"] == "Turnverein Test" and repo.settings["language"] == "fr"
    assert c.get("/api/instance").json()["provisioned"]
    token = link.rsplit("/", 1)[-1]
    assert c.get(f"/api/auth/invite/{token}").json() == {"username": "ida", "linked": False, "provider": "", "password_login": True}


def test_provisioning_is_off_without_token(tmp_path):
    c = Client(make_app(tmp_path / "x"))
    assert c.c.post("/api/instance/provision", json={}).status_code == 404


def test_init_if_empty_uses_seed_env(tmp_path, monkeypatch, capsys):
    data = tmp_path / "seeded"
    assert cli_main(["init", str(data), "--if-empty"]) == 0  # no seed: waits for provisioning
    assert not DataRepo.is_data_dir(data)
    monkeypatch.setenv("ZAEME_SEED__NAME", "Chor Seed")
    monkeypatch.setenv("ZAEME_SEED__FIRST_NAME", "Sara")
    monkeypatch.setenv("ZAEME_SEED__LAST_NAME", "Seed")
    monkeypatch.setenv("ZAEME_BASE_URL", "https://chor.example.ch")
    assert cli_main(["init", str(data), "--if-empty"]) == 0
    assert "https://chor.example.ch/invite/" in capsys.readouterr().out
    assert DataRepo(data).settings["name"] == "Chor Seed"
    assert cli_main(["init", str(data), "--if-empty"]) == 0  # second start: nothing happens


def test_legacy_zaeme_json_is_migrated_on_next_save(demo):
    import json

    settings = demo.settings
    (demo.path / "settings.yaml").unlink()
    (demo.path / "zaeme.json").write_text(json.dumps(settings))
    with demo.write("alt"):
        pass
    repo = DataRepo(demo.path)
    assert repo.settings["name"] == settings["name"]
    cfg = repo.settings
    cfg["city"] = "Thun"
    with repo.write("Einstellungen"):
        repo.save_settings(cfg)
    assert (demo.path / "settings.yaml").exists() and not (demo.path / "zaeme.json").exists()
    assert repo.settings["city"] == "Thun"
    out = subprocess.run(["git", "show", "--stat", "--format=", "HEAD"], cwd=demo.path, capture_output=True, text=True)
    assert "settings.yaml" in out.stdout and "zaeme.json" in out.stdout
