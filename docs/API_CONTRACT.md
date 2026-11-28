# ResearchRadar — Frontend/backend interface contract

Status: proposed v2, 28 November 2026. Extends v1 with Knowledge DNA, Serendipity, KnowledgeBridge and Interdisciplinary Lens capabilities. BE implements and validates; FE reviews and builds against labelled mock responses. Not a claim of implemented endpoints. Existing routes and fields are retained. New response fields and enum values require FE review before merging.

## Transport and conventions

FastAPI serves static HTML/CSS/JS and REST JSON from the same origin, default http://127.0.0.1:8000. Use relative paths in the UI. Server-Sent Events (SSE) provide live updates. No separate Node server is required. Bind to loopback by default. A public deployment would require authentication and further security review; do not expose the control plane publicly by default.

All timestamps are ISO 8601 UTC strings; nullable fields explicitly permit null. IDs are opaque strings and must never be interpreted as file paths. Counts are non-negative integers, scores are numbers from 0 to 1 and durations are milliseconds unless stated. Cost is USD, estimated not invoiced; null means unavailable. No secrets, arbitrary paths or raw prompts are sent to the browser. Fixture and live runs are visibly labelled throughout. Rendering treats every external title, excerpt and message as plain text, not trusted HTML.

## Endpoint inventory

| Method | Path | Success | Purpose | Priority |
|---|---|---|---|---|
| GET | /api/status | 200 | Supervisor snapshot | P0 |
| GET | /api/dashboard | 200 | Aggregate counts and latest run | P0 |
| POST | /api/runs/start | 202 | Request one supervised run | P0 |
| POST | /api/agent/stop | 202 or 200 | Pause scheduling and interrupt worker | P0 |
| POST | /api/agent/resume | 200 | Unpause scheduling, not restart cancelled run | P0 |
| GET | /api/runs | 200 | Paginated history | P0 |
| GET | /api/runs/{id} | 200 | Run details and counters | P0 |
| GET | /api/events | 200 stream | Live redacted events and replay | P0 |
| GET | /api/papers | 200 | Published research library | P0 |
| GET | /api/papers/{id} | 200 | Paper details and verified evidence | P0 |
| GET | /api/papers/{id}/pdf | 200 PDF | Serve approved stored PDF, if available | P1 |
| GET | /api/briefings | 200 | Published report list | P0 |
| GET | /api/briefings/{id} | 200 | Report and citations | P0 |
| GET | /api/audit | 200 | Paginated sanitised events | P0 |
| GET | /api/settings | 200 | Effective read-only research profile | P0 |
| PUT | /api/settings | 200 | Update permitted research preferences | P1 |
| GET | /api/profile | 200 | Current researcher expertise and problem | P0 |
| PUT | /api/profile | 200 | Replace researcher expertise and problem | P0 |
| GET | /api/discoveries | 200 | Published unexpected discoveries | P0 |
| GET | /api/discoveries/{id} | 200 | Discovery and concept mappings | P0 |
| GET | /api/lenses | 200 | Published interdisciplinary recommendations | P0 |
| GET | /api/lenses/{id} | 200 | Recommendation and optional research pathway | P0 |

## Shared shapes

The following tables describe fields, not implementation. List responses use items (array), limit (integer), offset (integer) and total (integer). Default limit 25, maximum 100, offset 0. Sort newest first, with ID as stable tie-breaker. Unknown IDs return 404; malformed query values return 422. Library, briefings, discoveries and lenses expose only published records. Results and library records are isolated by execution mode; these endpoints and dashboard totals use the current mode. Run history and audit may include both modes, with explicit mode labels. IDs must be resolved in the appropriate mode; out-of-mode content returns 404. Lists of lenses with run_id are ranked by descending score, then ID; without run_id use newest first. Discovery and lens lists optionally filter by run_id. A fresh installation returns empty arrays and zero totals. All response fields are required unless explicitly marked omittable on lists.

