import { defineConfig } from "vitest/config";
import solid from "@solidjs/vite-plugin";

const here = (path: string) => decodeURIComponent(new URL(path, import.meta.url).pathname);   // the folder may contain spaces

// In development the API runs separately (`zaeme serve`); Vite proxies it so the app and the
// API share one origin, exactly like behind Caddy in production.
const api = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env.ZAEME_API ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [solid()],
  // external modules (src/modules/external/<key>/) import the frontend surface as "zaeme"; one copy
  // of Solid for all, also for a module linked from its own repository (`zaeme modules frontend --link`)
  resolve: {
    alias: { "zaeme/testing": here("./tests/helpers.tsx"), zaeme: here("./src/plugin-api.ts") },
    preserveSymlinks: true,
    dedupe: ["solid-js", "@solidjs/router", "@solidjs/web"],
  },
  server: {
    port: 5173,
    proxy: { "/api": api, "/healthz": api },
  },
  // The French, Italian and English catalogs (~65 kB each) are bundled so that switching the
  // language is instant; that puts the one chunk just above Vite's 500 kB warning (160 kB gzipped).
  build: { target: "es2022", sourcemap: true, chunkSizeWarningLimit: 650 },
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.{ts,tsx}", "src/modules/external/*/tests/**/*.test.{ts,tsx}"],
  },
});
