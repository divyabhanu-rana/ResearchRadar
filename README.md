# ResearchRadar

**Discover beyond your expertise. Think beyond your discipline.**

Agentware 2026 · T3 — Research & Study

ResearchRadar is a scheduled research agent that finds academic literature, verifies source quotations and proposes connections across disciplines. It works from a saved researcher profile rather than requiring a fresh prompt for every research session. Its outputs are a persistent research library, evidence-linked discoveries, research pathways and a briefing that can be inspected after the agent finishes.

## Four complementary capabilities

| Capability | What it does |
|---|---|
| Research Engine | Searches arXiv and Keenable, ranks candidates, deduplicates papers and extracts verified abstract and PDF page quotations. |
| Serendipity Engine | Explores a bounded cross-disciplinary search direction and surfaces potentially useful concepts beyond the stated interests. |
| KnowledgeBridge | Explains a concept through a declared familiar domain, with explicit mappings, evidence references and limitations. |
| Interdisciplinary Lens | Proposes a ranked combination of disciplines, a research question, methods, data requirements and evaluation criteria. |

These are capabilities within one bounded workflow, not four independently autonomous agents. Cross-paper comparisons are optional and can be omitted when evidence is insufficient.

## Quick start — no API keys required

Use Python 3.13 (development verified on Windows with 3.13.14). Run from the repository root. The fixture path uses local synthetic research data and deterministic model responses; it performs real local publication but makes no live provider calls.

```powershell
git clone https://github.com/divyabhanu-rana/ResearchRadar.git
cd ResearchRadar
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
Copy-Item .env.example .env
$env:RADAR_MODE = "fixture"
$env:RADAR_DATA_DIR = "./data/judge-fixture"
$env:RADAR_FIRST_RUN_DELAY_SECONDS = "60"
python -m researchradar
```

