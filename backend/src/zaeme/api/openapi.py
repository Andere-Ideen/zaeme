"""The OpenAPI schema of the API, without a server and without association data.

``python -m zaeme.api.openapi`` prints it; ``scripts/api-types.sh`` turns it into
``frontend/src/api-types.ts``. The request and response models are in ``schemas.py`` and next to the routes.
That schema has the built-in modules only (``create_app(external=False)``), so it doesn't depend on
what is installed. ``--module <key>`` prints one module's routes instead (with the shared models
they use), for that module's own ``api-types.ts`` (``scripts/api-types.sh --module <key>``); the
module is loaded even if the instance configuration doesn't allow it (a developer tool).
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from fastapi.openapi.utils import get_openapi

from ..config import Config
from ..core import modules
from .app import create_app


def schema(module: str | None = None, entry_points=None) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        # an empty (not provisioned) instance: the routes are the same, nothing is read or written
        cfg = Config(data_dir=Path(tmp) / "data", secret_key="openapi-schema", provision_token="",
                     modules={"external": [module] if module else []})
        app = create_app(cfg, external=module is not None, entry_points=entry_points)
        if module is None:
            out = app.openapi()
        else:
            m = modules.MODULES.get(module)
            if m is None or m.broken:
                raise SystemExit(f"Modul {module}: {'nicht installiert' if m is None else m.detail or m.broken}")
            routes = [r for spec in m.routers for r in modules.resolve(spec).routes]
            out = get_openapi(title=f"Zäme module {module}", version=m.version or "0", routes=routes)
    return {k: _untitled(v) if k in ("paths", "components") else v for k, v in out.items()}


def _untitled(node):
    """Drop the generated ``title``s ("Member Id" for ``member_id``): noise in the TypeScript file.
    A property *called* title is a schema (a dict), not a string, and stays."""
    if isinstance(node, dict):
        return {k: _untitled(v) for k, v in node.items() if not (k == "title" and isinstance(v, str))}
    if isinstance(node, list):
        return [_untitled(v) for v in node]
    return node


def main() -> None:
    args = sys.argv[1:]
    module = args[1] if args[:1] == ["--module"] and len(args) == 2 else None
    json.dump(schema(module), sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
