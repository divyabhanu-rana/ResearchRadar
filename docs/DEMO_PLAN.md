# Demo plan — maximum 3 minutes

Draft storyboard, not a recorded demonstration. Actual sequence/timings depend on measured live latency. Do not hardcode output or use prerecorded activity as if it were live.

## Primary unattended run

Configure a narrow profile and bounded run before recording, with existing library entries clearly identified if comparison is shown. Schedule a run to trigger shortly after recording starts. Use genuine live discovery and retrieval, not fixture results presented as live. Choose a narrow query with a measured runtime; reduce candidate count rather than edit out task execution. Use a single continuous view from trigger to result, no keyboard/mouse intervention during the run. If the live workflow cannot finish within the video limit, simplify the workflow and retest rather than claim a fake success.

| Video segment | Intended content |
|---|---|
| 0:00–0:15 | Problem, one-line pitch, saved profile, dashboard and existing library count |
| 0:15–1:50 | Scheduled trigger; real tool calls, filtering, retrieval, evidence validation and publication; no manual input |
| 1:50–2:15 | Show completed run, persisted library, reading brief, source/evidence references and trace |
| 2:15–2:45 | Separate labelled safety run with a slow fixture tool; click Stop, show observed worker exit, paused schedule and no new publication |
| 2:45–3:00 | Clean setup path, public repo and honest limits; show real measured results only |

The first run must finish before any manual stop demonstration. If time is tight, preserve the complete primary run and keep the stop segment short, or simplify the primary run after measuring it. The stop scenario should be clearly identified as a separate controlled test, not part of the unattended task. A fixture run may use real local actions but must be labelled as fixture mode. All video content must be accessible to judges without login.

## Pre-recording checks

Confirm actual schedule, provider budget, live source availability, evidence references, dashboard status and no secrets on screen. Verify output from a fresh run and note the run ID. Test video link and actual duration after recording. Include the relevant genuine trace(s) and final demo URL in README.

## Separate frontend preview — not submission evidence

1. Open the static UI and point out the persistent **MOCK MODE · Illustrative data** label.
2. Show the Overview topic, sample counts, paper preview, and activity.
3. Start the local Monitor simulation; explain that it creates browser-only events and does not contact sources or control a backend agent.
4. Search, filter, and sort the sample Library records, then inspect a paper detail and mock evidence.
5. Open a sample briefing, review the illustrative findings and citation layout, and use the print view.
6. Show the Safety screen's explicit statement that backend enforcement is disconnected.
7. Edit Settings, save the browser-local preview, and refresh to see that local mock preferences persist.

All records and events in this demo are illustrative. No research was retrieved, verified, or processed by an agent. Do not present sample claims as research findings.

## Integration acceptance checks

Before recording the primary run, connect the UI to the implemented API contract and verify backend-confirmed status, researcher profile, library, discoveries, bridges, lenses, briefings, SSE events and stop/resume controls. Keep a deterministic fixture path clearly labelled; distinguish fixture execution from browser-only simulation and live execution. On API failure, report disconnection rather than silently substituting illustrative research or simulated stop confirmation. Verify the app starts with the documented command and the indicator reflects actual API mode. Do not present this preview as a completed autonomous run.
