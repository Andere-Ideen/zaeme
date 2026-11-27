// Pure helpers for meetings and date polls: the API speaks local times "YYYY-MM-DDTHH:MM"
// (Europe/Zurich), the forms have separate date and time inputs.
import type { Model } from "../../api";
import { date } from "../../format";
import { N_, t } from "../../i18n";

export interface Slot { start: string; end: string }
/** A date of a poll as the API sends it (MeetingOption). */
export interface PollOption { id: string; start: string; end: string | null }
export interface Vote { member_id: string; name: string; options: string[] }

/** Answer keys (stable, as stored) and their labels; "" is "no answer yet". */
export const ANSWERS: Record<string, string> = { yes: N_("Ja"), no: N_("Nein"), maybe: N_("Vielleicht"), "": N_("Offen") };
export const STATUSES: Record<string, string> = { planned: N_("geplant"), poll: N_("Terminumfrage"), cancelled: N_("abgesagt") };
/** How a series repeats (stable keys, as stored); "" is a single meeting. */
export const REPEATS: Record<string, string> = {
  "": N_("einmalig"), weekly: N_("wöchentlich"), biweekly: N_("alle zwei Wochen"),
  monthly: N_("monatlich am gleichen Datum"), "monthly-day": N_("monatlich am gleichen Wochentag"),
};

/** "24.12.2026, 2026-12-31" → ["2026-12-24", "2026-12-31"]: Swiss or ISO dates, separated by commas, semicolons or spaces. */
export function parseDates(text: string): string[] {
  const out: string[] = [];
  for (const part of (text ?? "").split(/[,;\s]+/).filter(Boolean)) {
    const ch = /^(\d{1,2})\.(\d{1,2})\.(\d{4})$/.exec(part);
    out.push(ch ? `${ch[3]}-${ch[2].padStart(2, "0")}-${ch[1].padStart(2, "0")}` : part);
  }
  return out;
}

/** "wöchentlich bis 30.06.2027" for a series, "" otherwise. */
export function repeatText(repeat: { freq: string; until: string } | null | undefined): string {
  if (!repeat?.freq) return "";
  return t("%(freq)s bis %(date)s", { freq: t(REPEATS[repeat.freq] ?? repeat.freq), date: date(repeat.until) });
}

/** The next calendar day of "YYYY-MM-DD" (pure date arithmetic, no time zone involved). */
export function nextDay(day: string): string {
  const [y, m, d] = day.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + 1));
  return dt.toISOString().slice(0, 10);
}

/** "2026-12-03" + "19:30" → "2026-12-03T19:30"; empty when date or time is missing. */
export function joinDateTime(day: string, time: string): string {
  day = (day ?? "").trim();
  time = (time ?? "").trim().slice(0, 5);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !/^\d{2}:\d{2}$/.test(time)) return "";
  return `${day}T${time}`;
}

/** Start and end of one date row. An end time before the start time means the next day. */
export function slot(day: string, start: string, end: string): Slot | null {
  const s = joinDateTime(day, start);
  if (!s) return null;
  let e = joinDateTime(day, end);
  if (e && e < s) e = joinDateTime(nextDay(day), end);
  return { start: s, end: e };
}

/** "2026-12-03T19:30" → {date: "2026-12-03", time: "19:30"} for prefilling the inputs. */
export function splitDateTime(value: string | null | undefined): { date: string; time: string } {
  const m = /^(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2}))?/.exec(value ?? "");
  return { date: m?.[1] ?? "", time: m?.[2] ?? "" };
}

/** "03.12.2026 19:30–21:30" (the end's date only when it is another day). */
export function formatWhen(start: string | null | undefined, end?: string | null): string {
  if (!start) return "";
  const s = splitDateTime(start), e = splitDateTime(end);
  let out = `${date(s.date)} ${s.time}`.trim();
  if (e.time) out += e.date && e.date !== s.date ? ` – ${date(e.date)} ${e.time}` : `–${e.time}`;
  return out;
}

/** Short weekday of a date in the given UI language ("Do.", "jeu.", "Thu"). */
export function weekday(start: string | null | undefined, lang: string): string {
  const d = splitDateTime(start).date;
  if (!d) return "";
  const [y, m, day] = d.split("-").map(Number);
  return new Intl.DateTimeFormat(`${lang}-CH`, { weekday: "short", timeZone: "UTC" }).format(new Date(Date.UTC(y, m - 1, day)));
}

/**
 * The body of POST/PUT /meetings from the meeting form: fields title, location, agenda, email and
 * the date rows day/start_time/end_time (one row: a fixed date, two or more: a poll). A fixed
 * date may repeat: freq, until and skip (the dates left out); without the field freq the series
 * stays as it is.
 */
export function meetingBody(fd: FormData): Model<"MeetingIn"> {
  const all = (k: string) => fd.getAll(k).map(String);
  const days = all("day"), starts = all("start_time"), ends = all("end_time"), ids = all("option_id");
  // an existing poll option keeps its id, so its votes survive the edit
  const slots = days
    .map((d, i) => { const s = slot(d, starts[i] ?? "", ends[i] ?? ""); return s && ids[i] ? { ...s, id: ids[i] } : s; })
    .filter((s): s is Slot & { id?: string } => !!s);
  const body: Model<"MeetingIn"> = {
    title: String(fd.get("title") ?? "").trim(),
    location: String(fd.get("location") ?? "").trim(),
    agenda: String(fd.get("agenda") ?? ""),
    start: slots[0]?.start ?? "",
    end: slots[0]?.end ?? "",
    email: fd.get("email") === "on",
  };
  if (slots.length > 1) body.options = slots;
  else if (fd.has("freq")) {
    const freq = String(fd.get("freq") ?? "");
    body.repeat = { freq, until: freq ? String(fd.get("until") ?? "") : "", skip: freq ? parseDates(String(fd.get("skip") ?? "")) : [] };
  }
  return body;
}

/** How many members chose each option of a poll. */
export function tally(options: PollOption[], votes: Vote[]): Record<string, number> {
  const out: Record<string, number> = {};
  for (const o of options) out[o.id] = 0;
  for (const v of votes) for (const id of v.options) if (id in out) out[id]++;
  return out;
}

/** The option(s) most members chose (none when nobody voted yet). */
export function bestOptions(options: PollOption[], votes: Vote[]): string[] {
  const counts = tally(options, votes);
  const max = Math.max(0, ...Object.values(counts));
  return max ? options.filter((o) => counts[o.id] === max).map((o) => o.id) : [];
}

/** The calendar feed URL as the user copies it: the API returns a path without base_url. */
export function absoluteUrl(url: string, origin: string): string {
  return /^https?:\/\//.test(url) ? url : origin.replace(/\/$/, "") + (url.startsWith("/") ? url : `/${url}`);
}

/** The webcal:// variant, which calendar apps open as a subscription. */
export function webcalUrl(url: string): string {
  return url.replace(/^https?:\/\//, "webcal://");
}
