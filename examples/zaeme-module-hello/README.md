# zaeme-module-hello

The smallest [Zäme](../../README.md) module that touches every part of the module interface: the
board writes a greeting, members see it on the start page and can say they have read it. Use it
as the starting point for your own module; the guide is [docs/MODULES-AUTHORS.md](../../docs/MODULES-AUTHORS.md).

* `src/zaeme_hello/__init__.py`: the descriptor (`MODULE`), strings only
* `api.py`: routes under `/api/hello` · `core.py`: settings model and the record file `hello/read.yaml`
* `hooks.py`: the member's data in the export (Art. 25 DSG) and on deletion · `tasks.py`: a daily job
* `locale/`: API texts · `frontend/`: the pages, menu entry, dashboard and help cards (TypeScript, Solid 2)
* `tests/`: pytest with `zaeme.testing`; `frontend/tests/`: vitest with `zaeme/testing`

Licence: AGPL-3.0-or-later, like Zäme (a module runs in Zäme's process). `REUSE.toml` and
`LICENSES/` record copyright and licence for every file ([REUSE 3.3](https://reuse.software/spec-3.3/));
add your name there when you start your own module from this one.

## Try it in a Zäme checkout

```bash
.venv/bin/pip install -e examples/zaeme-module-hello      # next to Zäme (the entry point registers it)
(cd examples/zaeme-module-hello && ../../.venv/bin/pytest)
.venv/bin/python -m zaeme.core.i18n --module zaeme_hello   # API translations complete?
.venv/bin/zaeme modules frontend frontend --link           # the frontend into frontend/src/modules/external/hello
(cd frontend && npm run typecheck && npm test && npm run i18n)
ZAEME_MODULES__EXTERNAL=hello .venv/bin/zaeme serve /tmp/demo   # allowed: the board can switch it on
```

`scripts/api-types.sh --module hello` regenerates `frontend/api-types.ts` after a response model changed.
