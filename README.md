<div align="center">

# Recall
### Agent memory under change

**A relevance score tells us what looks similar. It does not tell us what is still true.**

A local-first AI assistant and reproducible benchmark for policy changes, scoped memory and evidence validation.

[Architecture](docs/ARCHITECTURE.md) · [Research explorer](docs/index.html) · [Research report](docs/report.pdf) · [Run locally](docs/SETUP.md)

`Python 3.12` · `FastAPI` · `React` · `SQLite / FTS5` · `MCP` · `AI evaluation`

</div>

![Recall app displaying a two-date question with citations and an inspectable execution trace](docs/images/desktop.png)

## The problem

Retrieval-augmented generation can find relevant documents and still answer incorrectly. In a workplace, policies expire, authorized decision makers change, and outdated documents are forwarded again. The most recent message is not necessarily the most authoritative evidence.

Recall investigates a specific question: **Can an assistant preserve useful personal memory while resolving which document was true at the time of a question?**

## The journey

| Stage | Question | Design decision |
|---|---|---|
| 1. Establish a baseline | Does simply preserving more chat history help? | Compare recent session, full history and static retrieval |
| 2. Separate memory | Does response style belong in the same store as policy truth? | Keep user preferences separate from workspace evidence |
| 3. Resolve change | Is a newly received copy a new policy? | Track effective time, recorded time, authority and replacements |
| 4. Verify independently | Can a real citation support the wrong claim? | Re-read evidence before releasing each proposed answer |
| 5. Evaluate | Which components help and what do they cost? | Freeze a synthetic split, grade exact outcomes and run component ablations |

### Follow one question

> Who approves spending now? Who approved it on February 20?

| Event | Recorded | Policy authority |
|---|---|---|
| Maya becomes approver | Jan 1 | Original signed policy |
| Ravi becomes approver | Mar 1 | Signed replacement |
| Old Maya policy forwarded | Mar 10 | Copy only |

**Recall answers Ravi now and Maya on February 20**, citing the governing version for each claim. A static baseline may retrieve the right records but propose the forward; the independent gate blocks that answer.

<details>
<summary><b>Inspect the failure comparison</b></summary>

![Static retrieval versus time-aware retrieval, including a blocked unsupported claim](docs/images/comparison.png)

</details>

<details>
<summary><b>Inspect how preferences are scoped</b></summary>

![Saved user preferences and their scope in the Memory view](docs/images/memory.png)

One-turn instructions override workflow defaults, which override global preferences. A formatting preference cannot change a policy fact.

</details>

## System architecture

```mermaid
flowchart LR
    A[React chat] --> B[FastAPI identity + plan]
    B --> C[Turn controller]
    C --> D[Read-only MCP tools]
    D --> E[(SQLite / FTS5)]
    C --> F[Rules or opt-in LLM]
    F --> G[Independent claim verifier]
    E --> G
    G --> H[Answer + citations + trace]
```

The controller sets the identity, effective date, knowledge cutoff, and retrieval budget. The model proposes claims; the verifier checks source IDs, dates, excerpts and authority against authorized records. Conflicting evidence triggers clarification; missing evidence triggers abstention.

[Read the technical architecture](docs/ARCHITECTURE.md).

## What the experiment found

| Configuration | Passed / 288 | Success |
|---|---:|---:|
| Recent session (B0) | 24 | 8.3% |
| Full history (B1) | 210 | 72.9% |
| Static retrieval (B2) | 234 | 81.3% |
| Agentic retrieval (B3) | 246 | 85.4% |
| **Scoped, time-aware retrieval (S1)** | **288** | **100%** |

- **+18.75 percentage points** against static retrieval overall; paired 95% storyline-bootstrap interval +4.2 to +35.4 points.
- Removing date-aware ranking produced 42 failures; removing preference scope produced 12.
- Adaptive routing reduced estimated median tokens by 33.1% relative to always deliberating, with unchanged offline grading.

The held-out suite comprises **96 synthetic cases**, 24 storylines and 3 repeats per configuration. The primary and ablation schedules total 2,592 deterministic trials.

> **Limitations:** These are archived offline, authored-rule simulations. A perfect score does not establish LLM reliability, production accuracy or actual cost savings. Repeats measure timing variation, not independent model responses. Independent blind scenarios and live-model tests are future work.

![Recorded benchmark results and case-level failure explorer](docs/images/benchmark.png)

[Data and grading protocol](docs/data.md) · [Aggregate CSV](experiments/replay/aggregate.csv) · [Ablation CSV](experiments/replay/ablations.csv) · [Research report](docs/report.pdf)

### Explore the recorded cases

Download [the self-contained research explorer](docs/index.html) and open it in a browser. Select a held-out scenario, compare the recorded system output with a baseline, and inspect citations and failed checks. It performs no inference or network requests.

## Run it on your machine

Requirements: Python 3.12 via uv, Node.js 22.12+ and npm.

```bash
uv run --frozen --python 3.12 python demo.py
```

Open `http://127.0.0.1:3100` and use the local access key printed in your terminal. The launcher builds the UI on first run. No paid API key is required for offline mode.

```bash
# Reproducibility and regression checks
make install
make test
make smoke
make audit
```

[Full setup and troubleshooting](docs/SETUP.md) · [Optional inference provider](docs/MODELS.md)

## Roadmap

1. Develop independent blind cases outside the authored vocabulary and final evidence gate.
2. Run budgeted, version-pinned live models and report actual token cost and task success.
3. Extend ingestion beyond the four fictional approval topics, with auditable source authority.
4. Test concurrent workloads and evaluate database trade-offs before production use.

## Repository map

| Path | Purpose |
|---|---|
| `app/` | Agent orchestration, temporal resolution, storage, tools, verification |
| `web/` | React app and standalone walkthrough source |
| `bench/` | Corpus, frozen split and exact grading |
| `experiments/` | Archived synthetic outcomes and reproducibility data |
| `tests/` | Unit, isolation, recovery, API and browser tests |
| `docs/` | Architecture, research report, explorer and setup |

The project source and benchmark are preserved from the supplied Recall release. This repository presentation adds a research narrative and a read-only case explorer; it does not claim independent authorship of the original release or a new experimental result. Dependency acknowledgments are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
