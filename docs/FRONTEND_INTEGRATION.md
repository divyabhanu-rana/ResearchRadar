# Frontend integration — validation candidate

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

## Local acceptance checklist

- [ ] `python -m pytest tests/ -v` (expected at least 120 tests)
- [ ] Initial mode and all empty states accurately reflect backend data
- [ ] Profile persists after reload; edit conflict while a run is active is reported
- [ ] Real scheduled fixture execution publishes a briefing, paper, discovery and lens with the populated profile
- [ ] Monitor shows actual events, cost and terminal status
- [ ] Source links, evidence IDs and page numbers display correctly
- [ ] Stop and resume work; separately verify cancellation during an active run
- [ ] Disconnect backend: no simulated result or fabricated execution is displayed
- [ ] Live v10 run, comparisons (if supported by evidence) and actual kill-switch demonstration
- [ ] Update README and demo plan to replace the old static mock-preview instructions once integration passes

## Validation performed during patch preparation

All JavaScript modules passed Node syntax checks. The reconstructed v10 API and real spawned worker were exercised in fixture mode using a test settings namespace (not the repository's production Settings class, which was unavailable). Actual HTTP checks passed for HTML/static asset serving, profile update, successful worker publication, paper/discovery/lens/briefing detail evidence, SSE replay and idle pause/resume with paused-start rejection. This is not a browser end-to-end pass: Chromium navigation was blocked by the environment's policy. The complete Windows test suite, real browser UI, active-run cancellation and live v10 validation remain release checks.
