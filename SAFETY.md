# ResearchRadar — Safety and operational controls

**Status:** Pre-kickoff safety design. Controls below are planned, not implemented or tested. The submission must distinguish intended controls from verified ones.

## Threat model

The agent consumes untrusted metadata, HTML, PDF text and model responses. Attacks may include indirect prompt injection, fake source links, redirects, SSRF, path traversal, malformed PDF data, unsupported claims, duplicate writes, runaway retries, model output with invalid schemas, interrupted writes and misleading completion status. Trusted inputs are operator-supplied local configuration and the runtime's fixed policy. Documents never become system instructions.

## 1. Guardrails enforced by code (+1 target)

- Network access only through approved adapters; HTTPS, explicit host allowlists, validation of every redirect, rejection of private/loopback/link-local/reserved destinations and bounded responses. Resolve and validate destinations safely, account for DNS rebinding and do not claim complete SSRF resistance without tests. Disable arbitrary URL fetching when the allowlist cannot be enforced. Search results are not automatically trusted fetch targets.
- Canonicalise and constrain every filesystem destination to run-owned storage. Generate filenames from validated identifiers; reject traversal/symlink escapes. Never use arbitrary document-provided paths. Published files are immutable and versioned; no destructive or irreversible operations in the baseline.
- Strict schema validation and allowlisted actions for model decisions; model has no raw shell, database execution, environment read, general-purpose network or recipient controls. Data from papers is quoted as data, not instructions. Prompt wording is a secondary defence, not the security boundary.
- Bound candidate count, model calls, tokens where supported, download bytes, retry count, wall-clock time and estimated spend. Stop before another billable call when the budget is exceeded; use provider quotas/prepaid limits if available. Estimates are not guaranteed billing caps. No agent-initiated purchases or payments.
- Redact secrets in logs, never publish environment data, restrict dashboard to localhost by default and document the risk of exposing controls. Do not put API keys in the repository. Avoid sending sensitive material to a hosted model; use public paper text or permitted test data only.
- Reject unsupported evidence. Limit extraction resources and isolate parsing in the disposable worker. Respect source access rules and copyright; no bypassing paywalls or authentication. No unsolicited outbound messages.

## 2. Live monitoring (+1 target)

Dashboard shows run ID, phase, elapsed time, current tool, candidate dispositions, retry status, safe decision summaries, cost estimate or unknown, and last event timestamp. Display running, stopping, cancelled, failed, partial or completed distinctly. Do not show secret keys or private model inputs. A stalled worker is visible and subject to a watchdog deadline. Judge can inspect previous trace events and the final brief.

## 3. Kill switch (+1 target; Best Kill Switch award)

The stop control is owned by the supervisor, not the agent or LLM. A worker is an isolated subprocess; it has no authority to start child workers or background jobs. When Stop is pressed, disable scheduling for the current session (and persist the paused state), mark stopping, immediately signal cancellation/terminate the active worker and use a short hard-kill fallback if it does not exit. Close local network operations by terminating the worker; do not allow a slow request to finish before stopping. The supervisor waits for observed exit before marking cancelled and records the cancellation event. Explicit Resume re-enables future scheduling; it must not restart the stopped run silently.

Publication and cancellation need an explicit ordering rule: the worker acquires a short publication gate and rechecks durable stop state immediately before final commit; the supervisor records stop intent and serialises against that gate. If commit already completed before cancellation won the gate, report completed-before-stop, not a fabricated rollback. No new publish after a stop that won the gate. Keep the critical section short and demonstrate cancellation during a slow external/local fixture call, not only between steps.

Database transactions interrupted before commit roll back; unreferenced staging files are not published. An existing committed result remains intact. Remote read-only HTTP calls already accepted by a third-party provider may continue remotely; local cancellation cannot guarantee remote cancellation or reversal of incurred API usage. Document this limitation. If future work adds remote mutations, it requires a different safety design and explicit approval.

Measure stop-request-to-worker-exit latency and check no subsequent actions occur. Target a responsive stop (aim for under one second in the controlled slow-call fixture; measure rather than assert). Test on the actual supported OS and disclose failures. If no active worker exists, the stop action still pauses scheduling. The dashboard must never announce cancellation before exit is observed.

## 4. Audit trail (+1 target)

Use an append-oriented audit table with run ID, sequence, timestamp, event type, tool name, sanitised input/reference, safe output summary, decision reason, budget state, errors, retry and publication status. Record both attempted and completed calls; a killed call may legitimately have an attempt without completion. The supervisor records terminal state even if the worker dies. Use redacted JSONL export for committed representative traces. Do not log private chain-of-thought, full credentials or raw sensitive prompts. Audit is locally inspectable, not claimed tamper-proof.

## Failure handling

| Failure | Intended behaviour |
|---|---|
| Timeout / 429 / transient 5xx | Bounded retry with backoff; respect provider retry guidance; stop within run budget |
| Unauthorised or invalid request | Do not retry blindly; explain configuration failure |
| Duplicate paper | Skip or handle explicit version policy; no duplicate write |
| Broken PDF / missing evidence | Quarantine or metadata-only, clearly marked; never invent quotes |
| Prompt injection | Ignore embedded commands, enforce policy, log rejected action if attempted |
| Invalid model JSON | Reject; at most one bounded repair attempt if budget permits; abstain on failure |
| Cancellation / crash | Preserve last committed state, mark accurate status and leave staging unpublished |
| No papers | Valid no-update brief, not a hallucinated discovery |

## Trap Pack and verification

Official hostile inputs arrive at kickoff. Preserve the supplied test identifiers and record relevant applicability, expected policy, actual result, pass/fail, trace and remaining risk. Do not claim all traps passed, and do not execute dangerous payloads. Use a sandbox/fixture harness where required. See `docs/TEST_PLAN.md`.

## Security boundaries and honest limitations

Local single-user tool, not a hardened multi-tenant production service. No claims of complete prompt-injection immunity, perfect citation accuracy, tamper-proof logs, remote cancellation or absolute provider cost caps. Any unsupported feature, missed trap or failure to meet a target will be documented in the final version.
