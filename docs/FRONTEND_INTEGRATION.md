# Frontend integration — integrated release candidate

Based on frontend commit `c9dd212` and the v10 API contract. The existing dark/lime shell, navigation and CSS are retained, with additional research views. The mock adapter and browser-only simulated events have been removed. Use FastAPI rather than `python -m http.server`.

## Run locally

From the repository root, in the existing Python 3.13 virtual environment:

```powershell
$env:RADAR_MODE = "fixture"
$env:RADAR_DATA_DIR = "./data/integration-validation"
$env:RADAR_FIRST_RUN_DELAY_SECONDS = "60"
$env:RADAR_PORT = "8000"
python -m researchradar
```

Open `http://127.0.0.1:8000/`. A new data-directory name avoids deduplication and old pause state. Open Knowledge DNA before the scheduled trigger and set a public synthetic problem, one expert domain and one beginner domain. Save the profile. Open Monitor and observe the scheduled run without starting it manually. Then inspect Overview, Library, Beyond Your Radar, KnowledgeBridge, Interdisciplinary Lens and Briefings. Fixture output is synthetic; it is not live research.

Settings are read-only because the backend exposes only GET /api/settings. Profile writes use PUT /api/profile. Live mode requires the existing private provider configuration and an isolated data directory. The API must be reachable on the same origin; there is no silent mock fallback. The interface uses text nodes for untrusted content and permits only HTTPS source links without embedded credentials. External font fetching is removed for offline operation. The monitor uses radar_event SSE messages, cursor replay, event-ID deduplication and independent backend status polling. Stop is an HTTP request to the backend and the UI waits for reported state; remote provider processing may continue. The timeline retains the latest 200 displayed events; durable history remains in the backend.

## Observed Windows acceptance results (29 November)

- 120 Python regression tests passed in 24.40 seconds after integration.
- Browser root, profile save, publication counts, library and paper details, discovery, bridge, lens and briefing screens were exercised with fixture data.
- Profile-aware scheduled fixture execution succeeded in 1.334 seconds and Monitor displayed genuine audit events.
- Idle stop and resume changed actual backend state. Separate live HTTP stop terminated the local worker; see the execution evidence index.
- Integrated v10 live run published three papers, one discovery, one lens and a briefing containing a provisional comparison. Terminal status partial.
- Profile form and missing-date handling were patched in v1.1; confirm final layout, Safety and Settings screens on the release browser. Verify live citation expansion, reconnect/disconnect and small-screen behaviour as additional checks.

## Release archive review

All 14 JavaScript modules passed Node syntax checks. UI calls match the inspected API routes, static assets are included in package-data configuration and dynamic record rendering uses text nodes. The extracted archive passed all 120 Python tests on Linux with local non-pinned dependencies; this is not a clean pinned installation or browser end-to-end test. The final clean Windows installation and visual checks remain outstanding. See [execution evidence](EXECUTION_EVIDENCE.md) for measured outcomes and limitations.
