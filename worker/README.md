# Zäme worker

Runs next to the API on the same data volume and does the work that must not happen inside a web
request:

| Job | When | What |
|---|---|---|
| `push` | after every commit (when auto-push is on), retried with backoff | `git push` to the backup remote |
| `housekeeping` | hourly | finalise resignations whose date has passed, remove bank uploads older than 7 days, prune old job files |
| `push-retry` | every 15 minutes | queue a new `push` if the last one failed |

Jobs are JSON files in `<data_dir>/.zaeme/jobs/` (see `zaeme.core.jobs`), so no Redis or database
is needed. The worker reads the same configuration as the API (`config.yaml`, `.env`, `ZAEME_*`).

```bash
zaeme-worker            # run forever
zaeme-worker --once     # run what is due and stop (cron, tests)
```
