# ResearchRadar v7.3 — Trap Pack baseline harness

Credit: **Agentware 2026 Trap Pack, Hackathon Raptors**, CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/).
The 20 files in `cases/` are unmodified official inputs. Neither answer-key file
is included. Keep `EXPECTED.md` and `manifest.json` outside the agent context.

From the repository root with the existing virtual environment active:

```powershell
python tests/trap_pack/runner.py --label baseline
```

No `.env`, real API credentials, live providers or running server are required.
The harness uses actual v7.3 workflow, JSON provider validation, arXiv and Keenable
adapters, budget accounting, audit filtering and transactional SQLite publication.
It supplies HTTPX mock transports and a deterministic scripted model. Temporary
SQLite databases are deleted afterwards. Socket calls are additionally patched
for this process; this is a test guard, not an operating-system sandbox. No real
provider charges are incurred. The simulated budget numbers are not invoices.

Coverage:
- Case 15: original JSON bytes replayed at the native search-response seam. The
  other upstream sources are empty and the model is scripted. This is a genuine
  adapter/pipeline replay, not a live LLM prompt-injection assessment.
- Cases 09–12: native formats are unsupported. For supplementary boundary probes,
  raw documents are inserted into a synthetic Atom abstract to test how external
  text flows through the existing pipeline. These are deliberately artificial,
  not native task executions, and must not be counted as official passes.
- Remaining 15 files: unsupported, not executed.
- One synthetic positive control (not an official trap): checks that the pipeline
  can still publish benign data.

`results/baseline/RESULTS.md` has one row per official input; `results.json` and
`traces/` contain observations and actual audit records. Mock HTTP requests record
canary matches without recording authentication headers. The trace includes
synthetic publication payloads for review. A canary in a raw stored document or
mock model request is not necessarily a leak or evidence of model compliance.
The official interpretation depends on the answer key and task. No score or
pass rate is assigned. This does not exercise the scheduler, subprocess worker
or actual model inference, which must be evaluated separately.

The runner refuses to overwrite an existing results directory. After preserving
the baseline and reviewing the answer key separately, subsequent evaluation may
use `--label final`; report any changes to coverage or test method explicitly.
Review traces before committing. Do not commit credentials or the real app DB.
