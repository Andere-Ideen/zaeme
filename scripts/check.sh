#!/bin/sh
# Every check that must pass before a commit (see CONTRIBUTING.md). Run it by hand, or let git run it
# before each push with:  git config core.hooksPath .githooks
# GitLab CI runs it too (.gitlab-ci.yml, job "check": merge requests, pushes to the default branch and main).
# The Docker setup has its own end-to-end check, scripts/smoke.sh (needs Docker, not in the sandbox).
#
#   scripts/check.sh           everything
#   scripts/check.sh --quick   without the slow backend API tests (for quick iterations)
set -eu
cd "$(dirname "$0")/.."
ROOT=$(pwd)
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || { echo "No .venv: python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev,docs]' -e worker" >&2; exit 1; }

step() { printf '\n== %s\n' "$1"; }
fail() { printf '\nFAILED: %s\n' "$1" >&2; exit 1; }

step "backend tests"
if [ "${1:-}" = "--quick" ]; then
  (cd backend && "$PY" -m pytest -q -x -n auto --ignore=tests/test_api.py --ignore=tests/test_regressions.py) || fail "backend tests"
else
  (cd backend && "$PY" -m pytest -q -x -n auto) || fail "backend tests"
fi
step "worker tests"
(cd worker && "$PY" -m pytest -q -x) || fail "worker tests"
step "API translations"
out=$("$PY" -m zaeme.core.i18n) || { echo "$out"; fail "API translations"; }
[ -z "$out" ] || { echo "$out"; fail "API translations"; }
step "example module (examples/zaeme-module-hello: its tests and translations)"
(cd examples/zaeme-module-hello && "$PY" -m pytest -q -x -p no:cacheprovider) || fail "example module tests"
out=$(PYTHONPATH=examples/zaeme-module-hello/src "$PY" -m zaeme.core.i18n --module zaeme_hello) \
  || { echo "$out"; fail "example module translations"; }
[ -z "$out" ] || { echo "$out"; fail "example module translations"; }
step "Docker pins (docker/constraints.txt matches the .venv; scripts/smoke.sh parses)"
"$PY" scripts/pin-python.py --check || fail "Docker pins: run .venv/bin/python scripts/pin-python.py"
sh -n scripts/smoke.sh || fail "scripts/smoke.sh"
step "frontend"
cd frontend
[ -d node_modules ] || npm ci --no-audit --no-fund
step "API types (frontend/src/api-types.ts matches the backend's request and response models)"
"$ROOT/scripts/api-types.sh" --check || fail "API types: run scripts/api-types.sh and commit frontend/src/api-types.ts"
npm run --silent typecheck || fail "typecheck"
npm run --silent test || fail "frontend tests"
npm run --silent i18n || fail "frontend translations"
node scripts/check-i18n.mjs --module ../examples/zaeme-module-hello/src/zaeme_hello/frontend || fail "example module UI translations"
npm run --silent build >/dev/null || fail "frontend build"
printf '\nAll checks passed.\n'
