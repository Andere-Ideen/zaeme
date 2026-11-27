// The frontends of the external modules (docs/MODULES-AUTHORS.md): copied
// into src/modules/external/<key>/ before the build (`zaeme modules frontend`), collected here
// with Vite's import.meta.glob, and bundled with the app (same origin, CSP unchanged). Core
// renders a module's routes and slot entries only while the module is on (session.modules).
import type { Component } from "solid-js";
import type { RouteDefinition } from "@solidjs/router";
import { lang, translateWith } from "./i18n";
import { API_VERSION, type FrontendModule } from "./moduleTypes";

export type { FrontendModule } from "./moduleTypes";

type Glob = Record<string, { default: FrontendModule }>;

/** The modules of a glob result, checked: the key must match the folder and the API version fit. */
export function collect(glob: Glob): FrontendModule[] {
  const out: FrontendModule[] = [];
  for (const [path, mod] of Object.entries(glob)) {
    const folder = /\/external\/([^/]+)\/index\.tsx$/.exec(path)?.[1];
    const m = mod.default;
    const [major, minor] = m?.api ?? API_VERSION;
    if (!m || (folder && m.key !== folder) || major !== API_VERSION[0] || minor > API_VERSION[1]) {
      console.error(`Zäme: module frontend ${path} ignored (key or API version does not fit)`);
      continue;
    }
    out.push(m);
  }
  return out.sort((a, b) => a.key.localeCompare(b.key));
}

let registered: FrontendModule[] = collect(
  import.meta.glob<{ default: FrontendModule }>("./modules/external/*/index.tsx", { eager: true }),
);

/** The external modules compiled into this build. */
export function externalModules(): FrontendModule[] {
  return registered;
}

/** For tests: replace the compiled-in modules (returns the previous list). */
export function setExternalModules(mods: FrontendModule[]): FrontendModule[] {
  const before = registered;
  registered = mods;
  return before;
}

/** A text of a module in the current language: its catalogs first, then core's. */
export function moduleText(m: FrontendModule, msg: string): string {
  return translateWith(m.catalogs, lang(), msg);
}

/**
 * The routes of the modules, each wrapped by `wrap(key, component)` (the module gate and an error
 * boundary). A route outside `/<key>` is left out, so a module can't take over a core page.
 */
export function moduleRoutes(mods: FrontendModule[], wrap: (key: string, c: Component) => Component): RouteDefinition[] {
  return mods.flatMap((m) => (m.routes ?? [])
    .filter((r) => r.path === `/${m.key}` || r.path.startsWith(`/${m.key}/`))
    .map((r) => ({ path: r.path, component: wrap(m.key, r.component) })));
}
