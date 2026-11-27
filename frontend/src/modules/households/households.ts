// Households: the small bits of logic the pages share (tested in tests/households.test.tsx).
import type { Model } from "../../api";
import { t } from "../../i18n";

export type Household = Model<"Household">;
type MemberRow = { id: string; first_name?: string | null; last_name?: string | null };

/** Members who can be added to a household: not in this one and not in any other household now. */
export function candidates<M extends MemberRow>(members: M[], households: Household[]): M[] {
  const taken = new Set(households.flatMap((h) => h.members.map((m) => m.id)));
  return members.filter((m) => !taken.has(m.id));
}

/** A name to start with for a new household of this member ("Haushalt Muster"). */
export function suggestName(m: MemberRow | undefined): string {
  return m?.last_name ? t("Haushalt %(name)s", { name: m.last_name }) : "";
}

/** "Anna Muster, Beat Muster" – the current members of a household. */
export function memberNames(h: Household): string {
  return h.members.map((m) => m.name || m.id).join(", ");
}

/** Households with current members first, then dissolved ones (everybody taken out). */
export function byState(rows: Household[]): { current: Household[]; dissolved: Household[] } {
  return { current: rows.filter((h) => h.members.length), dissolved: rows.filter((h) => !h.members.length) };
}
