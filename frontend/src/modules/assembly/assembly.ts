// General assembly: the small bits of logic the pages share (tested in tests/assembly.test.tsx).
import type { Model } from "../../api";
import { N_ } from "../../i18n";
import { joinDateTime } from "../groups/meetings";

export type Assembly = Model<"AssemblyOut">;
export type AgendaItem = Model<"AgendaItem">;
export type Detail = Model<"AssemblyDetail">;

/** Answers of the members (stable keys as stored) and their labels. */
export const ANSWERS: Record<string, string> = { yes: N_("Ich komme"), no: N_("Entschuldigt") };
/** Results of a vote and of an election. */
export const RESULTS: Record<string, string> = { accepted: N_("angenommen"), rejected: N_("abgelehnt") };
export const ELECTED: Record<string, string> = { accepted: N_("gewählt"), rejected: N_("nicht gewählt") };

/**
 * The result the counted votes give, as the server computes it (core.computed_result):
 * "present" (Art. 67 ZGB) needs yes from more than half of those present, "cast" more yes than
 * no, "two_thirds" two thirds of the yes and no votes.
 */
export function computedResult(rule: string, yes: number, no: number, abstain: number, present: number): "accepted" | "rejected" {
  let ok: boolean;
  if (rule === "cast") ok = yes > no;
  else if (rule === "two_thirds") ok = yes > 0 && 3 * yes >= 2 * (yes + no);
  else ok = 2 * yes > (present || yes + no + abstain);
  return ok ? "accepted" : "rejected";
}

/** A vote count from a form field: "" stays empty (not counted), anything else a whole number ≥ 0. */
export function count(value: FormDataEntryValue | null): number | null {
  const s = String(value ?? "").trim();
  if (!s) return null;
  const n = Number(s);
  return Number.isInteger(n) && n >= 0 ? n : NaN;
}

/** Whole days from `from` to `to` (both "YYYY-MM-DD"); negative when `to` is earlier. */
export function daysBetween(from: string, to: string): number {
  const ms = (s: string) => { const [y, m, d] = s.split("-").map(Number); return Date.UTC(y, m - 1, d); };
  return Math.round((ms(to) - ms(from)) / 86400000);
}

/** The agenda rows of the agenda form (item_id, item_title, item_kind, item_majority, item_text). */
export function agendaFromForm(fd: FormData): Model<"AgendaItemIn">[] {
  const all = (k: string) => fd.getAll(k).map(String);
  const ids = all("item_id"), titles = all("item_title"), kinds = all("item_kind"), rules = all("item_majority"), texts = all("item_text");
  return titles
    .map((title, i) => ({ id: ids[i] ?? "", title: title.trim(), kind: kinds[i] || "info", majority: rules[i] ?? "", text: texts[i] ?? "" }))
    .filter((it) => it.title || it.id);
}

/** The body of POST/PUT /api/assemblies from the basics form (date, start time, end time). */
export function basicsFromForm(fd: FormData): Model<"AssemblyIn"> {
  const get = (k: string) => String(fd.get(k) ?? "").trim();
  const day = get("day");
  const end = joinDateTime(day, get("end_time"));
  return { title: get("title"), kind: get("kind") || "ordinary", start: joinDateTime(day, get("start_time")), end: end || null,
    location: get("location"), note: String(fd.get("note") ?? "") };
}

/** Move an item one place up (-1) or down (+1) in a list; out of range leaves it as it is. */
export function move<T>(list: T[], index: number, by: -1 | 1): T[] {
  const to = index + by;
  if (index < 0 || index >= list.length || to < 0 || to >= list.length) return list;
  const out = [...list];
  [out[index], out[to]] = [out[to], out[index]];
  return out;
}
