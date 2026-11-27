// The frontend half of the stable surface for external modules, imported as `zaeme`
// (alias in tsconfig.json and vite.config.ts). A module's frontend may import only this,
// `zaeme/testing` (its tests), solid-js, @solidjs/router, @solidjs/web and its own files
// (scripts/check-modules.mjs). Same API_VERSION as the backend's zaeme.module_api.
import { lang, N_, translateWith, escapeHtml, type Catalogs, type Params } from "./i18n";

export { API_VERSION, defineModule } from "./moduleTypes";
export type {
  DashboardCard, FrontendModule, HelpCard, MemberSection, MenuEntry, MenuSection, ModuleRoute, SettingsSection,
} from "./moduleTypes";
export { ApiError, checked, fields, formData, typedApi, url } from "./api";
export { useData } from "./data";
export { flash, flashError } from "./flash";
export { can, has, session, user } from "./session";
export { Amount, StatusBadge, useAction, useSubmit } from "./components/ui";
export { useTitle } from "./title";
export { date as fmtDate, money as fmtMoney, today } from "./format";
export { N_ };
export type { Catalogs, Params };

/**
 * A module's own `t` / `tHtml` from its catalogs (`import.meta.glob("./locale/*.json", { eager: true,
 * import: "default" })`): its texts first, then core's, then German; reactive on the language.
 */
export function translator(files: Record<string, Record<string, string>>) {
  const catalogs: Catalogs = {};
  for (const [path, cat] of Object.entries(files)) {
    const code = /([a-z]{2})\.json$/.exec(path)?.[1];
    if (code) catalogs[code] = cat;
  }
  const t = (msg: string, params?: Params) => translateWith(catalogs, lang(), msg, params);
  const tHtml = (msg: string, params?: Params) => {
    const safe: Params = {};
    for (const [k, v] of Object.entries(params ?? {})) safe[k] = escapeHtml(String(v ?? ""));
    return t(msg, safe);
  };
  return { t, tHtml, catalogs };
}