On macOS/Linux, use `python3.13 -m venv .venv`, `source .venv/bin/activate`, `cp .env.example .env` and `export` for the corresponding environment variables. Use a fresh data-directory name for a fresh evaluation; never overwrite an existing research library. The final integrated release candidate at commit `0da0369` completed a fresh Windows clone, virtual environment setup, installation with development dependencies and fixture smoke test in **2 minutes 9.859 seconds** with a warm pip cache. All 120 tests subsequently passed in 22.75 seconds. The earlier backend-only benchmark at commit `663c909` was 5 minutes 33 seconds with cached dependencies.

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) for the integrated application, or [Swagger UI](http://127.0.0.1:8000/docs) for the API. No Node.js installation, separate frontend server or API keys are needed in fixture mode.

Open Knowledge DNA, save a public research problem and declared expertise before the startup timer expires, then open Monitor. Let the scheduler start the run without clicking Start research. Inspect the library, discoveries, KnowledgeBridge, lenses and briefings after publication. If the timer expires before saving, use a fresh data directory and restart with a longer delay. See [Quick start and validation](docs/QUICKSTART.md) for a reproducible profile and API commands. The independent `python -m researchradar.tools.smoke` diagnostic is not a scheduler demonstration.

## Integrated frontend

The vanilla HTML, CSS and JavaScript interface communicates with the same-origin FastAPI service. It displays real backend records and replayable SSE events. Knowledge DNA is editable; runtime settings are read-only. The mode indicator distinguishes LIVE (external provider calls), FIXTURE (synthetic research inputs with real local execution) and DISCONNECTED (backend unavailable). There is no silent mock fallback. Use `python -m researchradar`, not a standalone static-file server. Never expose the repository root or the private `.env` over HTTP.

See [frontend integration](docs/FRONTEND_INTEGRATION.md), [design system](docs/DESIGN_SYSTEM.md) and [demonstration plan](docs/DEMO_PLAN.md).

## Live research

Set `RADAR_MODE=live` in your private `.env` or process environment. Supply `GEMINI_API_KEY` and `KEENABLE_API_KEY`. The demonstrated Gemini model is `gemini-3.5-flash-lite`; the alternate DeepSeek configuration requires its own supported model and key and has not been live-validated in this project. Never commit `.env`. Use a public, non-sensitive research profile: live queries and selected source passages may be sent to the configured services.

The default limits include 6 search calls, 12 model calls, 3 selected papers, a 180-second run deadline, a cumulative 10 MiB PDF allowance and an estimated USD 0.25 spending cap per run. The cap is a local estimate, not a provider invoice or guarantee against external charges. See `.env.example` for actual configuration.

## Observed results

On 29 November 2026, the integrated v10 application ran unattended from a saved researcher profile about modelling antibiotic resistance. It completed in **30.324 seconds** at an estimated **USD 0.049128**. Its terminal status was `partial`: a PDF download was blocked by policy or budget (exact reason not recorded), but valid evidence and linked research outputs were published.

| Result | Integrated v10 |
|---|---:|
| Discovered / relevant candidates | 13 / 10 |
| Retrieved PDFs / published papers | 2 / 3 |
| Verified abstract / PDF page quotations | 6 / 4 |
| Discoveries / interdisciplinary lenses | 1 / 1 |
| KnowledgeBridge mappings | 2 |
| Provisional cross-paper comparisons | 1 |
| Published briefings | 1 |
| Audit events | 80 |

The agent proposed network-physics approaches as hypotheses, not validated microbiological solutions. The comparison links two distinct papers and identifies methodological similarities with caveats. The lens scored 0.7325; its evidence-strength component was capped at 0.4. Both acceptance and score capping appear in the live audit trace. Repeated abstract and PDF passages are not independent findings.

A separate live manual run was cancelled by HTTP emergency stop. The recorded stop-to-confirmed-worker-exit interval was **66.878 ms** (one observation), with no new publication and all four previous publication counts unchanged. Already transmitted remote requests may still finish. See [execution evidence](docs/EXECUTION_EVIDENCE.md) and [safety](SAFETY.md).

The earlier v9 scheduled live success completed in 33.139 seconds at an estimated USD 0.0502081, with three PDFs, three papers and 12 quotation records. These are separate runs, not a controlled performance benchmark. A profile-aware integrated fixture run completed in 1.334 seconds at zero estimated provider cost, with one paper, discovery, lens and briefing.

**120 tests passed on Windows in 24.40 seconds after frontend integration.** The extracted release candidate also passed 120 tests in 15.66 seconds on Linux with locally available dependency versions differing from the pins. This is not a clean pinned installation benchmark.

### Final release validation — 29 November 2026

- Fresh integrated installation and smoke test: **129.859 seconds** on Windows with Python 3.13.14, using cached dependencies. Development dependencies were included and `pip check` reported no broken requirements.
- Automated regression tests: **120/120 passed** in 22.75 seconds in the fresh environment.
- All ten frontend screens visually inspected, including the corrected Knowledge DNA layout and appropriate empty states for KnowledgeBridge and Interdisciplinary Lens. A scheduled fixture execution completed and published records in the fresh installation.
- Gitleaks v8.30.1: **24 commits scanned** across locally available Git references, covering approximately 1.77 MB in 432 ms, with no detected credential leaks (exit code 0).
- Sensitive-file history inspection found only `.env.example`. The private `.env` file is ignored and untracked.

The installation benchmark excludes subsequent regression testing and browser startup. Automated credential scanning reduces exposure risk but does not guarantee the absence of every possible secret. Final public repository accessibility remains to be verified.

## Testing and safety

```powershell
python -m pytest tests/ -v
```

The suite includes scheduler and process cancellation, persistence, event replay, budgets, source admission, PDF verification and cross-paper synthesis tests. Install the pinned development dependencies first with `python -m pip install -e ".[dev]"`.

The offline Agentware Trap Pack evaluation uses actual pipeline code with mocked HTTP and scripted model responses. Four adapted research probes produced publications at baseline and none after hardening; the benign synthetic control continued to publish. The v10 offline regression reproduced those results. One native search-adapter replay produced no updates. Fifteen other inputs were unsupported and not executed. These are boundary observations, not an official pass rate or proof of live model resistance.

- [Baseline report](tests/trap_pack/results/baseline/RESULTS.md)
- [Hardened report](tests/trap_pack/results/final/RESULTS.md)
- [v10 regression report](tests/trap_pack/results/v10-regression/RESULTS.md)
- [Safety policy](SAFETY.md) and [agent architecture](AGENT.md)
- [API contract](docs/API_CONTRACT.md), [PDF evidence](docs/PDF_EVIDENCE.md) and [research synthesis](docs/RESEARCH_SYNTHESIS.md)
- [Execution evidence index](docs/EXECUTION_EVIDENCE.md)

## Limitations

Coverage is restricted to supported academic sources. Preprints may be unreviewed, the agent can miss relevant research and analogy is not proof. Page evidence uses extracted text, not an independent assessment of the paper. PDFs are not retained for local download. Guardrails are conservative heuristics, not complete prompt-injection protection. Local cancellation kills the worker and prevents subsequent publication; already transmitted requests may still be processed remotely. The application is a local single-user prototype, not a hardened multi-tenant service.

## Repository and credit

Python · FastAPI · SQLite · HTTPX · Pydantic · pypdf · Uvicorn · pytest.

See `LICENSE` for the repository licence. Agentware 2026 Trap Pack inputs are credited to Hackathon Raptors, CC BY 4.0. Original planning documents under `docs/` describe pre-kickoff intentions; the implementation documentation above supersedes their proposed commands and features.
