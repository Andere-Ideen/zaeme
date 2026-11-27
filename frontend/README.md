# Zäme frontend

Single-page app (Solid 2, TypeScript, Vite) on the Zäme JSON API.

```bash
npm install
npm run dev        # http://localhost:5173, proxies /api to http://127.0.0.1:8000 (ZAEME_API=… to change)
npm run typecheck
npm test           # vitest
npm run i18n       # every UI text needs fr + en in src/locale/
npm run build      # dist/, served by Caddy in production (see Caddyfile)
```

The API must run next to it: `zaeme serve <data dir>` (see the [project README](../README.md)).
Architecture notes: [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).
