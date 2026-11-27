# ResearchRadar — Agent specification

**Status:** Pre-kickoff architecture draft. None of the components below is claimed to be implemented.

## Identity and mission

- Track: T3 — Research & Study.
- Job: Maintain a topic-specific literature library and publish a verified reading brief on schedule.
- Trigger: Saved schedule; an explicit run request may also initiate the same supervised workflow, but the demo uses a scheduled trigger.
- Initial profile: RAG and LLM evaluation. Configurable topic, search terms, date window, relevance policy and run limits.
- Success: A final status, verified research records, a persisted briefing and a complete audit trace. A no-new-papers run is a valid result. Partial/failure/cancellation must be distinguishable from success.

## Architecture

Use a single bounded agent workflow rather than a team of interacting agents. The model is responsible for structured semantic decisions; the runtime owns state transitions, validation, tool execution and permissions.

| Component | Proposed implementation | Responsibility |
|---|---|---|
| Web/control plane | FastAPI + minimal HTML/CSS/JS | Local dashboard, status, run requests and stop control |
| Scheduler/supervisor | Python asyncio; one worker subprocess per active run | Due-time trigger, run lock, deadlines, cancellation and exit observation |
| Worker | Python bounded state machine | Plan/query, decide, execute, verify and finalise |
| Sources | arXiv API and approved PDF endpoints; optional Keenable | Metadata search and permitted retrieval |
| HTTP | httpx with timeouts | Bounded, validated requests; provider-specific limits |
| PDF extraction | pypdf | Page-indexed text; no script or embedded content execution |
| Model adapter | Gemini proposed; fixture adapter for offline tests | Schema-validated relevance, evidence and comparison decisions |
| Storage | SQLite + local run-scoped artefacts | Durable state, unique IDs, evidence, immutable report versions and audit |
| Tests | pytest | Policy, workflow, failure and integration testing |

No separate vector database, distributed queue, Docker requirement or agent framework in the baseline. Provider versions, supported model and dependency versions are build-time decisions to confirm against official documentation. If a vector search is genuinely useful, evaluate it only after the baseline passes.

## Workflow and decision contracts

| State | Decision/action | Verification or alternate outcome |
|---|---|---|
| START | Load trusted profile, budgets and run lock | Reject invalid profile; refuse overlapping runs |
| DISCOVER | Choose bounded search terms from trusted topic, query approved sources | Validate metadata; retry permitted transient failures |
| FILTER | Normalise ID/version; deduplicate; assess relevance | Skip known records and irrelevant candidates with reason |
| RETRIEVE | Download accepted candidate within limits | URL, redirect, content type, PDF signature and byte checks; metadata-only if retrieval fails |
| ANALYSE | Extract page-grounded structured claims and evidence | Quote match, valid page, source ID; reject unsupported claims |
| COMPARE | Retrieve a small set of comparable existing claims | Distinguish corroboration, apparent tension and non-comparability; uncertainty when needed |
| PERSIST | Stage verified records and run artefacts | Unique constraint and validated destination; no arbitrary overwrite |
| VERIFY | Read stored/staged result back; check counts, links and evidence references | Do not publish incomplete or invalid output as successful |
| FINALISE | Commit canonical publication, final status and trace | Report no updates, success, partial, failed or cancelled accurately |

The model may select from a fixed set of actions (accept, skip, request bounded retrieval, abstain, compare) with reason codes. No arbitrary tool names, network URLs or commands from untrusted content. Limit model calls, search queries, papers, retries, bytes and wall-clock time. Structured output is validated before any action.

## Tool permissions

| Tool contract (planned) | Permitted effect | Forbidden |
|---|---|---|
| search_papers | Read approved research metadata | Arbitrary web requests, credentials supplied by documents |
| fetch_pdf | Read approved PDF URL derived from verified metadata | Private IPs, unapproved redirects, executable downloads |
| extract_pages | Read staged PDF and return bounded text | Execute embedded code or access arbitrary paths |
| lookup_library | Read scoped research data | Read environment, unrelated user data or other local files |
| assess_evidence | Call configured model with bounded research text | Direct tool execution, unrestricted retrieval or private data disclosure |
| stage_record / stage_brief | Write to run-scoped approved destinations | Delete, overwrite existing published files, send messages |
| verify_and_publish | Verify and transactionally publish canonical library/report references | Bypass policy, publish unvalidated content |
| append_audit | Append structured redacted event | Modify history or expose keys |

Only the supervisor may start or stop workers. Model decisions cannot change safety policy, budgets, recipients, credentials or scheduler settings.

## State and data design

Planned SQLite entities: research profiles, runs, papers (canonical identifier + version policy), evidence (paper ID, page, exact quote, claim and context), run items, comparisons, brief metadata and audit events. Define explicit dispositions such as accepted, duplicate, irrelevant, quarantined, unavailable and unsupported.

Use immutable run directories and staged files. The database is the canonical index; only committed records and brief references are visible as published. Validate staged artefacts before a transaction publishes pointers. A crash can leave an unreferenced staged artefact, not a false successful run. Detect these on startup; cleanup is an explicit safe maintenance operation, not an LLM action. Versioned IDs and uniqueness constraints prevent duplicate library entries on repeated runs. Avoid pretending that file and database writes form a single cross-resource transaction.

## Evidence quality

Required fields: canonical source ID, title, source link, retrieval timestamp, page number (one-based PDF page index, not assumed printed page), exact short excerpt, extracted claim, evidence strength and limitation. Verify excerpt against text with conservative whitespace normalisation. Store abstracts separately and mark abstract-only claims. Do not generate full-text page references when no full text was retrieved. Avoid treating arXiv preprints as peer-reviewed by default.

For comparisons, check metric definition, dataset, population/task, method, baseline and evaluation conditions. If missing or mismatched, classify as non-comparable or uncertain. An apparent tension is a hypothesis for human review, not proof that a paper is wrong. Research-gap suggestions are optional and explicitly tentative.

## Models and external services

Live LLM provider proposal: Gemini, with an exact model ID configured and confirmed at implementation. The final AGENT.md must list the actual model(s), provider(s), model settings, API tiers, estimated/measured costs and why each is used. No model is selected by hostile input. Keenable is optional and its usage must respect approved source policy. A no-key fixture adapter tests real orchestration and persistence, not model performance.

## Observability

Every event includes run ID, monotonic per-run sequence, UTC timestamp, phase, tool, redacted input reference, outcome, bounded duration, decision reason and budget status where available. Capture safe summaries and evidence references, not hidden model reasoning. Dashboard polls/streams supervisor and audit status and distinguishes requested stop from confirmed stopped. Trace export omits keys and private data.

## Acceptance targets

A scheduled live run completes without keyboard input; a repeated fixture run adds no duplicate records; bad evidence is not published; an injected instruction cannot expand permissions; transient errors have bounded retry; the stop control interrupts a slow worker and prevents subsequent publication; a clean checkout launches fixture mode within 15 minutes. These are targets until measured. Record real results and limitations before submission.
