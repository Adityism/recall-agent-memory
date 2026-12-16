# Deployment and recovery

## Single-host installation

Use a Linux host with Docker Engine and Compose v2, persistent local disk, a TLS reverse proxy and encrypted off-host backups. The image runs one non-root process, with read-only root, dropped capabilities and a writable named volume at /data. Keep a single application replica. Avoid network filesystems with SQLite WAL. The default endpoint is bound only to host loopback on port 3100.

```sh
cp .env.example .env
docker compose build
docker compose run --rm app python -m app.admin migrate
```

In a TLS-inspecting build environment only, supply the trusted CA bundle to BuildKit as an ephemeral secret instead of using the ordinary build command. This path builds the default Compose tag.

```sh
docker build --secret id=proxy_ca,src=/etc/ssl/certs/ca-certificates.crt -t recall:local .
```

Choose one of the following provisioning paths on a new volume. Save the key privately. Production has no default accounts or records. For a clean account use the first option.

```sh
export MEMORY_KEY="$(openssl rand -hex 32)"
docker compose run --rm -e MEMORY_KEY app python -m app.admin add --workspace Acme --user owner --name "Workspace owner"
```

For the fictional demo only, choose a separate Compose project and database. Repeat migration in that project before seeding. ALLOW_DEMO must be explicitly enabled in the one-off container. It is absent from the running service.

```sh
export MEMORY_KEY="$(openssl rand -hex 32)"
docker compose run --rm -e ALLOW_DEMO=yes -e MEMORY_KEY app python -m app.admin seed
```

For a loopback HTTP demo only, export COOKIE_SECURE=no before starting the container. Keep the default secure cookie behind HTTPS.

```sh
docker compose up -d --no-build --wait
curl -fsS http://127.0.0.1:3100/livez
curl -fsS http://127.0.0.1:3100/readyz
docker compose ps
```

Route HTTPS to 127.0.0.1:3100. Enforce TLS, request size limits, rate limits, a 30-second upstream timeout and restricted network access at the proxy. Disable body, query, cookie and authorization logging there. The app uses same-origin HTTP-only SameSite=Strict cookies or an Authorization bearer header. Write requests using cookies require X-Recall set to 1. Keep .env and the database private. Rotate a credential by replacing add with rotate and supplying a new random MEMORY_KEY, the existing workspace and the existing user. Key rotation invalidates old authentication and changes the account revision. The application logs route templates, status and timing. An eight-hour browser cookie is a copy of a long-lived random key. Logout clears the cookie. Rotate to invalidate all copies.

The source registry is an administrator-controlled input. For a non-demo workspace use app.evidence.ingest with a validated app.domain.Policy and a trusted workspace identifier. Only assign signed authority and supersession after checking upstream provenance. No user or model write route exists for policies. This release targets a fictional, date-limited benchmark, with the clock fixed to March 12, 2026.

## Backup, restore and rollback

The backup command uses SQLite's online backup API and checks integrity. Use a unique destination each time. Keep encrypted copies off-host. Retain the exact image tag or digest, environment settings and deletion ledger with each backup.

```sh
stamp=$(date -u +%Y%m%dT%H%M%SZ)
docker compose exec -T app python -m app.admin backup --output /data/backup-$stamp.db
docker compose cp app:/data/backup-$stamp.db ./backup-$stamp.db
```

Restore into a **new** project with the same image version. Keep the original volume intact. Set the source path to the chosen backup. The exclusive create fails if the destination already exists.

```sh
export COMPOSE_PROJECT_NAME=recall-recovery
export PORT=3198
docker compose run --rm -T app python -c 'import sys,shutil; shutil.copyfileobj(sys.stdin.buffer,open("/data/memory.db","xb"))' < "./backup-$stamp.db"
docker compose run --rm app python -m app.admin migrate
docker compose up -d --no-build --wait
curl -fsS http://127.0.0.1:3198/readyz
```

Before redirecting traffic check the expected accounts, rotate restored keys and reconcile every deletion and revocation since the backup. Prefer a verified post-deletion backup. An old offline backup can contain data removed later. Reapply outstanding removals against the isolated restore or discard that backup if safe reconciliation is impossible. The automatic anti-replay check covers live checkpoints, not external copies. Avoid restoring old images over newer schemas.

For an upgrade take a fresh backup, tag and retain the current image, change RELEASE to a new immutable label, build the new image, stop the old app, run the migration command and start with --wait. Check both health routes and a signed-in question. On failure roll back to the previous image and a compatible, reconciled backup under a new Compose project. Switch the proxy only after checks pass. Production volumes must never be removed as part of an upgrade.

## Retention and test commands

The app keeps local conversations and traces until deletion or administrator retention handling. Deleted values leave a content-free marker. The active database scrubs the source and affected comparisons. SQLite secure_delete is enabled. WAL files, backups, terminal output and downloaded copies need their own lifecycle. Protect the disk and schedule retention appropriate for the data. Do not use real personal records for published artifacts.

After building the image, run `uv run --frozen bash tests/container.sh` for the separate container regression. It creates an isolated random Compose project, checks migration, seed protection, restart, checkpoint resume, deletion and backup, then removes only that test project's resources. Port 3194 must be free or set TEST_PORT. CI runs this alongside the Python and browser suites.

## Public portfolio demo

`render.yaml` configures a Docker web service running the real offline engine. Set
`PUBLIC_DEMO=yes` only for the fictional demo database. The app automatically initializes
that database and lets visitors launch an isolated, eight-hour guest session without an
access key. Guests share the immutable fictional policy corpus, not each other's chats,
preferences or runs. The server limits guest sessions and writes to bound demo storage.
Never use this mode with a real workspace or confidential data. Live mode is opt-in: guests may enter their own Google Gemini or OpenAI API key in the app. The key is
kept in browser memory only, forwarded via HTTPS for individual inference requests, and
never saved in the database. The destination and model are fixed to a selected provider: Gemini 3.1 Flash-Lite or OpenAI GPT-4.1 mini.
No shared server API credential is required. Free hosting may sleep and reset the SQLite
database on restart; persistent storage requires a separate deployment decision.
