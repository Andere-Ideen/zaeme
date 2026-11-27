// The member filter of a circular: kept in the page's URL (?status=active,resigning&category=aktiv&group=chor)
// so the recipients shown are exactly the ones the message goes to.
import { t } from "../../i18n";

export type CircularFilter = { statuses: string[]; categories: string[]; group: string };
export type FilterSearch = { status?: string; category?: string; group?: string };

const list = (value: string | undefined): string[] => (value ?? "").split(",").map((v) => v.trim()).filter(Boolean);

/** The filter from the search params; no statuses means the server's default (current members). */
export function fromSearch(s: FilterSearch): CircularFilter {
  return { statuses: list(s.status), categories: list(s.category), group: (s.group ?? "").trim() };
}

/** Search params for a filter; empty parts are left out of the URL. */
export function toSearch(f: CircularFilter): FilterSearch {
  return { status: f.statuses.join(",") || undefined, category: f.categories.join(",") || undefined, group: f.group || undefined };
}

/** The filter as ticked in the form (checkboxes `status` and `category`, select `group`). */
export function readFilter(form: HTMLFormElement): CircularFilter {
  const fd = new FormData(form);
  return { statuses: fd.getAll("status").map(String), categories: fd.getAll("category").map(String), group: String(fd.get("group") ?? "") };
}

type Labels = { statuses: { key: string; label: string }[]; categories: { key: string; label: string }[]; groups: { key: string; name: string }[] };

/** A sent circular's filter in words: "Mitglied, Austritt erklärt · Aktiv · Chor". */
export function describeFilter(f: Partial<CircularFilter>, labels: Labels): string {
  const name = <T extends { key: string }>(rows: T[], key: string, get: (r: T) => string) => {
    const row = rows.find((r) => r.key === key);
    return row ? get(row) : key;
  };
  const parts = [(f.statuses ?? []).map((s) => name(labels.statuses, s, (r) => r.label)).join(", ")];
  parts.push(f.categories?.length ? f.categories.map((c) => name(labels.categories, c, (r) => r.label)).join(", ") : t("Alle Kategorien"));
  if (f.group) parts.push(name(labels.groups, f.group, (r) => r.name));
  return parts.filter(Boolean).join(" · ");
}
