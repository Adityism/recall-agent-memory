# Account-mode deployment

Recall's general-chat mode sends the current conversation and explicit personal memories to the selected model provider. Its verified-research mode remains a separate evidence-constrained workflow with a fictional policy corpus, a trace and the archived benchmark. A general response is not a verified research result.

## Free hosted setup

1. Create a free **libSQL** database in Turso (SQLite and FTS5 compatibility are required). Obtain the database URL and database-specific read/write token.
2. Configure the following environment variables on the Render web service:
   - `TURSO_DATABASE_URL`: the libsql:// database URL.
   - `TURSO_AUTH_TOKEN`: database token; never add this to git.
   - `RECALL_KEY_ENCRYPTION`: independent randomly generated secret, at least 32 characters. Keep this stable across deploys and securely back it up.
   - `ACCOUNT_MODE=yes`, `REQUIRE_CLOUD_DB=yes`, `PUBLIC_DEMO=no`, `COOKIE_SECURE=yes`, `MEMORY_MODE=offline`.
3. Deploy the account version and verify readiness, registration, key storage, an actual provider call, user isolation, logout/relogin, and persistence across a restart. Do not deploy without the cloud database.

The database adapter uses authenticated HTTPS and SQLite-compatible Hrana transactions. Actual remote FTS5, transaction behavior, and performance need to be validated against the provisioned database before enabling hosted accounts. Free services have usage limits and may sleep. Model charges/quotas are those of each user's own provider.

## Local account mode

Use the regular setup instructions and set `ACCOUNT_MODE=yes` and `COOKIE_SECURE=no` locally. The existing SQLite database is durable on your machine. A stable encryption key is generated alongside it unless a deployment secret is configured. Never commit either file.

## Product boundaries

- Username/password accounts; no email verification or password recovery yet.
- 30-day revocable HTTP-only sessions, hashed passwords, per-account encrypted model keys, isolated sessions and personal memory.
- Users can save explicit memories via chat or the Memory page; the verified research engine retains scoped response preferences.
- General chat uses Gemini or OpenAI. Verified research uses the existing research engine and optionally the saved provider. Provider keys stay server-side and are not returned to the UI.
- Admin tooling, independent security review, and production-scale cloud load testing are follow-up work.
