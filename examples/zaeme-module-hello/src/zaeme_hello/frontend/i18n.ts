// The module's own t / tHtml: its catalogs (locale/*.json) first, then Zäme's, then German.
import { translator } from "zaeme";

export const { t, tHtml, catalogs } = translator(
  import.meta.glob<Record<string, string>>("./locale/*.json", { eager: true, import: "default" }),
);
