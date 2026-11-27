#!/bin/sh
# Smoke test of the Docker setup: build the three images, start them as their own compose project
# on a free port with a throw-away association, wait until backend and worker report healthy, then
# check the app, /healthz and the API through Caddy. Removes the project and its volumes afterwards
# (an installation started with plain `docker compose up` is not touched).
#
#   scripts/smoke.sh            build, start, check, remove
#   scripts/smoke.sh --keep     leave it running (stop with: docker compose -p zaeme-smoke down -v)
#   ZAEME_SMOKE_PORT=18080      the port to use (default 18080)
#   ZAEME_SMOKE_HOST=127.0.0.1  where that port is reached (CI with docker:dind: the host "docker")
#
# Needs Docker with Compose v2.17 or newer (`--wait`) and curl. It can't run in a sandbox
# without Docker: run it from a terminal. GitLab CI runs it as the job "smoke"
# (.gitlab-ci.yml: by hand or on a schedule).
set -eu
cd "$(dirname "$0")/.."
PORT=${ZAEME_SMOKE_PORT:-18080}
PROJECT=zaeme-smoke
KEEP=no
[ "${1:-}" = "--keep" ] && KEEP=yes
BASE="http://${ZAEME_SMOKE_HOST:-127.0.0.1}:$PORT"

TMP=$(mktemp -d)
# Only the variables compose.yaml interpolates; a local .env (domain, port) is not used for those.
cat >"$TMP/smoke.env" <<EOF
ZAEME_DOMAIN=
ZAEME_HTTP_PORT=$PORT
ZAEME_TRUSTED_PROXIES=
EOF
# The containers still read a local .env (env_file): these override it, so the smoke test never
# sends e-mail, needs no secrets and sets up its own association.
cat >"$TMP/smoke.override.yaml" <<EOF
x-smoke: &smoke
  ZAEME_BASE_URL: "$BASE"
  ZAEME_SMTP__HOST: ""
  ZAEME_PROVISION_TOKEN: ""
  ZAEME_SEED__NAME: "Smoke-Test-Verein"
  ZAEME_SEED__LANGUAGE: "de"
  ZAEME_SEED__FIRST_NAME: "Anna"
  ZAEME_SEED__LAST_NAME: "Test"
  ZAEME_SEED__EMAIL: "anna@example.ch"
  ZAEME_SEED__USERNAME: "admin"
services:
  backend:
    environment: *smoke
  worker:
    environment: *smoke
EOF
dc() { docker compose -p "$PROJECT" --env-file "$TMP/smoke.env" -f compose.yaml -f "$TMP/smoke.override.yaml" "$@"; }

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then
    echo "--- logs" >&2
    dc logs --no-color --tail 50 >&2 || true
  fi
  if [ "$KEEP" = no ] || [ "$status" -ne 0 ]; then
    dc down -v --remove-orphans >/dev/null 2>&1 || true
  fi
  rm -rf "$TMP"
  exit "$status"
}
trap cleanup EXIT INT TERM

fail() { echo "FAILED: $1" >&2; exit 1; }
# fetch PATH into $TMP/body, headers into $TMP/head; fails on HTTP errors
get() { curl -fsS --max-time 10 -D "$TMP/head" -o "$TMP/body" "$BASE$1" || fail "GET $1"; }

echo "== build and start ($PROJECT on port $PORT)"
dc up -d --build --wait --wait-timeout 180 || fail "the containers didn't become healthy"

echo "== checks"
# Caddy has no healthcheck: give it a few seconds to listen after its container started
i=0
until curl -fsS --max-time 5 -o /dev/null "$BASE/healthz" 2>/dev/null; do
  i=$((i + 1))
  [ "$i" -lt 15 ] || fail "Caddy doesn't answer on $BASE"
  sleep 1
done
get /healthz
grep -q '"status":"ok"' "$TMP/body" || fail "/healthz: $(cat "$TMP/body")"
grep -q '"provisioned":true' "$TMP/body" || fail "/healthz: the association wasn't set up: $(cat "$TMP/body")"
get /api/instance
grep -q 'Smoke-Test-Verein' "$TMP/body" || fail "/api/instance: $(cat "$TMP/body")"
get /api/session
grep -q '"csrf"' "$TMP/body" || fail "/api/session: $(cat "$TMP/body")"
get /
grep -qi '<div id="app"' "$TMP/body" || fail "/ doesn't serve the app"
grep -qi '^content-security-policy:' "$TMP/head" || fail "/ has no Content-Security-Policy"
! grep -qi '^strict-transport-security:' "$TMP/head" || fail "HSTS over plain HTTP"
get /members   # a route of the SPA: index.html, not 404
grep -qi '<div id="app"' "$TMP/body" || fail "/members doesn't serve the app"
dc exec -T worker zaeme-worker --health || fail "worker --health"

echo
echo "Smoke test passed."
[ "$KEEP" = yes ] && echo "Still running on $BASE (stop: docker compose -p $PROJECT down -v)"
exit 0
