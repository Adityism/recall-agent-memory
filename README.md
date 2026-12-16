# Recall · Agent Memory Under Change

**An AI agent should know not only what was said, but when it was true.**

Recall is an account-based AI workspace built around temporal retrieval, scoped memory, and evidence-grounded answers. It explores why conventional retrieval can fail even when the correct document appears in the search results.

**[Launch Recall](https://recall-agent-memory.onrender.com/)** · [Benchmark explorer](https://adityism.github.io/recall-agent-memory/) · [Architecture](docs/ARCHITECTURE.md) · [Research report](docs/report.pdf)

![Original research interface answering a two-date question with citations and execution trace](docs/images/desktop.png)

*Research-prototype screenshot; the account workspace has an updated visual design.*

## Try the application

[**Open Recall in your browser**](https://recall-agent-memory.onrender.com/). The account workspace supports private profiles, conversations and personal memory. It has three modes:

- **Auto (default):** route recognized approval questions to the offline evidence verifier, not the language model. After a verified run, a named-person lookup uses authorized policy records. Other questions use the configured model.
- **General chat:** use your own Gemini or OpenAI key for open-ended conversation. Relevant explicit saved facts and applicable scoped preferences can personalize replies. General responses are not independently evidence-verified.
- **Verified research:** inspect the fictional workplace policy corpus, resolve which policy applied on a given date, validate citations, and compare runs. The offline engine remains available without a model key.

Model credentials are encrypted on the server with a separate deployment secret; the app never returns the stored key to the browser. Each user's chat and memory are isolated. The free hosting instance may take about a minute to wake, and providers apply their own quotas and costs. The archived benchmark results remain offline simulations.

[Account deployment and implementation boundaries](docs/account-deployment.md).

## Inspectable context receipts

Recall records which saved facts entered each general conversation prompt, how many were withheld, which scoped preferences applied and how many prior turns were supplied. Open **Context receipt** below an answer to inspect this record, or ask again without saved memory. This is an auditable context-selection record, not a claim about the model's internal reasoning.

The current selection mechanism is deliberately simple: bounded lexical overlap over explicitly saved personal facts. The user can disable it per turn; chat history still remains available. The system does not claim to detect all relevant memories or prove that a model used a supplied fact.

## Why this matters

Consider an internal spending policy that changes:

| Date | Event |
|---|---|
| January 1 | Maya is authorized to approve spending. |
| March 1 | A signed replacement makes Ravi the approver. |
| March 10 | Someone forwards Maya's outdated policy. |

A similarity search can retrieve the March 10 email and mistake the newest document for the newest rule.

> **Who approves spending now? Who approved it on February 20?**

Recall returns **Ravi today and Maya on February 20**, with separate citations. The forward is relevant, but it does not have the authority to change the policy.

## The engineering journey

| Challenge | Approach |
|---|---|
| Chat history doesn't reliably preserve truth | Separate session history, personal preferences and authoritative workspace evidence. |
| Policies change and corrections can be retrospective | Track both effective time and recorded time, plus authority and replacement relationships. |
| Retrieved evidence can be relevant but inapplicable | Independently validate every claim and citation against the governing source. |
| Preferences vary by task | Scope defaults to a user and workflow; allow per-turn overrides. |
| Agent workflows fail mid-execution | Persist checkpoints and resume within the original authorization boundary. |

## Architecture

```mermaid
flowchart TD
    A["User question"] --> B["Plan: topic, dates, scope"]
    B --> C["Temporal evidence retrieval"]
    B --> D["Scoped user preferences"]
    C --> E["Bounded answer proposal"]
    D --> E
    E --> F["Independent claim verifier"]
    C --> F
    F -->|Supported| G["Answer + citations"]
    F -->|Unresolved| H["Clarify or abstain"]
    F --> I["Inspectable trace"]
```

**Python 3.12 · FastAPI · React · SQLite / FTS5 · MCP · Optional LLM integration**

The application controls permissions, dates, tools and durable state. A rule-based or opt-in model proposes the answer; the verifier determines which claims are supported. [Read the technical design](docs/ARCHITECTURE.md)

## Evaluation

| System | Passed | Success |
|---|---:|---:|
| Recent session | 24 / 288 | 8.3% |
| Full history | 210 / 288 | 72.9% |
| Static retrieval | 234 / 288 | 81.3% |
| Agentic retrieval | 246 / 288 | 85.4% |
| **Scoped, time-aware retrieval** | **288 / 288** | **100%** |

The archived experiment contains 96 held-out synthetic scenarios, evaluated across nine configurations and three repeats per scenario (2,592 deterministic trials).

- **+18.75 percentage points** over static retrieval; paired 95% storyline-bootstrap interval +4.2 to +35.4 points.
- Removing temporal ranking resulted in 42 failures; removing preference scoping resulted in 12.
- Adaptive routing reduced estimated median token usage by 33.1% relative to always deliberating, with the same offline grade.

![Benchmark results and case explorer](docs/images/benchmark.png)

[Aggregate results (CSV)](experiments/replay/aggregate.csv) · [Ablations (CSV)](experiments/replay/ablations.csv) · [Data and grading protocol](docs/data.md) · [Full report](docs/report.pdf)

> **Interpret these numbers carefully:** These are offline, synthetic, authored-rule results. They do not demonstrate live LLM accuracy or production cost savings. Repeating deterministic cases measures execution variation, not independent language-model responses.

### Explore the cases

[Launch the interactive benchmark explorer](https://adityism.github.io/recall-agent-memory/). Compare two strategies across 96 recorded cases, inspect citations and see exactly which grading criteria passed or failed. This read-only demo runs in your browser, with no API key or backend required.

Prefer to run it offline? [Download the explorer HTML](docs/index.html) using GitHub's Download raw file button.

<details>
<summary>See why a static retrieval answer was blocked</summary>

![Comparison of static retrieval and scoped temporal retrieval](docs/images/comparison.png)

</details>

<details>
<summary>See how user preferences are scoped</summary>

![Memory view displaying saved preferences and workflow scopes](docs/images/memory.png)

</details>

## Run locally

Requires Python 3.12 via uv and Node.js 22.12+ with npm.

```bash
git clone https://github.com/Adityism/recall-agent-memory.git
cd recall-agent-memory
uv run --frozen --python 3.12 python demo.py
```

Visit `http://127.0.0.1:3100` and enter the local access key printed by the launcher. The default offline mode makes no paid inference calls.

```bash
make install
make test
make smoke
```

The public portfolio includes the aggregate tables and public first-trial replay views. Full original trial logs are not included; the deterministic suite can generate new records locally.

[Setup and troubleshooting](docs/SETUP.md) · [Optional model providers](docs/MODELS.md)

## Repository structure

| Path | Purpose |
|---|---|
| [app/](https://github.com/Adityism/recall-agent-memory/tree/main/app) | Agent controller, memory, retrieval, and claim verification |
| [web/](https://github.com/Adityism/recall-agent-memory/tree/main/web) | React application and walkthrough |
| [bench/](https://github.com/Adityism/recall-agent-memory/tree/main/bench) | Synthetic corpus, frozen split, grading and evaluation |
| [experiments/](https://github.com/Adityism/recall-agent-memory/tree/main/experiments) | Archived aggregate results and study configuration |
| [tests/](https://github.com/Adityism/recall-agent-memory/tree/main/tests) | Regression, isolation, recovery and browser checks |
| [docs/](https://github.com/Adityism/recall-agent-memory/tree/main/docs) | Technical design, research and demo assets |

## What's next

- Test with independently authored, blind cases and human-checked labels.
- Compare version-pinned live models while tracking actual cost and task completion.
- Extend ingestion beyond the four fictional workplace approval topics.
- Evaluate production workloads, concurrency and storage trade-offs.

This portfolio presentation preserves the supplied Recall implementation and archived research results; the narrative, read-only explorer and hosted account/BYOK workspace are additions. It does not claim a new experiment or independent authorship of the original release. See [third-party notices](THIRD_PARTY_NOTICES.md).
