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

On macOS/Linux, use `python3.13 -m venv .venv`, `source .venv/bin/activate`, `cp .env.example .env` and `export` for the corresponding environment variables. Use a fresh data-directory name for a fresh evaluation; never overwrite an existing research library. A fresh Windows clone and virtual environment at commit `663c909` completed setup and the fixture smoke test in **5 minutes 33 seconds** with a warm pip cache. All 120 tests subsequently passed in 24.89 seconds. This benchmark predates frontend integration.

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The API is also available through [Swagger UI](http://127.0.0.1:8000/docs). The incoming static frontend is currently a mock-only preview, not a connected agent interface. Use Swagger or the API to inspect actual backend runs until UI integration is validated. A browser display of mock data does not establish backend execution.

For a complete fixture profile and autonomous run walkthrough, follow [Quick start and validation](docs/QUICKSTART.md). A short independent diagnostic is also available with `python -m researchradar.tools.smoke` (temporary database; manual diagnostic, not a scheduler demonstration).

## Frontend preview — illustrative data only

The frontend uses vanilla HTML, CSS and JavaScript. To preview it independently of the backend, serve only the static directory on a separate loopback port:

```powershell
python -m http.server 8002 --bind 127.0.0.1 --directory src/researchradar/web/static
```

Open [http://127.0.0.1:8002](http://127.0.0.1:8002). This is a mock preview; its sample records, simulated monitor events and browser-local settings are not evidence of real research, backend safety enforcement or persisted agent state. Do not serve the repository root, which may contain a private `.env` and local databases. The preview command is adapted from the frontend contributor's README; its operation and the connected interface still require integration testing.

See [design system](docs/DESIGN_SYSTEM.md) and [demonstration plan](docs/DEMO_PLAN.md). The final submitted demonstration must show a genuine backend run.

## Live research

Set `RADAR_MODE=live` in your private `.env` or process environment. Supply `GEMINI_API_KEY` and `KEENABLE_API_KEY`. The demonstrated Gemini model is `gemini-3.5-flash-lite`; the alternate DeepSeek configuration requires its own supported model and key and has not been live-validated in this project. Never commit `.env`. Use a public, non-sensitive research profile: live queries and selected source passages may be sent to the configured services.

The default limits include 6 search calls, 12 model calls, 3 selected papers, a 180-second run deadline, a cumulative 10 MiB PDF allowance and an estimated USD 0.25 spending cap per run. The cap is a local estimate, not a provider invoice or guarantee against external charges. See `.env.example` for actual configuration.

## Observed results

A scheduled live execution on 28 November 2026, using v9, completed in **33.139 seconds** at an estimated **USD 0.0502081**, without a manual start request after setup.

| Result | Count |
|---|---:|
| Discovered / relevant candidates | 13 / 10 |
| Retrieved PDFs / published papers | 3 / 3 |
| Verified abstract / PDF page quotations | 6 / 6 |
| Discoveries / interdisciplinary lenses | 1 / 1 |
| KnowledgeBridge mappings | 2 |
| Published briefings | 1 |
| Persistent audit events | 86 |

The topic was modelling the spread of antibiotic resistance. The agent proposed mathematical network models as possible transferable methods, not validated microbiological solutions. Quotations are verified for source fidelity, not scientific truth; repeated passages are not independent findings.

The v10 backend adds provisional cross-paper comparisons, conservative evidence-score caps and normalised duplicate-passage filtering. **120 automated tests passed on Windows in 26.63 seconds**. Live v10 synthesis and connected frontend behaviour still require release validation; the live figures above describe v9, not v10.

## Testing and safety

```powershell
python -m pytest tests/ -v
```

The suite includes scheduler and process cancellation, persistence, event replay, budgets, source admission, PDF verification and cross-paper synthesis tests. If pytest is not installed in the environment, install `pytest` and `pytest-asyncio` before running it.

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
