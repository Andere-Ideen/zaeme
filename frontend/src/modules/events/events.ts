// Pure helpers of the events pages (module "events"): the form body, places and status texts.
import type { Model } from "../../api";
import { N_, t } from "../../i18n";
import { joinDateTime, slot } from "../groups/meetings";

export type Event = Model<"Event">;
export type Counts = Model<"EventCounts">;

/** Sign-up statuses as stored, and their labels. */
export const SIGNUP_STATUS: Record<string, string> = { confirmed: N_("bestätigt"), waiting: N_("Warteliste") };

/**
 * The body of POST/PUT /api/events from the event form: title, day + start_time + end_time,
 * location, description, places, waitlist, public, group and the sign-up deadline
 * (signup_day + signup_time; empty: until the start).
 */
export function eventBody(fd: FormData): Model<"EventIn"> {
  const s = (k: string) => String(fd.get(k) ?? "").trim();
  const when = slot(s("day"), s("start_time"), s("end_time"));
  const deadline = s("signup_day") ? joinDateTime(s("signup_day"), s("signup_time") || "23:59") : "";
  const places = Number.parseInt(s("places") || "0", 10);
  return {
    title: s("title"), start: when?.start ?? "", end: when?.end ?? "", location: s("location"),
    description: String(fd.get("description") ?? ""), places: Number.isFinite(places) ? places : 0,
    waitlist: fd.get("waitlist") === "on", public: fd.get("public") === "on", group: s("group"),
    signup_until: deadline,
  };
}

/** "12 von 40 Plätzen frei", "ausgebucht", or "38 angemeldet" without a limit. */
export function placesText(places: number, counts: Pick<Counts, "confirmed" | "free">): string {
  if (!places) return t("%(n)s angemeldet", { n: counts.confirmed });
  if (!counts.free) return t("ausgebucht");
  return t("%(free)s von %(places)s Plätzen frei", { free: counts.free, places });
}

/** Free places for the public page (null: no limit). */
export function freeText(places: number, free: number | null | undefined, waitlist: boolean): string {
  if (!places || free === null || free === undefined) return "";
  if (free > 0) return t("Noch %(n)s Plätze frei", { n: free });
  return waitlist ? t("Ausgebucht – Anmeldung auf die Warteliste") : t("Ausgebucht");
}