### Status — GET /api/status

| Field | Type / semantics |
|---|---|
| mode | fixture or live |
| scheduler_state | enabled or paused |
| worker_state | idle, running or stopping |
| active_run_id | string or null |
| next_run_at | UTC string or null; null while paused |
| last_run_id | string or null |
| updated_at | UTC string |

### Dashboard — GET /api/dashboard

Fields: status (Status object); library_count and briefing_count (integers); latest_run (Run object or null). Counts are persisted totals. Current-run counters are separate from library totals. A fresh installation returns zero counts and null latest run. V2 adds discovery_count and lens_count (non-negative integers). latest_run refers to the current mode.

### Run — GET /api/runs/{id} and list items

Fields: id, mode, trigger (scheduled or manual), status (queued, running, success, no_updates, partial, failed, cancelled), phase (start, discover, filter, retrieve, analyse, compare, explore, bridge, recommend, persist, verify, finalise or null), started_at and finished_at (nullable UTC), created_at (UTC), counters (object), estimated_cost_usd (nullable number), error (nullable safe error object), briefing_id (nullable string), duration_ms (nullable integer). Counters: discovered, relevant, duplicates, retrieved, verified_claims, published_papers, blocked, failed_items; each integer. V2 adds exploratory_queries, published_discoveries and published_lenses (integers defaulting to zero). Discovery counts do not imply publication. Partial means some work failed or was incomplete; no_updates is a successful no-change outcome. Terminal run states cannot transition back to running. V2 adds profile_revision (integer or null for legacy records) and profile_snapshot (Profile object or null for legacy records; may be omitted in lists). Each new run captures an immutable profile and effective settings at acceptance, including its mode. A successful exploration-only publication counts as success, not no_updates. An empty evidence-supported exploration is not itself a failure.

### Control endpoints

- POST /api/runs/start: no body; uses configured profile. Respond 202 with run_id and status queued or running. Return 409 RUN_ACTIVE if another run is queued/running/stopping; return 409 SCHEDULER_PAUSED when paused. No client-supplied URLs, secrets or tool names. Start control is optional for the demo, which uses a timer.
- POST /api/agent/stop: no body; idempotent. Persist paused scheduler and request cancellation independently of the worker. Return 202 with Status when stopping; return 200 with Status when already stopped/idle and paused. Acknowledgement is not proof of cancellation. UI must show stopping until worker exit is observed and the final status is confirmed. Disable start while paused. Do not resume automatically after reconnect or restart.
- POST /api/agent/resume: no body; return 200 with Status when enabled. Return 409 STOP_IN_PROGRESS until cancellation completes. Recompute next due time; do not replay cancelled work automatically or trigger backlog bursts. Explicit user action only.

Control requests must validate same-origin/local access (including Host and Origin where applicable), reject cross-origin mutations and never rely on a frontend-only button for permission enforcement. The supervisor arbitrates competing requests and publication so the kill switch cannot produce a false success. Already committed publications remain intact.

### Paper — GET /api/papers/{id}

Fields: id (canonical local record ID), mode (fixture or live), source (arxiv or approved provider), source_id, version (nullable string), title, authors (array of strings), abstract (nullable string), source_url (verified HTTPS string), published_at (nullable UTC), retrieved_at (nullable UTC), relevance_score (nullable 0–1), relevance_reason (safe string), full_text_status (available, unavailable or metadata_only), pdf_available (boolean), evidence (array of Evidence objects). List may omit evidence and abstract. Optional PDF endpoint must resolve by validated database ID, not arbitrary path. No full text claim or page citation is fabricated when a PDF is unavailable.

### Evidence

Fields: id, paper_id, claim, excerpt (short verified quote), page (one-based PDF page index or null for abstract), evidence_type (full_text or abstract), strength (limited, moderate, strong or uncertain), limitation (nullable string). Evidence strength is a model assessment, not a guarantee of scientific truth. Source link and title are obtained from the associated paper record. Exact excerpt/page validation is performed server-side; unsupported claims are not published as verified. Abstract-only material is labelled.

