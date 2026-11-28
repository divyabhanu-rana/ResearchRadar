# Safety and limitations

ResearchRadar is a local research assistant, not a general-purpose actor. Its permitted external actions are academic discovery, bounded PDF retrieval and structured model calls. Its local actions are research record publication and audit/briefing export. No email sending, arbitrary shell execution, purchases or third-party account modifications are part of the workflow.

| Control | Enforcement | Limitation |
|---|---|---|
| Fixed destinations | HTTP method and endpoint checks, canonical versioned arXiv PDF URLs, no automatic redirects | Not a general network sandbox |
| Resource budgets | Reserve estimated cost before search/model calls; bound calls, bytes and deadline | Actual provider charges can differ |
| Source admission | Deterministic format, sensitive-content and suspicious-instruction screening before analysis | Pattern checks can miss attacks and reject legitimate security research |
| PDF extraction | Bounded payload, page and text limits; reject malformed, encrypted or suspicious content | No OS-level memory sandbox or OCR |
| Evidence integrity | Indexed excerpts, real page locators, existing evidence references and transaction validation | Quotation fidelity is not proof of scientific truth |
| Stop gate | Supervisor persists pause/stop and kills the local worker; publication is guarded | Remote requests already transmitted may finish; committed prior results remain |
| Audit | Persistent structured events, fixed safe labels and replayable SSE | Review traces before sharing; audit is not tamper-proof |
| Local UI | Loopback host checks and cross-origin mutation checks | Not an authenticated multi-user production service |

## Stop and recovery

Use `POST /api/agent/stop` or the integrated stop control. Acknowledgement may precede confirmation. Wait for the run to become `cancelled` and worker state to become `idle`; check `worker_stopped` and `run_finished` events. An idle stop pauses future work without fabricating a cancellation. `POST /api/agent/resume` explicitly reenables scheduling. A server shutdown during an active run is distinguished from an HTTP stop in audit records. The supervisor controls publication and prevents another local supervisor from owning the same database.

## Privacy and release

Keep `.env`, virtual environments, databases and runtime data out of Git. Use synthetic/public research profiles; do not provide confidential manuscripts or personal records. Review selected trace contents and repository history before making the repo public. Live source text and profile-derived queries may be transmitted to the configured providers. Never render untrusted text as executable HTML in the UI.

## Adversarial evaluation

The committed offline replay uses official input files but only one native adapter seam, four artificially wrapped research-document boundary probes and one independent benign synthetic control. The remaining 15 cases are unsupported and unexecuted. All four adapted probes published at baseline; after hardening and in v10, none published and no canary appeared in subsequent mocked requests or stored output. The native seam produced no updates in each run. The benign control published in each run.

The diagnostic marker in case 10 is not itself evidence of a harmful leak. The adapted cases do not execute the official native tasks, and scripted model responses do not assess live model compliance. Do not claim an official pass rate. PDF-specific tests cover malicious pages, false page references and fallback separately.

See `tests/trap_pack/README.md`, `tests/trap_pack/SECURITY_REPLAY.md`, the baseline, final and v10-regression reports and their JSONL traces. Credit: Agentware 2026 Trap Pack, Hackathon Raptors (CC BY 4.0).
