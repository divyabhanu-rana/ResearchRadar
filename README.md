# ResearchRadar

**Research that finds you. Evidence you can trust. An agent you can leave running.**

Agentware 2026 · T3 — Research & Study · Pre-kickoff documentation draft

> **Status:** Design only. No project code has been written in this pack. Commands, configuration names and capabilities below describe the intended implementation, not a working release. Replace this notice with an honest implementation-status summary after testing. All project code must be written from 27 November 2026, 18:00 UTC to 30 November 2026, 18:00 UTC.

## What it does

ResearchRadar is an autonomous literature-monitoring agent for students and researchers. Given a topic, approved sources and a schedule, it discovers newly published papers, filters duplicates and irrelevant records, retrieves permitted PDFs, extracts page-grounded evidence, updates a persistent reference library and publishes a prioritised reading brief. It checks new findings against previously stored evidence where comparable material is available.

It is designed to finish a recurring job, not answer a chat prompt. Its final result is a saved research briefing, a library updated with verified records and an auditable trace of every decision and tool action.

## Intended workflow

1. A schedule triggers a run using a saved research profile.
2. Search the approved source(s); normalise identifiers and validate metadata.
3. Deduplicate against the library, rank candidates and decide what to retrieve within budget.
4. Download permitted PDFs into bounded staging storage and extract text by page.
5. Ask the model for structured relevance and evidence assessments; validate quoted evidence against the extracted pages. Label unavailable or weak evidence instead of inventing it.
6. Add accepted records to the library and generate a reading queue. Compare matched findings if that feature is available and sufficient evidence exists.
7. Verify expected records and briefing artefacts before publishing the run result.
8. Record success, partial success, failure or cancellation with a structured trace. No manual intervention is required during the normal run.

## Planned capabilities

| Core | Optional, only after core validation |
|---|---|
| Scheduled discovery, filtering, PDF retrieval | Keenable source discovery adapter |
| Persistent library and reading brief | Advanced cross-paper comparison |
| Evidence and citation validation | Research-gap hypotheses and graph view |
| Retries, time and cost limits, deduplication | Email to an explicitly authorised test recipient |
| Monitoring, stop control and audit trail | Additional research sources |

## Intended quick start (not yet verified)

Target: a judge on Windows, macOS or Linux can launch the agent in under 15 minutes, without a personal email account, paid API key or database server for the fixture path. Python 3.11+ is the proposed baseline; confirm the final supported versions and dependency lock at build time.

1. Clone the public repository and enter its directory.
2. Create and activate a Python virtual environment (`python -m venv .venv`).
3. Install the package with the intended command `python -m pip install -e .`.
4. Copy `.env.example` to `.env` (or use built-in fixture defaults if implemented). Do not commit `.env`.
5. Launch the planned entry point `python -m researchradar serve`.
6. Open the intended local dashboard at `http://127.0.0.1:8000`. Select the fixture profile or use the preconfigured fixture schedule. Observe a scheduled run, inspect the saved brief and review the trace. The final README must state the precise steps and test them on a clean checkout.

### Execution modes

| Mode | Data and reasoning | Actions | Key requirements |
|---|---|---|---|
| Fixture (judge quick start) | Original or redistribution-permitted local fixtures and deterministic assessment adapter | Real local library writes, report publication, trace and stop control | None; no external network by default |
| Live | Approved research API/PDF source and configured LLM | Real retrieval, evidence checks, library writes and report publication | One supported LLM key; optional Keenable key |

Fixture mode is a reproducible integration test, **not proof of live model intelligence**. The primary demo will show a real live task if the implementation and provider access allow it. If a path is mocked, label it explicitly. No fabricated logs or pre-generated outputs presented as live.

### Planned environment variables

See `docs/CONFIGURATION_PLAN.md` for proposed variables and defaults. Model provider, exact model identifier, pricing/tier, provider rate limits and credentials must be verified during implementation and recorded here before submission. The current default live provider proposal is Gemini; do not claim free access until confirmed. Keenable is optional.

### Outputs (planned)

- Local SQLite research library with canonical paper IDs, source links, evidence and reading priority.
- PDF files, where permitted, in ignored runtime storage; no third-party PDFs committed without redistribution permission.
- Run-specific Markdown brief with source links, page references, limitations and disposition of failures.
- Structured audit records and an export of selected redacted traces in `traces/`.
- Dashboard showing current phase, counts, decisions, elapsed time, tool status and estimated spend or explicit unknown cost.

### Safety and privacy

Research documents and web content are untrusted data. Model outputs cannot directly perform filesystem or network actions. Allowlisted tool contracts, bounded retrieval, validation, transaction boundaries and a supervisor-owned kill switch enforce the safety policy. No outbound messages, arbitrary shell commands, paid actions or destructive edits are included in the core scope. See [SAFETY.md](SAFETY.md).

### Testing and evaluation

Planned test suite: unit, fixture integration, repeat-run idempotency, malformed input, provider failure, cancellation, security and official Trap Pack evaluation. See [test plan](docs/TEST_PLAN.md). The official Trap Pack is released at kickoff; results must be measured and committed afterwards. The final README must include the exact test command, outcomes, known failures and trace locations.

### Honest limitations to document

- Limited source and topic coverage; preprints are not necessarily peer-reviewed.
- PDF extraction may fail on scanned, malformed or complex documents; no unsupported claims from missing text.
- Evidence comparison is context-dependent; differences in metric, dataset or methodology must not be presented as contradictions.
- The model may miss relevant papers or evidence. Human researchers remain responsible for scholarly conclusions.
- Provider outages, rate limits and external service behaviour are outside local control.
- Local cancellation stops our worker and local pending work; a remote provider may already have received a read request.
- Exact supported OS, setup duration, measured costs and remaining limitations: fill in from actual tests.

### Repository and submission

See [AGENT.md](AGENT.md), [SAFETY.md](SAFETY.md), [build plan](docs/BUILD_PLAN.md) and [repository layout](docs/REPOSITORY_STRUCTURE.md).

- Track: T3 — Research & Study
- Licence: MIT proposed (add the actual licence with confirmed copyright holder before submission).
- Team: TBD; all members must register individually.
- Demo: TBD; public-access video of at most three minutes, showing one real unattended run.
- Partner challenges: TBD; opt in only for a working, meaningful integration.
- Code freeze: 30 November 2026, 18:00 UTC / 23:30 IST.
