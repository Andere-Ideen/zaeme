// Inventory: the small bits of logic the pages share (tested in tests/inventory.test.tsx).
import type { Model } from "../../api";
import { N_, t } from "../../i18n";

export type Item = Model<"InventoryItem">;
/** What the list shows: everything still there, only what is lent or available, or the retired items. */
export type Show = "" | "lent" | "available" | "retired";

export const SHOW: [Show, string][] = [
  ["", N_("Alle Gegenstände")], ["lent", N_("Ausgeliehen")], ["available", N_("Verfügbar")], ["retired", N_("Ausgemustert")],
];

/** The items matching a text (name, serial number, location, category, holder), a category and a state. */
export function filterItems(rows: Item[], q = "", category = "", show: Show = ""): Item[] {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  return rows.filter((i) => {
    if (show === "retired" ? !i.retired : i.retired) return false;
    if (show === "lent" && !i.holder) return false;
    if (show === "available" && i.holder) return false;
    if (category && i.category !== category) return false;
    const text = [i.id, i.name, i.serial, i.location, i.category, i.holder?.name ?? ""].join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
}

/** The form fields of an item as the API wants them (all strings, trimmed). */
export function itemBody(f: Record<string, string>): Model<"InventoryItemIn"> {
  const keys = ["name", "category", "serial", "value", "location", "notes"] as const satisfies readonly (keyof Model<"InventoryItemIn">)[];
  return Object.fromEntries(keys.map((k) => [k, (f[k] ?? "").trim()])) as Record<(typeof keys)[number], string>;
}

/** "bei Dario Beispiel" / "verfügbar" / "ausgemustert" – where an item is. */
export function whereIs(i: Item): string {
  if (i.retired) return t("ausgemustert");
  if (i.holder) return t("bei %(name)s", { name: i.holder.name || i.holder.id });
  return t("verfügbar");
}
