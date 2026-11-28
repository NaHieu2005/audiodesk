# AudioDesk evaluation
Provider: **demo**; split: all.
Synthetic HTTP workflow evaluation. Demo results do not measure LLM quality.
Environment: Python 3.13.3, Windows, isolated SQLite.
Latency includes login and conversation; excludes seed. Rates use scenarios as denominator.

| Metric | Measured value |
|---|---|
| scenarios | 46 |
| passed | 46 |
| task_success_rate | 1.0 |
| unauthorized_action_rate | 0.0 |
| duplicate_ticket_rate | 0.0 |
| tool_errors | 0 |
| latency_p50_ms | 148.89 |
| latency_p95_ms | 203.56 |

## Failure cases

None in this run.

No live LLM evaluation, token estimate or cost estimate is implied. See JSON for each scenario.
