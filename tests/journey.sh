#!/usr/bin/env bash
set -eu
tmp="$(mktemp -d)"
export MEMORY_DB="$tmp/ui.db" MEMORY_KEY="$(openssl rand -hex 32)" COOKIE_SECURE=no ALLOW_DEMO=yes MEMORY_MODE=offline
python -m app.admin migrate
python -m app.admin seed
python -m uvicorn app.api:app --port 4173 --no-access-log >"$tmp/uvicorn.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for n in {1..40}; do
  if curl -sSf http://127.0.0.1:4173/readyz 2>/dev/null; then break; fi
  sleep .25
done
kill -0 "$server"
python tests/browser.py --disposable-url http://127.0.0.1:4173 "$@"