### Briefing — GET /api/briefings/{id}

Fields: id, run_id, mode, topic, created_at, title, summary, findings (array of objects with text and evidence_ids), evidence (array of Evidence plus associated source title and source_url), comparisons (array; empty if not implemented), limitations (array of strings), paper_ids (array of strings). Comparison fields: classification (corroboration, apparent_tension, non_comparable or uncertain), text, evidence_ids (array), caveat. Do not present apparent tension as proven contradiction. V2 adds discovery_ids and lens_ids (arrays of IDs, empty when none). List items may omit findings, evidence and comparisons. Reports are immutable published versions, not dynamically fabricated by UI. If Markdown is later supported, sanitise output and disable raw HTML.

### Settings

GET returns topic (string), keywords (array of strings), interval_seconds (integer), lookback_days (integer), max_candidates (integer), max_papers (integer), mode and configured_sources (array). Display read-only initially. P1 PUT accepts only topic, keywords, interval_seconds and lookback_days, with backend-validated length and range limits; omitted fields retain current values. No arbitrary source URLs, model identifiers, credentials or budget changes via UI. Changes affect subsequent runs only; return 409 if a run is active rather than altering its immutable profile. Return updated Settings. Topic is 1–300 characters; keywords are at most 12 non-empty strings of at most 100 characters each; interval_seconds is at least 10 and lookback_days is 1–365. Default profile and budgets follow CONFIGURATION_PLAN.md. Settings.topic is the monitoring topic, distinct from profile.problem.statement (the problem to investigate). Settings.keywords and profile.interests are separate inputs. The immutable run snapshot records both. V2 GET also returns llm_provider (gemini or deepseek), llm_model (string or null) and serendipity_enabled (boolean); these are read-only. Never expose keys or allow credential changes through the UI.

## V2 interdisciplinary data contracts

### Researcher profile — GET and PUT /api/profile

A single local researcher profile for the MVP. No login, personal identifier or automatic expertise inference. GET returns the Profile object, initialised with empty domains/interests and null problem if no profile has been saved. PUT is a full replacement of editable fields; the server assigns revision and updated_at. Reject unknown request fields. Return 409 RUN_ACTIVE while a run is queued, running or stopping. The supervisor serialises profile writes with run acceptance. Subsequent runs use the saved revision; existing reports do not change.

| Field | Type / semantics |
|---|---|
| domains | array of DomainExpertise; 0–20 entries, unique case-insensitive domain names |
| interests | array of strings; 0–12 entries, each 1–100 characters |
| problem | ResearchProblem or null |
| revision | non-negative integer; server-owned, starts at 0 and increments on update |
| updated_at | UTC timestamp; server-owned |

DomainExpertise: domain (1–100 characters), level (unfamiliar, beginner, intermediate, advanced, expert). Unlisted domains have unknown familiarity, not automatically unfamiliar. ResearchProblem: statement (1–1500 characters), objectives and constraints (arrays of up to 8 strings each, each 1–300 characters). Strip surrounding whitespace and reject empty strings. All three editable keys are required on PUT. Domains and interests can be empty. No problem means topic-based monitoring; problem-specific lenses may be empty. The profile uses self-reported expertise, not inferred mastery. Do not request personal identifiers, confidential unpublished data or medical records; external queries and LLM calls use only necessary non-sensitive research context.

Illustrative PUT request (mock, not evidence):

```json
{
  "domains": [
    {"domain": "Biology", "level": "expert"},
    {"domain": "Physics", "level": "beginner"},
    {"domain": "Mathematics", "level": "intermediate"}
  ],
  "interests": ["Antibiotic resistance"],
  "problem": {
    "statement": "How can the spread of antibiotic resistance be modelled?",
    "objectives": ["Identify alternative research methods"],
    "constraints": ["Use publicly available literature"]
  }
}
```

