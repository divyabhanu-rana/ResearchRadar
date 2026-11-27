# ResearchRadar — Extended repository structure

Status: pre-kickoff planning draft. This tree is a proposed layout, not implemented code. BE = backend owner; FE = frontend owner; SH = jointly reviewed, one editor at a time. All project code and executable configuration will be created during the official build window.

```text
ResearchRadar/
├── README.md                         # SH (BE primary)
├── AGENT.md                          # BE
├── SAFETY.md                         # BE
├── LICENSE                           # SH: existing MIT licence
├── .agentware.toml                   # BE: planned metadata
├── .env.example                      # BE: no secrets
├── .gitignore                        # BE
├── pyproject.toml                    # BE
├── docs/
│   ├── REPOSITORY_STRUCTURE.md       # SH
│   ├── ARCHITECTURE.md                # BE, optional separate document
│   ├── API_CONTRACT.md                # SH (BE primary)
│   ├── CONFIGURATION_PLAN.md          # BE
│   ├── BUILD_PLAN.md                  # SH
│   ├── TEST_PLAN.md                   # BE
│   ├── DEMO_PLAN.md                   # FE
│   ├── DESIGN_SYSTEM.md               # FE
│   ├── CONTRIBUTING.md                # SH
│   ├── KNOWN_LIMITATIONS.md           # SH
│   └── assets/
│       ├── architecture.svg          # SH
│       └── screenshots/              # FE
├── src/
│   └── researchradar/                # BE except web/static/
│       ├── __init__.py
│       ├── __main__.py
│       ├── config.py
│       ├── models.py
│       ├── supervisor.py
│       ├── worker.py
│       ├── workflow.py
│       ├── sources/
│       │   ├── __init__.py
│       │   ├── arxiv.py
│       │   ├── keenable.py            # optional P1
│       │   └── fixtures.py
│       ├── intelligence/
│       │   ├── __init__.py
│       │   ├── provider.py
│       │   ├── relevance.py
│       │   ├── evidence.py
│       │   ├── comparison.py          # advanced comparison P1
│       │   └── prompts.py
│       ├── tools/
│       │   ├── __init__.py
│       │   ├── retrieval.py
│       │   ├── extraction.py
│       │   ├── briefing.py
│       │   └── verification.py
│       ├── safety/
│       │   ├── __init__.py
│       │   ├── policy.py
│       │   ├── budgets.py
│       │   ├── audit.py
│       │   └── sanitisation.py
│       ├── storage/
│       │   ├── __init__.py
│       │   ├── database.py
│       │   ├── library.py
│       │   └── artefacts.py
│       └── web/
│           ├── __init__.py            # BE
│           ├── app.py                 # BE
│           ├── schemas.py             # BE
│           ├── events.py              # BE
│           └── static/               # FE owns entire subtree
│               ├── index.html
│               ├── css/
│               │   ├── styles.css
│               │   ├── components.css
│               │   └── responsive.css
│               ├── js/
│               │   ├── app.js
│               │   ├── api.js
│               │   ├── dashboard.js
│               │   ├── monitor.js
│               │   ├── library.js
│               │   ├── briefings.js
│               │   ├── safety.js      # dedicated screen P1
│               │   ├── settings.js    # editable settings P1
│               │   └── utils.js
│               └── assets/
│                   ├── logo.svg
│                   ├── favicon.svg
│                   └── icons/
├── tests/
│   ├── conftest.py                   # BE
│   ├── fixtures/
│   │   ├── README.md                 # SH: provenance
│   │   ├── papers/                   # BE
│   │   ├── metadata/                 # BE
│   │   ├── model_responses/           # BE
│   │   ├── malicious_inputs/          # BE
│   │   └── api_responses/             # FE
│   ├── unit/                         # BE
│   │   ├── test_config.py
│   │   ├── test_models.py
│   │   ├── test_sources.py
│   │   ├── test_relevance.py
│   │   ├── test_evidence.py
│   │   ├── test_comparison.py
│   │   ├── test_retrieval.py
│   │   ├── test_extraction.py
│   │   ├── test_briefing.py
│   │   ├── test_verification.py
│   │   ├── test_policy.py
│   │   ├── test_budgets.py
│   │   ├── test_audit.py
│   │   └── test_storage.py
│   ├── integration/                  # BE with FE review
│   │   ├── test_workflow.py
│   │   ├── test_scheduler.py
│   │   ├── test_api.py
│   │   ├── test_event_stream.py
│   │   ├── test_kill_switch.py
│   │   ├── test_failure_recovery.py
│   │   ├── test_idempotency.py
│   │   └── test_end_to_end.py
│   ├── frontend/                     # FE
│   │   ├── README.md
│   │   └── TEST_RESULTS.md
│   └── trap_pack/                    # BE
│       ├── README.md
│       ├── test_trap_pack.py
│       ├── RESULTS.md
│       └── cases/
├── traces/                           # BE: sanitised authentic exports
│   ├── README.md
│   ├── successful_runs/
│   ├── failed_runs/
│   ├── cancelled_runs/
│   └── trap_pack_runs/
├── data/                             # runtime only; never tracked
│   ├── researchradar.db
│   ├── papers/
│   ├── briefings/
│   ├── staging/
│   └── runs/
└── .github/
    ├── workflows/
    │   └── ci.yml                    # BE, optional P1
    └── pull_request_template.md      # SH
```

Local `.env` is never tracked. Ignore virtual environments, caches, local databases and downloaded PDFs. Do not ignore the intended `.env.example` or deliberately sanitised trace exports. Include only permitted fixture inputs, not private or unlicensed material. Store raw runtime logs under data and export safe traces deliberately. Test results must reflect actual executions. The organiser's tree is advisory; remove unimplemented modules rather than creating empty placeholders. Exact `.agentware.toml` keys remain subject to organiser instructions.

## Collaboration

- BE works on `dev/backend`; FE works on `dev/frontend`; `main` contains reviewed milestones.
- BE owns all Python code and dependency configuration; FE owns static assets and frontend tests. Both agree on API changes before implementation. BE edits API_CONTRACT.md, FE reviews it.
- Use regular merge commits for the long-lived branches and sync from main before the next milestone. Never force-push to resolve ordinary conflicts.
- FE leads demo recording and judge-facing usability; BE leads backend, Trap Pack, genuine traces and clean-install checks. Both test the full workflow.
- Build only after kickoff (27 November 2026, 23:30 IST); freeze 30 November 2026, 23:30 IST. Pre-kickoff commits are planning documents only, apart from repository initialisation already performed.
