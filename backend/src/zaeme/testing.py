"""Test kit for Zäme and for modules developed outside it (``docs/MODULES-AUTHORS.md``).

In a module's ``tests/conftest.py``::

    import pytest
    from zaeme.testing import *            # noqa: F401,F403 - the fixtures below
    from zaeme.testing import entry_point

    @pytest.fixture
    def external_modules():
        return [entry_point("hello", "zaeme_hello:MODULE")]

Then ``client_for("anna")`` is the demo association's API, logged in as anna (board and admin),
with the module loaded (still switched off: ``switch_on(demo, "hello")``). Responses are checked
strictly (``schemas.STRICT``): a key the handler returns but the model doesn't declare fails.
The demo logins are anna (admin, board), beat (treasurer), carla (auditor), dario and erika
(members); the password is ``PW``.
"""

from __future__ import annotations

import os
import shutil
from importlib.metadata import EntryPoint

import pytest
from fastapi.testclient import TestClient

from .api import schemas
from .api.app import create_app
from .config import Config
from .core import modules
from .core.ledger import Ledger
from .core.repo import DataRepo

__all__ = ["PW", "Client", "make_app", "entry_point", "switch_on", "no_local_config", "repo", "ledger",
           "demo_template", "demo", "external_modules", "app", "client_for"]

PW = "demo-passwort-1"

# a key a handler returns but its response model does not declare fails the test (see api/schemas.py)
schemas.STRICT = True


def entry_point(name: str, value: str) -> EntryPoint:
    """An entry point of the group ``zaeme.modules``, without installing a package."""
    return EntryPoint(name, value, modules.GROUP)


def make_app(path, entry_points=None, **config):
    """The API on the data directory ``path``; ``entry_points`` are loaded as allowed external modules."""
    if entry_points:
        config.setdefault("modules", {"external": [ep.name for ep in entry_points]})
    return create_app(Config(data_dir=path, **config), entry_points=list(entry_points or ()))


def switch_on(repo: DataRepo, *keys: str) -> None:
    """Switch modules on in ``settings.yaml`` (as the board does on the *Module* page)."""
    with repo.write(f"Module eingeschaltet: {', '.join(keys)}"):
        chosen = modules.chosen(repo.settings)
        repo.save_settings({**repo.settings, "modules": {
            **(repo.settings.get("modules") or {}), **{k: k in chosen for k in modules.MODULES}, **dict.fromkeys(keys, True)}})


class Client:
    """API client like the SPA: keeps the session cookie and sends the CSRF header on writes."""

    def __init__(self, app):
        self.c = TestClient(app, base_url="http://localhost")   # on this computer: links from the Host header
        self.csrf = None

    def session(self, **kw):
        r = self.c.get("/api/session", **kw)
        self.csrf = r.json()["csrf"]
        return r

    def _headers(self, csrf: bool, headers=None):
        h = dict(headers or {})
        if csrf:
            if not self.csrf:
                self.session()
            h["X-CSRF-Token"] = self.csrf
        return h

    def get(self, url, **kw):
        return self.c.get(url, **kw)

    def post(self, url, json=None, data=None, files=None, csrf=True, headers=None):
        return self.c.post(url, json=json, data=data, files=files, headers=self._headers(csrf, headers))

    def put(self, url, json=None, csrf=True, headers=None):
        return self.c.put(url, json=json, headers=self._headers(csrf, headers))

    def delete(self, url, csrf=True):
        return self.c.delete(url, headers=self._headers(csrf))

    def login(self, username, password=PW):
        r = self.post("/api/auth/login", {"username": username, "password": password})
        if r.status_code == 200:
            self.csrf = r.json()["csrf"]  # a new session (and CSRF token) starts after login
        return r


@pytest.fixture(autouse=True)
def no_local_config(monkeypatch, tmp_path):
    """Tests never read a config.yaml or .env of the developer's machine; every test starts with
    the built-in modules only (an app built by a test loads what it allows)."""
    monkeypatch.setenv("ZAEME_CONFIG", str(tmp_path / "no-config.yaml"))
    monkeypatch.setenv("ZAEME_ENV_FILE", str(tmp_path / "no.env"))
    for key in [k for k in os.environ if k.startswith("ZAEME_") and k not in ("ZAEME_CONFIG", "ZAEME_ENV_FILE")]:
        monkeypatch.delenv(key)
    yield
    if any(m.external for m in modules.MODULES.values()):
        modules.activate(None, entry_points=())


@pytest.fixture
def repo(tmp_path):
    return DataRepo.create(tmp_path / "data", {"name": "Testverein"})


@pytest.fixture
def ledger(repo):
    return Ledger(repo)


@pytest.fixture(scope="session")
def demo_template(tmp_path_factory):
    """The demo association (``zaeme demo``), built once per test process."""
    from .cli import main as cli_main

    path = tmp_path_factory.mktemp("template") / "demo"
    assert cli_main(["demo", str(path)]) == 0
    return path


@pytest.fixture
def demo(tmp_path, demo_template):
    """A copy of the demo association for this test, git repository included."""
    path = tmp_path / "demo"
    shutil.copytree(demo_template, path, symlinks=True)
    return DataRepo(path)


@pytest.fixture
def external_modules():
    """The external modules the ``app`` loads (override it: ``[entry_point("hello", "zaeme_hello:MODULE")]``)."""
    return []


@pytest.fixture
def app(demo, external_modules):
    return make_app(demo.path, entry_points=external_modules)


@pytest.fixture
def client_for(app):
    def make(username=None):
        cl = Client(app)
        if username:
            r = cl.login(username)
            assert r.status_code == 200, r.text
        return cl
    return make