### Discovery — GET /api/discoveries and /api/discoveries/{id}

| Field | Type / semantics |
|---|---|
| id, run_id | opaque strings |
| mode | fixture or live |
| created_at | UTC timestamp |
| title, concept, domain | strings |
| summary, relevance_reason | strings |
| novelty_basis | unfamiliar_in_profile, absent_from_library or unknown |
| score | 0–1 heuristic ranking, not probability of correctness |
| evidence_ids | non-empty array of verified Evidence IDs |
| bridges | array of KnowledgeBridge objects |
| limitations | array of strings |

Novelty is relative to the profile and library, not a claim of scientific originality or proof of what the researcher knows. A published discovery must cite verified evidence; no result is preferable to an unsupported result. Detail returns all fields plus evidence (array of Evidence with source_title and source_url). List returns all fields except evidence; bridges may be omitted on lists. Deduplicate equivalent discoveries within a run and avoid republishing unchanged discoveries for the same profile/mode. No arbitrary source URLs or citations generated by the model become published references without server-side validation.

### KnowledgeBridge — embedded in Discovery or InterdisciplinaryLens

Fields: id, familiar_domain, familiar_concept, unfamiliar_domain, unfamiliar_concept, mapping (array of objects with familiar and unfamiliar strings; at least one), explanation, relationship_type (established_relationship, analogy or hypothesis), limitations (non-empty array of strings), evidence_ids (non-empty array of verified Evidence IDs). The cited evidence supports the underlying concepts; an analogy or hypothesis must not be presented as established merely because its source concepts are verified. An established relationship requires evidence supporting the relationship itself. Only use a familiar anchor supported by the profile (intermediate or higher); if none is available, omit bridges. Limitations explain where transfer breaks down. No separate bridge endpoint in P0.

### InterdisciplinaryLens — GET /api/lenses and /api/lenses/{id}

| Field | Type / semantics |
|---|---|
| id, run_id | opaque strings |
| mode | fixture or live |
| created_at | UTC timestamp |
| title | string |
| disciplines | array of at least two distinct discipline names |
| problem_component | string; aspect of the research problem addressed |
| rationale, potential_application | strings |
| score | 0–1 heuristic, not probability of success |
| score_breakdown | object with relevance, evidence_strength, complementarity, feasibility, accessibility; each 0–1 |
| evidence_ids | non-empty array of verified Evidence IDs |
| bridges | array of KnowledgeBridge objects |
| limitations | non-empty array of strings |
| pathway | ResearchPathway or null |

Rank using 0.30 relevance + 0.25 evidence_strength + 0.20 complementarity + 0.15 feasibility + 0.10 accessibility; backend computes the weighted score. Scores are qualitative assessments and must not be presented as success probabilities. Recommend at most the configured lens limit per run. Include the primary relevant expert discipline when available and another complementary discipline. Detail returns all fields plus evidence (array of Evidence with source_title and source_url). List returns all fields except evidence; bridges and pathway may be omitted. No problem-specific recommendation is published without a problem statement and verified evidence. Distinguish supporting evidence from the proposed application. A plausible combination is not a demonstrated solution.

### ResearchPathway — embedded in a lens

Fields: research_question (string), hypothesis (string or null), methods (array of strings), required_data (array of strings), required_expertise (array of strings), evaluation_criteria (array of strings), limitations (non-empty array of strings), evidence_ids (non-empty array of verified Evidence IDs). A pathway is a proposed investigation, not an executed experiment or validated scientific conclusion. Produce at most one detailed pathway per initial run, when sufficient evidence exists. Indicate specialist collaboration when required. Pathway can be null for other lenses. The frontend displays null as 'No detailed pathway available', not an invented one.

### Publication and interaction semantics

