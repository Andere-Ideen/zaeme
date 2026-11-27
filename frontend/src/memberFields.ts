// Custom member fields (defined in the settings, values in member.custom, form names custom.<key>).
import type { Model } from "./api";

export type CustomField = Model<"CustomFieldDef">;
export type FieldAccess = "board" | "visible" | "editable";

export const PREFIX = "custom.";

/** Who sees a field, as one choice in the settings form. */
export function accessOf(f: { member_visible: boolean; member_editable: boolean }): FieldAccess {
  return f.member_editable ? "editable" : f.member_visible ? "visible" : "board";
}

/** Options as typed in the settings ("S, M, L"): trimmed, without empty and repeated ones. */
export function parseOptions(text: string): string[] {
  return [...new Set(text.split(",").map((o) => o.trim()).filter(Boolean))];
}

/** The field rows of the settings form (one input of each name per row); a row without label is dropped. */
export function readFieldRows(fd: FormData): Model<"MemberFieldIn">[] {
  const all = (name: string) => fd.getAll(name).map(String);
  const keys = all("mf_key"), labels = all("mf_label"), types = all("mf_type"), options = all("mf_options"), access = all("mf_access");
  return labels.map((label, i) => ({
    key: keys[i] ?? "", label: label.trim(), type: types[i] || "text",
    options: types[i] === "choice" ? parseOptions(options[i] ?? "") : [],
    member_visible: access[i] === "visible" || access[i] === "editable", member_editable: access[i] === "editable",
  })).filter((f) => f.label);
}

/** The choices of a select: the defined options, plus a stored value from before the options changed. */
export function choices(f: CustomField, value: string): string[] {
  return value && !f.options.includes(value) ? [...f.options, value] : f.options;
}

/**
 * The input type for a text, number or date field. A stored value that is not an ISO date (kept from
 * before the type changed) gets a text input: a date input would show it empty and saving would
 * delete it.
 */
export function inputType(f: CustomField, value: string): "date" | "text" {
  return f.type === "date" && (!value || /^\d{4}-\d{2}-\d{2}$/.test(value)) ? "date" : "text";
}

/** Stored values of fields whose definition was removed (they stay in the member file). */
export function orphans(custom: Record<string, string> | null | undefined, defs: CustomField[]): [string, string][] {
  const known = new Set(defs.map((f) => f.key));
  return Object.entries(custom ?? {}).filter(([k, v]) => !known.has(k) && v !== "");
}
