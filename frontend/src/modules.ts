// Optional modules (see docs/ARCHITECTURE.md): the dependency check the server makes, done
// before saving so the board gets the explanation at once.
import type { Model } from "./api";
import { t } from "./i18n";

export type ModuleRef = Model<"KeyLabel">;
/** A module as the admin page shows it (GET /api/admin/modules). */
export type ModuleInfo = Model<"ModuleInfo">;

/** Why this selection can't be saved, or "" when it can. Dependencies are never switched silently. */
export function selectionProblem(on: Set<string>, modules: ModuleInfo[]): string {
  for (const m of modules) {
    if (!on.has(m.key)) continue;
    const missing = m.requires.find((r) => !on.has(r.key));
    if (missing) {
      return t("%(module)s braucht %(required)s. Bitte zuerst %(required)s einschalten.",
        { module: m.label, required: missing.label });
    }
  }
  return "";
}
