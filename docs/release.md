# Release verification · Recall · Portfolio edition

At the time of the original release review, the local repository contained the authenticated application, a separate seeded demo, a locked experiment and a read-only viewer for fictional results. The workspace preview is temporary and uses an isolated, preauthenticated demo identity behind the private Cloud preview. The distributed app requires its own access key. The original review predates this public portfolio repository; no hosted inference deployment or paid service was created during that review.

## Coverage

| Requirement | Implementation | Checks performed |
|---|---|---|
| P1 · Cross-chat memory | domain, storage and harness modules | Confirmed and pending styles, new sessions, persistence after Docker restart |
| P2 · Control | Atomic edits and scoped preference selection | UI edit and delete, API confirm and revoke, one-off override, dependent-run invalidation, restart after deletion |
| P3 · Dates | Policy intervals, knowledge cutoff and explicit replacements | February 28 and March 1 boundaries, retroactive corrections, dual-date demo, citation modal |
| P4 · Conflict | Authority and deterministic citation validation | Forward, competing signatures, missing records, fabricated person with valid ID |
| P5 · Inspection | MCP event checkpoints, run comparison, public offline trial viewer | Browser trace, failed-trial filter, source timeline, baseline comparison, retry and resume |
| P6 · Evaluation | Seeded generator, manifest, grader, CLI and reports | Development smoke, full offline primary and ablation batches, identical regraded aggregate and paired CSVs |
| P7 · Isolation | Account-bound SQL, trusted tool context and revision checks | Foreign IDs and workspace joins, unauthorized tools, expired key and unauthorized resume, no shared response cache |

## Executed checks

- The Python suite passed 22 tests, including a separate SDK client discovering and invoking the read-only stdio MCP server, simulated provider timeout and invalid output, budget limits and a mocked provider wire contract. No cross-user release or unauthorized policy or preference write was observed in those tests. Ruff passed.
- A clean dependency install, Ruff, Prettier and production build succeeded. Vite ignored two client directives from the icon library. Chromium exercised sign-in, preferences, fresh chats, finance scope, date comparison, sources, baseline comparison, benchmark traces, edits, pause and resume, and deletion. The guide populated editable drafts, the conflict and evidence-gap examples withheld unsupported claims, date questions returned Ada then Jon, and comparison source buttons opened the signed record. All five sections were tested at 320 pixels. Layout checks covered widths 1280, 1024, 810, 390 and 320, plus the 1366 desktop journey.
- Docker Engine 29.9.2 and Compose 2.40.3 ran the single-host stack. A clean volume migrated and seeded. A second seed failed safely. Liveness and readiness passed. The finance style persisted after restart, the deleted global style stayed absent and a paused run resumed in the new process. The online backup passed SQLite integrity checks. A clean non-demo account also authenticated after a separate backup and restore to a fresh project.
- The initial container build encountered a proxy CA trust error. A transient BuildKit secret fixed trust without disabling TLS. The first non-root image also encountered source permissions, fixed with explicit copy ownership. A browser assertion originally counted historical rows as active and was corrected to inspect actual status. The final checks passed. Pydantic settings emits an SDK lifespan annotation warning, and Starlette warns about future test-client compatibility.
- The optional A2A verifier ran 40 local and 40 HTTP tasks with 40 correct in each arm and no fallbacks. Timeout fallback is covered by an independent test. The experiment uses one small JSON-RPC subset and does not measure verifier gains in model quality.

## Portfolio checks

- A clean ZIP extraction exposed a false “port busy” error during an immediate local restart. The port probe now matches the server’s address reuse and still rejects an active listener. A regression test exercises both situations.

- The standalone HTML embeds the React comparison viewer and six walkthroughs. Chromium ran it offline with zero HTTP requests. Checks included 96 options, 18 B2 failures on trial one, source dialogs, four review widths and space above all eight PDF footers.
- A fresh combined 2,592-trial offline run reproduced the archived per-case answers, citations, styles, checks, recovery flags and pass outcomes. Timing and random IDs can vary. The original archive retains the original measurements and source revision. The separate rerun is verification only.
- The archive audit checked all 864 first-trial UI records against source traces and regenerated the aggregate, paired and ablation CSVs byte for byte. Run `scripts/verify_results.py` with the optional `--rerun` argument described in [SETUP.md](SETUP.md).
- The default model and custom endpoint tests use mocks. The live adapter isolates credentials, validates JSON and usage fields, and refuses a paused run when the configured model changes. See [MODELS.md](MODELS.md).
- Verification used Linux with Python 3.12, uv 0.13.9, Node 24 and Chromium. Docker also built the frontend with Node 22. Native macOS, Windows, Safari and physical mobile devices were not tested.

## Recorded offline results

| Batch | Scheduled | Completed | Passed | Failed grading |
|---|---:|---:|---:|---:|
| Development smoke | 120 | 120 | 74 | 46 |
| Held-out primary | 1,440 | 1,440 | 1,002 | 438 |
| Held-out ablations | 1,152 | 1,152 | 1,098 | 54 |

The primary and ablation batches had zero unexpected timeouts. On 96 cases with three repetitions per system, S1 passed 288/288, B2 passed 234/288 and B3 passed 246/288. S1 and B2 differed by 18.75 percentage points overall. These measurements cover explicit offline rules. The included six-page report gives uncertainty, failure examples, baselines and limitations. The development totals refer to the archived smoke batch only. Repeated smoke checks and an earlier development pilot are excluded from experimental estimates.

## Scope decisions and remaining checks

SQLite WAL, FTS5 and sparse concept vectors replace PostgreSQL and hosted embeddings for a self-contained single-host release. Tool planning and date parsing are code-directed. A live model can propose structured answers, with final verification in application code. The dataset is fictional with a fixed clock, few templates and no independent human labels. The report does not establish real-model accuracy, real token savings, production capacity or security beyond tested cases. The CI file is supplied, and its commands were exercised locally. No hosted CI job was triggered.

There were zero live trials. The CLI refused an unfunded live invocation before making a provider request. Supply OPENAI_API_KEY, verified INPUT_USD_PER_M and OUTPUT_USD_PER_M, and a separately approved APPROVED_USD to run the primary experiment.

```sh
uv run --frozen python -m bench.cli run --mode live --split test --config primary --repeats 3 --budget-usd "$APPROVED_USD" --out results/live-primary
```
