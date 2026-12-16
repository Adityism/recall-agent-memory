#!/usr/bin/env bash
set -eu
export VERIFIER_KEY="$(openssl rand -hex 32)"
python -m uvicorn verifier.server:app --host 127.0.0.1 --port 4191 --no-access-log &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for n in {1..30}; do
 if curl -fsS http://127.0.0.1:4191/.well-known/agent-card.json >/dev/null 2>&1; then break; fi
 sleep .25
done
kill -0 "$pid"
python -m verifier.compare
