# Architecture and decisions

Recall tests what happens when a saved preference, a newly received document and the policy that actually applied disagree. The implementation deliberately separates the person asking, the policy evidence and the proposed answer.

## One complete request

The seeded question asks who approves spend now and who approved it on February 20. The fictional clock is 2026-03-12.

1. **Submit.** [Chat.jsx](../web/src/views/Chat.jsx) collects the message, workflow and optional date controls. [App.jsx](../web/src/App.jsx) attaches a random request ID. [api.py](../app/api.py) authenticates the cookie or bearer token, validates the turn and checks ownership of the session.
2. **Plan.** [domain.py](../app/domain.py) identifies the spend topic, two effective dates and the current knowledge cutoff. A preference instruction follows a different path. Explicit preferences can be saved, while ambiguous ones wait for confirmation. One-turn style overrides leave stored defaults intact.
3. **Retrieve.** [harness.py](../app/harness.py) asks for the applicable style. Two dates lead to deliberative retrieval. Search finds a newer forwarded copy. Date lookup selects the signed versions. The remaining tool call inspects the forward. The tool event stream records what actually happened.
4. **Propose.** [model.py](../app/model.py) receives a bounded plan, documents, style, optional history and relevant skill text. Offline rules or a live Chat Completions adapter propose a disposition and ordered claims.
5. **Validate.** For each proposed name and date, the controller checks the authorized record, version, excerpt, knowledge horizon and governing policy. A plausible name with a real but inapplicable ID fails. Rendering uses validated data. Priya sees Ravi with `spend-v2`, Maya with `spend-v1` and a note about the forward.
6. **Revisit.** The run includes the plan, IDs, retrieved evidence references, path, selected skill, timing, usage and validation outcome. **Compare runs** repeats the original plan using current preferences. **Benchmark** reads a separate fixed dataset. Session answers and public examples never share a user database.

## Time and precedence

A document can be known late. Its effective interval starts at `start` and ends just before `stop` if present. The recorded time must be at or before the requested knowledge cutoff. Explicit replacement and authority determine which eligible version governs. A forwarding date cannot promote a copy into a signed policy. Equally authoritative unresolved candidates with different names require clarification. Missing support requires abstention.

For S1, a one-off style wins over an active workflow style, which wins over the global style. This changes presentation only. Memory is keyed by workspace and user. Policies are workspace-scoped. Source IDs can repeat across workspaces. [storage.py](../app/storage.py) and [schema.sql](../app/schema.sql) enforce the local ownership model. Revocation disables a preference, while deletion scrubs its chain and dependent records. Backup reconciliation remains an operator responsibility.

## HTTP contract

All application routes below use the `/api` prefix. Use same-origin JSON, authenticate with a browser cookie or a bearer token, and send `X-Recall: 1` on writes. Keys stay out of URLs. Health probes are outside the API prefix at `/livez` and `/readyz`.

| Method and route | Purpose |
|---|---|
| `POST /login` · `POST /logout` | Accept a local access key or clear the session cookie |
| `GET /home` · `GET /memory` | Return the current identity, clock, mode and scoped UI data, or only preference records |
| `POST /sessions` · `GET /sessions/{sid}` | Start a chat or fetch its messages and runs |
| `POST /sessions/{sid}/messages` | Submit a validated turn, preference instruction or policy query |
| `PATCH /memory/{pid}` · `DELETE /memory/{pid}` | Confirm, edit or revoke a style, or remove it and affected history |
| `GET /sources` · `GET /sources/{id}` | Read the authorized timeline and a version |
| `GET /runs` · `GET /runs/{rid}` | List completed originals or fetch a specific scoped trace |
| `POST /runs/{rid}/compare` · `POST /runs/{rid}/resume` | Rerun with a configuration ID or continue a valid checkpoint |

Example message body after login and session creation. Each new logical question needs a fresh request ID.

```json
{
  "text": "Who approves hiring?",
  "workflow": "general",
  "valid_at": "2026-02-20",
  "known_at": "2026-03-12",
  "config": "S1",
  "fault": "none",
  "request_id": "example-turn-001"
}
```

Inspect `answer.status`, `answer.claims` and `answer.citations` on a completed run. A memory message can instead carry a response and preference ID. A paused run has no final answer. Failures such as `invalid_output` or `budget_exhausted` contain no released claims.

## Tool and execution boundaries

[tools.py](../app/tools.py) serves four read-only MCP tools. The application uses the Python SDK over in-memory streams. An independent client can launch `uv run --frozen python -m app.tools` over stdio with `MEMORY_DB` and `MEMORY_KEY` supplied privately in its child environment. Only connect a trusted client to a disposable fictional workspace.

| Tool | Accepted arguments | Result |
|---|---|---|
| `get_effective_preference` | workflow | A permitted preference or null |
| `search_evidence` | topic, query, limit of 1–8 | Ranked records |
| `lookup_policy_at_time` | topic, one or two dates | Applicable candidates under the selected strategy |
| `read_evidence` | source ID | A visible record or an empty result |

The server supplies identity and knowledge scope independently of tool arguments. A current single-date question with one authoritative result can finish quickly. An uncertain result escalates. The 20-second active budget allows four attempts in total, including one transient retry. The 3,200-token allowance reserves 350 for output. Completed calls can be reused on resume. Concurrent execution, ownership, revision and model checks protect checkpoints. An edited or deleted preference cannot be recovered through stale execution.

## Why this design

| Decision | Benefit and trade-off |
|---|---|
| SQLite WAL, FTS5 and sparse concept similarity | A single local file, reproducible ranking and no embedding service. Use one host and a local disk. High write concurrency needs a different design. |
| Explicit planning and typed validation | Dates, identity, allowed actions and citation checks remain testable. Language coverage is restricted to the authored domain. |
| Rule-based offline mode plus an opt-in provider boundary | The full demo and regression suite run without inference spend. Real model quality requires its own run. |
| Embedded trial viewer and exportable HTML | Results remain usable without a preview server. Only the fictional first trial per case is in the UI. The archive contains all repetitions. |
| Separate A2A experiment | Tests transport, fallback and answer agreement in isolation. It implements a small JSON-RPC subset and cannot establish a model-quality benefit. |

The [data card](data.md) and [release checks](release.md) describe what shipped. For standards, see [MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), [Agent Skills](https://agentskills.io/specification), [A2A 0.3](https://a2a-protocol.org/v0.3.0/specification/) and [Chat Completions](https://platform.openai.com/docs/api-reference/chat/create).
