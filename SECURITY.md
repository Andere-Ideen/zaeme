# Security

Zäme holds member data and bookkeeping of associations, so security problems matter.

## Reporting a problem

Please do **not** open a public issue. Open a **confidential issue** in this project (*Issues → New
issue*, tick *This issue is confidential*): only the maintainers see it. Describe what you found,
how to reproduce it and which version you used (*Help → About Zäme* shows it).

You get an answer within a week. Once a fix is released, the release notes in
[CHANGELOG.md](CHANGELOG.md) mention it, with your name if you wish.

## Supported versions

Fixes go into the newest release. Operators should update to it; see
[docs/HOSTING.md](docs/HOSTING.md) for updating an installation.

## What is in scope

The API (`backend/`), the worker, the SPA (`frontend/`), the Docker setup and the default
configuration. Problems that need an administrator's own misconfiguration (for example a public
instance without `ZAEME_BASE_URL` behind an untrusted proxy) are welcome as hardening ideas, but
are not treated as vulnerabilities.
