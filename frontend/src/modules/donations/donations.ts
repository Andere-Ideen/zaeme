// Donations: the small bits of logic the pages share (tested in tests/donations.test.tsx).
import { url, type Model } from "../../api";
import { t } from "../../i18n";

export type DonationRow = Model<"DonationRow">;
export type Donor = Model<"Donor">;
export type ReceiptRow = Model<"ReceiptRow">;
type Person = Model<"Person">;

/** The fields of the donor form, in the order of the API (organisation … note). */
export const DONOR_FIELDS = ["organisation", "first_name", "last_name", "street", "house_no", "postcode", "city", "country",
  "email", "language", "note"] as const satisfies readonly (keyof Model<"DonorIn">)[];

/** A member (M0001) or an external donor (D0001)? */
export const isMember = (id: string) => /^M\d+$/.test(id);

/** The booking form's choice of donors, split into members and external donors. */
export function donorGroups(choices: Person[]): { members: Person[]; external: Person[] } {
  return { members: choices.filter((p) => isMember(p.id)), external: choices.filter((p) => !isMember(p.id)) };
}

/** The donor form as the body of POST/PUT /api/donations/donors. */
export function donorBody(f: Record<string, string>): Model<"DonorIn"> {
  return Object.fromEntries(DONOR_FIELDS.map((k) => [k, (f[k] ?? "").trim()])) as Record<(typeof DONOR_FIELDS)[number], string>;
}

/** Link to one donor's receipt for a year: the one issued (or ``number``, also a replaced one), else a draft. */
export function receiptUrl(donor: string, year: number, number?: string | null): string {
  return url("/api/donations/receipt.pdf", { donor, year, number: number ?? "" });
}

/** Link to the receipts issued for a year (batch print): the ones standing, or those of one issue run. */
export function batchUrl(year: number, batch?: string | null): string {
  return url("/api/donations/receipts.pdf", { year, batch: batch ?? "" });
}

/** A minimum amount as the API reads it: "1'000", "1 000" and "50,5"; "0" is no minimum. Anything
 * else goes to the API, which says what is wrong. */
export function minimumValue(minimum?: string): string {
  const value = (minimum ?? "").replace(/['’\s]/g, "").replace(",", ".");
  return value && !(Number(value) === 0) ? value : "";
}

/** The receipt of a year: no receipt or an outdated one still needs issuing. */
export const needsReceipt = (r: { receipt: string | null; outdated: boolean }) => !r.receipt || r.outdated;

/** What the link to a year's receipt says: its number, or that it is a draft. */
export const receiptLabel = (receipt: string | null) =>
  receipt ? t("Bestätigung %(number)s (PDF)", { number: receipt }) : t("Entwurf (PDF)");

/** The state of an issued receipt, for the list. */
export function receiptState(r: ReceiptRow): string {
  if (r.replaced_by) return t("ersetzt durch %(number)s", { number: r.replaced_by });
  if (r.voided) return t("widerrufen");
  return r.outdated ? t("veraltet") : t("gültig");
}

/** How many receipts issuing would change: donors without one or with an outdated one, and the
 * outdated receipts of donors with no donation left (all reversed: issuing withdraws them). */
export function openReceipts(rows: { donor: string; receipt: string | null; outdated: boolean }[], receipts: ReceiptRow[]): number {
  const listed = new Set(rows.map((r) => r.donor));
  return rows.filter(needsReceipt).length
    + receipts.filter((r) => !r.replaced_by && !r.voided && r.outdated && !listed.has(r.donor)).length;
}

/** One donor's receipts that stand for a year in which all donations were reversed: issuing that
 * year again withdraws them (the donor page offers it; the year has no row of its own any more). */
export function withdrawable(years: { year: number }[], receipts: ReceiptRow[]): ReceiptRow[] {
  const counted = new Set(years.map((y) => y.year));
  return receipts.filter((r) => !r.replaced_by && !r.voided && r.outdated && !counted.has(r.year))
    .sort((a, b) => b.year - a.year);
}

/** The rows of a donor's year table, newest first: the years with donations, and the years whose
 * donations were all reversed while their receipt still stands (``voidable``: to withdraw). */
export function yearRows<Y extends { year: number }>(years: Y[], receipts: ReceiptRow[]): { year: number; totals?: Y; voidable?: ReceiptRow }[] {
  return [...years.map((totals) => ({ year: totals.year, totals })),
          ...withdrawable(years, receipts).map((voidable) => ({ year: voidable.year, voidable }))]
    .sort((a, b) => b.year - a.year);
}

/** Where a donor's page is: the same page for members and external donors. */
export const donorHref = (id: string) => `/donations/donors/${encodeURIComponent(id)}`;

/** Donations still counted (not reversed). */
export const counted = (rows: DonationRow[]) => rows.filter((r) => !r.reversed_by);

/** The supporter levels from the form on /donations/supporters (rows without a key are dropped). */
export function levelsFrom(fd: FormData): { key: string; label: string; amount: string; months: number; project: string }[] {
  const out = [];
  for (let i = 0; fd.has(`key_${i}`); i++) {
    const key = String(fd.get(`key_${i}`) ?? "").trim();
    if (!key) continue;
    out.push({ key, label: String(fd.get(`label_${i}`) ?? "").trim(), amount: String(fd.get(`amount_${i}`) ?? "").trim(),
      months: Number(fd.get(`months_${i}`) || 12), project: String(fd.get(`project_${i}`) ?? "") });
  }
  return out;
}
