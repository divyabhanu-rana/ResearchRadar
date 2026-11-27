# Configuration contract — draft only

Not a functioning `.env.example`. Names/defaults are proposals; align them with implemented behaviour after kickoff.

| Proposed variable | Proposed default / rule |
|---|---|
| RADAR_MODE | fixture; live explicitly selected |
| RADAR_TOPIC | retrieval-augmented generation and LLM evaluation |
| RADAR_INTERVAL_SECONDS | 86400 for normal use; short explicit fixture/demo interval |
| RADAR_FIRST_RUN_DELAY_SECONDS | 5 for demo profile; configurable |
| RADAR_LOOKBACK_DAYS | 14; persist last successful search cursor where supported, with overlap |
| RADAR_MAX_CANDIDATES | 10 |
| RADAR_MAX_PAPERS | 3 for demo; configurable |
| RADAR_MAX_SEARCH_CALLS | 3 |
| RADAR_MAX_MODEL_CALLS | 8 |
| RADAR_MAX_PDF_BYTES | 10485760 (10 MiB) per paper |
| RADAR_HTTP_TIMEOUT_SECONDS | 20 per operation; enforce total run deadline |
| RADAR_RUN_TIMEOUT_SECONDS | 180 for demo; tune using measured provider latency |
| RADAR_MAX_RETRIES | 2 additional attempts for eligible transient failures |
| RADAR_DATA_DIR | ./data; constrain to trusted local storage |
| RADAR_HOST | 127.0.0.1 |
| RADAR_PORT | 8000 |
| RADAR_MAX_ESTIMATED_COST_USD | 0.25 proposed live-run cap; actual pricing and provider quotas must be verified |
| GEMINI_API_KEY | blank in example; required only for chosen live provider |
| GEMINI_MODEL | exact supported model ID to confirm during implementation |
| KEENABLE_API_KEY | blank; optional integration only |

Fixture mode has no network calls or keys. Live mode fails configuration validation if required keys, model identifier, budget information or source policy are missing. Never silently switch a failed live run to a fixture run or label fixture output as live. No paid subscriptions or payments initiated by the agent.

Use a trusted source allowlist inside code/config, not model-generated hostnames. Do not expose secrets in dashboard output or traces. Validate ranges and reject zero/unbounded limits. If scheduler is paused by stop, persist that pause until explicit resume. Exact model pricing, rate limits and source retrieval rules need verification against current provider docs; no such claims are made here.
