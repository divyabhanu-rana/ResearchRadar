# Quick start and release validation

Follow the installation steps in the root README. Use a fresh directory for each isolated diagnostic. Do not run two servers on the same port or two supervisors against the same database.

## Key-free scheduled fixture run (Windows PowerShell)

Prepare the following profile command in a second terminal before launching the server. Start the server with fixture mode, `RADAR_FIRST_RUN_DELAY_SECONDS=60 (increase it if entering the profile manually)` and a fresh `RADAR_DATA_DIR`, then execute the profile request promptly before the timer fires. Keep the server terminal running throughout the test.

```powershell
$base = 'http://127.0.0.1:8000'
$profile = @{
  domains = @(
    @{domain='Biology';level='expert'},
    @{domain='Physics';level='beginner'}
  )
  interests = @('Antibiotic resistance','Microbiology')
  problem = @{
    statement='How can the spread of antibiotic resistance be modelled?'
    objectives=@('Identify interdisciplinary research methods')
    constraints=@('Use publicly available scientific literature')
  }
} | ConvertTo-Json -Depth 10
Invoke-RestMethod "$base/api/profile" -Method Put -ContentType 'application/json' -Body $profile
Invoke-RestMethod "$base/api/status"
```

Do not call manual start when testing scheduled autonomy. After the timer, poll the dashboard until a terminal run appears. This loop is bounded; a timeout means inspect status/audit rather than assume success.

```powershell
for ($i=0; $i -lt 90; $i++) {
  $d = Invoke-RestMethod "$base/api/dashboard"
  $r = $d.latest_run
  if ($r.id -and $r.status -in @('success','partial','failed','cancelled','no_updates')) {
    $d | ConvertTo-Json -Depth 20
    break
  }
  Start-Sleep -Seconds 3
}
Invoke-RestMethod "$base/api/papers" | ConvertTo-Json -Depth 20
Invoke-RestMethod "$base/api/discoveries" | ConvertTo-Json -Depth 20
Invoke-RestMethod "$base/api/lenses" | ConvertTo-Json -Depth 20
```

Check mode, scheduled trigger, publication and briefing ID. Fixture records are synthetic; label them as such. For a live diagnostic use a distinct fresh data directory and private credentials, with the same profile. Do not present fixture data as live. If the scheduler is paused, use explicit resume or a new empty diagnostic directory; resume uses the configured interval rather than the startup delay.

## Inspect and export

```powershell
$rid = (Invoke-RestMethod "$base/api/dashboard").latest_run.id
(Invoke-RestMethod "$base/api/audit?run_id=$rid&limit=100").items |
  Sort-Object event_id | Select-Object event_id,type,phase,tool,outcome,reason_code
# In the export terminal, set RADAR_MODE and RADAR_DATA_DIR to the server's values first.
python -m researchradar.tools.export_run --run-id $rid
```

For full-text evidence, inspect `evidence_type=full_text` and a non-null one-based physical page. `pdf_available=false` is intentional: original PDFs are not stored locally. Cost values are estimates.

## Release checks (record actual outcomes, not anticipated passes)

- Fresh clone of the intended public release commit: time environment creation, package installation and fixture startup; target under 15 minutes. Check Python version and editable package location.
- Install pinned test dependencies with `python -m pip install -e ".[dev]"`, then run `python -m pytest tests/ -v`. Integrated Windows checkpoint: 120 passed in 24.40 seconds. Repeat on the fresh release checkout.
- Existing Trap Pack reports are immutable. The runner refuses to overwrite result directories. The committed v10 regression uses `--label v10-regression`; use a fresh label in the runner for any further replay and preserve prior reports.
- Confirm browser root loads the actual frontend, real API counts and all evidence references, not hard-coded mock values. Check SSE reconnect, empty/error states and escape untrusted content.
- The integrated scheduled live v10 run and HTTP stop are already recorded in [Execution evidence](EXECUTION_EVIDENCE.md). For the video, record genuine execution; if a fresh live run is needed, record actual results, comparison output (may be empty), cap enforcement and full-text evidence. Do not force a fabricated comparison.
- The active-run stop has been verified. If repeating for the video, use a separate clearly labelled run, observe confirmed local termination and no new publication. Keep the scheduler paused unless another run is intended.
- Review traces, history, licence, third-party attribution and repository visibility before submission. Test the clone URL from a logged-out environment and verify the demo video's access settings.
