# Zäme worker

The Python package `zaeme_worker` runs next to the API on the same data directory and does what
must not happen inside a web request. Jobs are files in `<data_dir>/.zaeme/jobs/`, so no Redis or
database is needed; it reads the same configuration as the API.

The core jobs:

| Job | When | What |
|---|---|---|
| `push` | after every commit (with auto-push on), retried with backoff | `git push` to the backup remote |
| `push-retry` | every 15 minutes | queue a new `push` if the last one failed |
| `housekeeping` | hourly | finalise resignations whose date has passed, remove old bank uploads and job files |

Each module brings its own jobs (e-mail, archiving PDFs, sync); its README lists them.

```bash
zaeme-worker [DATA_DIR]     # run forever
zaeme-worker --once         # run what is due and stop (cron, tests)
zaeme-worker --health       # healthcheck for the container
```

More: [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) (worker and jobs).
