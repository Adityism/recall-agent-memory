#!/usr/bin/env bash
# Always use a fresh project and fresh key. Never touch the user's running stack.
set -eu
export COMPOSE_PROJECT_NAME="recall-ci-$(openssl rand -hex 6)"
export PORT="${TEST_PORT:-3194}" MEMORY_KEY="$(openssl rand -hex 32)" COOKIE_SECURE=no MEMORY_MODE=offline
export TEST_URL="http://127.0.0.1:$PORT"
work="$(mktemp -d)"
trap 'docker compose down --volumes' EXIT
docker compose run --rm app python -m app.admin migrate
docker compose run --rm -e ALLOW_DEMO=yes -e MEMORY_KEY app python -m app.admin seed
if docker compose run --rm -e ALLOW_DEMO=yes -e MEMORY_KEY app python -m app.admin seed; then
  echo 'Seed unexpectedly ran twice'; exit 1
fi
docker compose up -d --no-build --wait
python tests/restart.py before "$work/paused"
docker compose restart app
docker compose up -d --no-build --wait
python tests/restart.py after "$work/paused"
docker compose exec -T app python -m app.admin backup --output /data/copy.db
docker compose cp app:/data/copy.db "$work/copy.db"
python - "$work/copy.db" <<'PY'
import sys
from app.storage import connect
db=connect(sys.argv[1])
assert db.execute('PRAGMA integrity_check').fetchone()['integrity_check']=='ok'
assert db.execute("SELECT style FROM preferences WHERE status='deleted'").fetchone()['style'] is None
assert db.execute("SELECT 1 FROM preferences WHERE status='active' AND scope='global'").fetchone() is None
print("Portable backup verified")
PY
