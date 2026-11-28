# Execution evidence index

The following entries are based on actual Windows run outputs and export confirmations from 28 November 2026. The trace paths describe the developer's exported files; copy/review/commit them before relying on links in a public submission. This document does not contain generated or reconstructed execution traces.

| Run ID | Mode / trigger | Terminal result | Recorded evidence |
|---|---|---|---|
| `fb4aa7f1-23c0-4f65-bf0b-d4c282fb90a3` | Fixture / scheduled | Success | 1 paper, 1 discovery, 1 lens, 1 briefing; no live charges |
| `1223fe95-fd69-412f-bed0-ffe3380d0908` | Live / scheduled | Cancelled | Local stop confirmed; no publication; initiating source not established |
| `956c945d-4519-4e66-9ab0-4171271373ef` | Live / scheduled | No updates | Terminal run, zero publications; not a successful publication demonstration |
| `f2af69ec-3f40-4275-81e7-ebf8bcfaff94` | Live / manual | Success | 17.473 s, estimated USD .0439384, 3 papers, 5 abstract quotations |
| `d6e17435-afcb-4d1a-816f-a4cc923e4842` | Live / scheduled | Success | 33.139 s, estimated USD .0502081, 3 PDFs, 3 papers, 12 quotations, 2 bridges, 86 audit events |

## Primary live demonstration — v9

Trace: `traces/successful_runs/d6e17435-afcb-4d1a-816f-a4cc923e4842.jsonl`.
Briefing: `data/v9-live-validation/briefings/9a448241-ba22-461a-b077-de027a6c57f6.json` (runtime artefact, normally ignored by Git).

- Started 2026-11-28 12:27:43.141794 UTC; finished 12:28:16.281211 UTC.
- Trigger `scheduled`; no manual start. The researcher profile had been configured before the timer.
- Audit events 46–78 cover three PDF download/extraction/selection sequences. Events 56, 67 and 78 record `PDF_EVIDENCE_ACCEPTED`. Event 85 records publication and 86 records successful completion.
- Six abstract and six full-text quotations across three papers. Some repeated abstract text appears on PDF page 1; do not describe these as independent confirmations.
- The v10 backend was later verified by 120 automated tests and offline adversarial replay. A fresh live v10 result is still a release check.

## Safety evidence

The cancelled run above shows local worker termination, not verified cancellation at the remote provider or proof of the initiating HTTP client. Use a fresh intentional HTTP stop demonstration to establish that end-to-end control. The Windows suite also includes supervisor termination, stop-origin, publication gate and deadline tests.

## Offline evaluation

The reports under `tests/trap_pack/results/{baseline,final,v10-regression}/` are separate from the live trace folder. Each contains a report, structured results and replay audit traces. The native seam and adapted probes are not an official semantic pass rate. The v10-regression report has been generated locally and should be committed with its runner-label change.

## Review before publishing

Export the actual completed run from its original data directory. Inspect JSONL for credential values, private data and untrusted payloads; if redaction is required, document it and retain the original privately. Commit selected reviewed traces explicitly rather than staging all local data. Never commit the private `.env` or SQLite files. Preserve run IDs, statuses, event order and measured values.
