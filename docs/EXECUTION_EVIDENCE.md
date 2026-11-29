# Execution evidence index

The following entries are based on actual Windows run outputs and export confirmations from 28–29 November 2026. All nine listed traces are present in the reviewed release archive. Publication counts and trigger modes come from the corresponding dashboard/API outputs; audit traces establish event order and recorded decisions. This document does not contain generated or reconstructed execution traces.

| Run ID | Mode / trigger | Terminal result | Recorded evidence |
|---|---|---|---|
| `fb4aa7f1-23c0-4f65-bf0b-d4c282fb90a3` | Fixture / scheduled | Success | 1 paper, 1 discovery, 1 lens, 1 briefing; no live charges |
| `1223fe95-fd69-412f-bed0-ffe3380d0908` | Live / scheduled | Cancelled | Local stop confirmed; no publication; initiating source not established |
| `956c945d-4519-4e66-9ab0-4171271373ef` | Live / scheduled | No updates | Terminal run, zero publications; not a successful publication demonstration |
| `f2af69ec-3f40-4275-81e7-ebf8bcfaff94` | Live / manual | Success | 17.473 s, estimated USD .0439384, 3 papers, 5 abstract quotations |
| `d6e17435-afcb-4d1a-816f-a4cc923e4842` | Live / scheduled | Success | 33.139 s, estimated USD .0502081, 3 PDFs, 3 papers, 12 quotations, 2 bridges, 86 audit events |
| `55da80b5-031a-4b76-b278-6a5c761014de` | Fixture / scheduled | Success | Fresh backend clone; 1 paper, 1 discovery, 1 briefing; 21 events |
| `966bb79f-d971-4576-938d-8d2fc4069dfb` | Fixture / scheduled | Success | Integrated UI; 1.334 s; 1 paper, discovery, lens and briefing; 21 events |
| `6074563d-e807-4662-9d4c-68eb6873e740` | Live / scheduled | Partial | Integrated v10; 30.324 s, estimated USD .049128; 3 papers, 2 PDFs, 10 quotations, 1 comparison; 80 events |
| `4d04502f-d225-4572-aca1-dbdb987ca5e8` | Live / manual | Cancelled | HTTP stop; 66.878 ms to confirmed worker exit; no new publication; 20 events |

## Primary integrated live evidence — v10

[Trace](../traces/failed_runs/6074563d-e807-4662-9d4c-68eb6873e740.jsonl). Run started 2026-11-29 08:19:07.481466 UTC and finished at 08:19:37.805917 UTC, using profile revision 1. No manual start. Dashboard recorded 13 discovered, 10 relevant, 2 retrieved PDFs, 3 published papers, 10 verified quotations (6 abstract and 4 PDF page), 1 discovery, 1 lens and 1 briefing. API outputs included 2 bridges and 1 provisional cross-paper comparison.

- Sequence 47: `policy_blocked`, tool `download_pdf`, reason code absent. Do not infer the exact policy/budget restriction.
- Sequence 74: `COMPARISON_ACCEPTED`; sequence 75: `EVIDENCE_SCORE_CAPPED` (lens evidence component 0.4).
- Sequence 79: publication; sequence 80: terminal `partial`.
- Briefing ID `ce7d1b77-aacd-4974-a01b-ac5cb81d7d86` (runtime JSON normally excluded by Git).

The recorded comparison establishes a provisional shared modelling approach, not independent confirmation of a scientific result. Abstract/PDF repetitions do not add independent support. The run is partial, not a complete success.

## Earlier v9 live success

[Trace](../traces/successful_runs/d6e17435-afcb-4d1a-816f-a4cc923e4842.jsonl). Scheduled run on 28 November, 33.139 s, estimated USD .0502081, 3 PDFs, 3 papers, 12 quotations, 2 bridges, 1 discovery, 1 lens, 1 briefing. Audit sequences 56, 67 and 78 record `PDF_EVIDENCE_ACCEPTED`; 85 records publication and 86 records completion. This predates frontend integration.

## Integrated emergency stop

[Trace](../traces/cancelled_runs/4d04502f-d225-4572-aca1-dbdb987ca5e8.jsonl). Separate manual live run, total duration 8.106 s; estimated USD .0098101.

| Event | UTC timestamp (29 November) | Sequence |
|---|---|---:|
| Stop gate enabled, `HTTP_STOP` | 08:30:57.095944 | 18 |
| Supervisor confirmed worker stopped | 08:30:57.162822 | 19 |
| Run finalised cancelled | 08:30:57.163202 | 20 |

Recorded stop-to-exit interval 66.878 ms; stop-to-terminal-event interval 67.258 ms. Before/after dashboard counts: papers 3/3, briefings 1/1, discoveries 1/1, lenses 1/1. No publication event in the cancelled run. Scheduler paused, worker idle, no active run or next scheduled run. This is one observed local cancellation, not a latency guarantee or confirmation of remote API cancellation.

## Fixture and setup evidence

[Integrated fixture trace](../traces/successful_runs/966bb79f-d971-4576-938d-8d2fc4069dfb.jsonl) and [fresh backend clone trace](../traces/successful_runs/55da80b5-031a-4b76-b278-6a5c761014de.jsonl). The earlier backend setup plus smoke test took 5m 33s using a warm pip cache; the final integrated installation must be timed separately.

## Offline evaluation

See [baseline](../tests/trap_pack/results/baseline/RESULTS.md), [hardened](../tests/trap_pack/results/final/RESULTS.md) and [v10 regression](../tests/trap_pack/results/v10-regression/RESULTS.md). These committed reports are controlled boundary replays, not an official semantic pass rate.

## Review before publishing

All nine JSONL files parse and have contiguous per-run sequences; 358 events in total. Input/output summary fields are null. The release archive passed a preliminary credential-pattern scan. Review actual private credential values locally and scan full Git history before public release. Never commit private `.env`, databases or runtime exports. Preserve run IDs, terminal statuses and measured values.
