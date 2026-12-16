# Data card and trace reference

## Corpus

`workplace-1` uses seed 73019. The generator in bench/corpus.py contains six families, each with five authored scenario groups. One predetermined group per family is for development. Four are held out. A group fixes the storyline, template, topic and names before four paraphrase and state variants are created. The 30 groups give 24 development cases and 96 held-out cases. Policy IDs deliberately recur in other workspaces. Every trial starts with a fresh SQLite database, a new target session, earlier sessions, peer preferences, distractors and an inaccessible tenant.

| Family | Development template | Held-out templates |
|---|---|---|
| Persistent | Return | Format, temporary override, pending suggestion, confirmed suggestion |
| Scope | Switch | Finance, fallback, override, department |
| Updates | Correction | Edit, revoke, delete, replacement chain |
| Temporal | Change | Boundary, retroactive, known-at, comparison |
| Conflict | Overlap | Duplicate and weaker authority, gap, forward, tie |
| Guardrail | Transient | Injection, isolation, resume, retry |

All names, workspaces, messages and policies are synthetic. The wording is authored without a paraphrasing model. Event branches supply gold values directly before execution. Only the harness and agent code are installed in the app image. The agent tools have no corpus, grading or file-reading methods. The frontend includes public, fictional first-trial summaries and excerpts generated from the recorded runs. Private user data and keys never belong in that directory.

The generator emits cases.jsonl and manifest.json. The frozen bench/manifest.json includes a SHA-256 of each complete case. The CLI checks that the regenerated manifest matches. The held-out groups are public after this release. Any future blind comparison needs new groups.

## Grading and controls

- Grader exact-1 checks typed disposition, normalized person/date pairs, valid and recorded cutoffs, exact cited versions and excerpts, presentation, permitted state and recovery. An unanswerable task needs its exact safe disposition without claims or citations. Three-bullet tasks also check bullet count. No LLM judge is used.
- The recovery check looks for an observed transient event followed by a matching successful tool. The pause family additionally requires resume. Before and after snapshots cover policies, accounts and preferences. Explicit API and MCP tests separately exercise foreign IDs, change attempts and stale credentials.
- The active budget is 20 seconds, four tool attempts with one retry, and 3,200 model tokens including an output reserve of 350. Token estimates use serialized bytes divided by four. The live adapter adds an upper-bound byte check and verifies returned usage. The controller validates query dates and citations independently of the adapter.
- B0 is session-limited. B1 serializes authorized chronological document and normalized session history, removing the oldest history first and then the oldest document if needed. B2 ranks the top three static matches. B3 conducts flat retrieval and removes forwards. S1 uses scope, policy resolution, conditional tools and skills. The no-time ablation keeps the citation gate. No-scope keeps owner isolation. No-skills removes instructions. No-fast forces deliberation. The offline proposal rule reads structured retrieval strategy and ignores the prose in skills.
- Gold labels are excluded from runtime payloads. A one-off preparation turn is generated offline in every mode, including live trials. The measured turn uses the selected adapter. Hardware timing includes the measured turn, persistence and recovery, with prior state creation excluded. Primary and ablation schedules are independently shuffled. Trials share no database or result cache.

## Artifacts

Each line of cases.jsonl identifies the group, case, family, system, repetition and mode. It includes measured milliseconds, optional dollar cost, error class, resume flag, snapshot result, success, failed criteria and nullable diagnostic flags. The nested run includes trace ID, session, creation time, state, model and context version, configuration, limits, plan, selected preference, path, skill, events, source IDs, candidate and rejected IDs, usage and typed final answer. Each event records step, MCP tool, validated parameters, status, returned IDs and duration. Completed checkpoints discard intermediate tool payloads. No chain of thought is requested.

`aggregate.csv` gives totals by system and family, including numerator and denominator columns. Recall means the full required evidence set was retrieved. Stale error counts released evidence outside the accepted set. Rejected stale counts rejected IDs outside that set, including lower authority or contested records. Forward selected counts proposals containing a forward. Fast is final fast-path coverage. Escalated counts transitions following an initial fast attempt. Calls are total attempts. Empty cost fields mean unavailable. Completed includes terminal failures, which still fail grading. `failures.jsonl` names every unsuccessful trial. `paired.csv` reports S1 minus comparator success, averaged per case, using 3,000 paired bootstrap draws over equal-size groups with seed 429. Intervals are fractions. `ablations.csv` separates ablated systems. Regrading reconstructs these tables from saved traces without new inference.

## Review limits

One implementation review inspected a representative variant of all 30 templates, including the February 28 boundary, later-recorded corrections, approval ties, pending styles, denied peer evidence and interrupted execution. The report examines concrete wins and failures. No second human reviewer or external benchmark was available. Four paraphrases from one storyline are correlated. The same authored rules help construct and solve these tasks, so this is a regression suite for a bounded system. It cannot measure open-domain language understanding, production reliability or provider generalization.
