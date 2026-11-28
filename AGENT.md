# Agent architecture

ResearchRadar runs one autonomous workflow under a local supervisor. The browser is a control and inspection client; it is not the scheduler or the owner of publication.

```mermaid
flowchart TD
    UI[Browser or REST client] --> API[FastAPI control and query API]
    API --> S[Single supervisor and schedule]
    API --> DB[(SQLite profile library runs audit)]
    S -->|Spawn bounded run with profile snapshot| W[Research worker]
    W --> Q[Plan direct and exploratory queries]
    Q --> A[arXiv and Keenable adapters]
    A --> G[Source admission guard]
    G --> R[Rank and deduplicate]
    R --> E[Verify abstract evidence]
    E --> P[Bounded versioned PDF retrieval and extraction]
    P --> I[Discoveries bridges lenses comparisons]
    I -->|Prepared result and audit IPC| S
    S -->|Validate and commit if stop gate clear| DB
    DB --> B[Briefing JSON export]
    DB --> SSE[Durable SSE audit replay]
    SSE --> UI
    API -->|Stop request| S
```

## Responsibility boundaries

| Module | Responsibility |
|---|---|
| `config.py`, `models.py` | Typed configuration, profile and output schemas |
| `supervisor.py`, `worker.py` | Scheduled launch, exclusive ownership, subprocess execution, deadline and stop |
| `workflow.py` | Bounded research preparation and audit callbacks |
| `sources/` | Academic discovery and metadata normalisation |
| `intelligence/` | Query planning, ranking, evidence selection and interdisciplinary synthesis |
| `tools/` | PDF retrieval/extraction, verification, briefing construction and trace export |
| `safety/` | Fixed network targets, request budgets, source screening and audit sanitisation |
| `storage/` | Canonical identifiers, persistent records and transactional publication |
| `web/` | REST, replayable SSE and same-origin static assets when installed |

## Run lifecycle

A saved profile is snapshotted at start, with a problem statement preferred over the default research topic. The supervisor starts a single worker, which plans search queries, discovers and screens source candidates, ranks papers, verifies abstract evidence and optionally enriches selected papers with PDF page evidence. Recommendations are bounded by the same run budget. The worker sends a prepared result to the supervisor. The supervisor checks the worker outcome and publication gate, then commits linked records as a transaction and exports the briefing. A stopped or failed worker cannot independently publish.

The scheduler is persistent in its pause state; a restart does not automatically clear a stop. Resume schedules the next interval rather than replaying missed jobs. The initial delay applies to fresh enabled startup. The API distinguishes scheduled and manual runs, and terminal statuses include `success`, `no_updates`, `partial`, `failed` and `cancelled`. A successful run need not imply that every possible paper was discovered.

## Research intelligence

The exploratory search direction is bounded; a configured exploration ratio is a planning target rather than a guarantee of exact search-call proportions. Novelty is relative to declared expertise and prior records when available, not an assertion of what the user does not know. Bridge mappings must cite existing evidence and use an appropriate declared familiar-domain anchor. A pathway states a question, hypothesis, methods, data, expertise, evaluation criteria and limitations. The v10 synthesis validator requires distinct papers and distinct normalised excerpts. These checks establish reference integrity, not scientific validity.

Lens ranking uses 30% relevance, 25% evidence strength, 20% complementarity, 15% feasibility and 10% accessibility. The v10 evidence component is capped by the weakest cited evidence label (uncertain .20, limited .40, moderate .65, strong .85). These are engineering heuristics. The current verified abstract and PDF quotations remain limited evidence.

## Interface

See [API contract](docs/API_CONTRACT.md) for data shapes. `/api/status` and `/api/dashboard` describe current state; `/api/profile` manages the profile; `/api/papers`, `/api/discoveries`, `/api/lenses` and `/api/briefings` expose published records. `/api/events` provides durable event replay and `/api/audit` supports inspection. `/api/agent/stop` and `/api/agent/resume` are explicit controls. The frontend must reflect confirmed worker state, not simply assume that a stop acknowledgement is completion. The static asset root is `src/researchradar/web/static/`.