A scheduled or manual run performs bounded direct and exploratory searches, validates supporting evidence, generates bridges/lenses when justified and publishes results without mid-run approval. User selection of a lens opens its already published detail; a separate deeper-investigation operation is P1 and has no endpoint in v2. Do not implement it as a fake button or send selections to /api/runs/start. All references must resolve to verified evidence in the same mode; nested evidence references must be included in the detail's evidence array. Evidence validation establishes excerpt fidelity and source identity, not scientific truth. Preserve the original supervisor-owned publication/cancellation arbitration. A cancelled run cannot publish new results after cancellation wins; previously committed publications remain intact. Provider errors or lack of evidence may produce partial/failed runs or an honestly empty result. Do not insert mock content into live mode.

## Error contract

All non-success JSON responses have an error object with code (stable uppercase string), message (safe human-readable string), retryable (boolean) and optional field_errors (array of field/message objects). HTTP 400 invalid request, 403 policy blocked, 404 missing record, 409 state conflict, 422 validation failed, 429 rate limited, 500 internal error, 503 service unavailable. No stack traces, secrets or provider raw errors. The frontend must handle network failure and non-JSON responses too. Never show success solely because a request was sent. A run failure is represented in its run record and events, not by an HTTP error on a successful GET.

## Live monitoring (SSE)

GET /api/events returns text/event-stream. Each durable event has a globally increasing event_id for replay, plus run_id (nullable for supervisor events), sequence (per-run increasing integer or null), timestamp, mode (nullable for supervisor events), type, phase (nullable), tool (nullable), outcome, message, duration_ms (nullable), estimated_cost_usd (nullable), reason_code (nullable) and safe input/output references or summaries (nullable). Event types: run_started, phase_changed, tool_started, tool_finished, decision, retry, policy_blocked, budget_update, publication, stop_requested, worker_stopped, run_finished and scheduler_changed. Outcomes: pending, ok, skipped, blocked, error, cancelled or info. Heartbeats are comments, not audit records. SSE id equals event_id; event name is radar_event. Event data is the redacted JSON event. Audit GET returns the same durable shapes, optionally filtered by run_id; never returns hidden reasoning or credentials.

Reconnect uses Last-Event-ID, or explicit after_id query on initial connection. If history is unavailable, send a reset_required event; client refreshes status and history before reconnecting. On initial load, obtain snapshot and connect with a cursor (or replay and deduplicate) to avoid missing transitions. Do not assume sequence IDs are contiguous after filtering. Use event_id to deduplicate. Show disconnected/stale state if the connection drops; refresh status and use bounded polling as fallback. Terminal run events trigger refresh of status, library, discoveries, lenses and reports. FE handles new phase names and unknown future phase labels safely. Stop control remains usable even when SSE is disconnected, provided the REST API responds.

## Integration acceptance criteria

- Frontend shows empty, loading, running, partial, failed, cancelled and offline states without fake results.
- A scheduled run emits events from trigger to real persistence and verified terminal status.
- A stop request visibly transitions through stopping to confirmed cancellation, pauses future runs and prevents later publication by that worker.
- Reconnect does not duplicate events; no stale event overwrites a newer supervisor snapshot.
- Fixture mode is visibly marked in all run, dashboard and report views. Fixture inputs created after kickoff are for tests, not misrepresented as live evidence.
- All buttons use actual endpoints in the integrated app. Optional endpoints may be absent if cut; the frontend hides or disables the corresponding feature.
- Profile changes affect subsequent runs only; malformed profiles are rejected and unknown familiarity is not labelled unfamiliar.
- A discovery or lens detail resolves all cited evidence; bridges distinguish analogy, hypothesis and established relationships. Empty recommendations and null pathways are valid.
- Initial exploration and publication finish without a lens-selection click. Scores display as heuristic relevance, not confidence or success probability.
- Fixture publications never enter live library or discovery results.
- BE implements core endpoints first, FE implements all API calls through api.js. Both review any schema change before integration. Verify the final OpenAPI spec and update this draft after implementation.