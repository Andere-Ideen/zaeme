// Employment and pay: the bits of logic the pages share (tested in tests/employment.test.tsx).
import type { Model } from "../../api";

export type EmploymentIn = Model<"EmploymentIn">;
export type LineIn = Model<"LineIn">;
export type Warning = Model<"EmpWarning">;

/** Payslip statuses in the order of the list (German keys, labels from the server). */
export const STATUS_ORDER = ["gebucht", "bezahlt", "storniert"];

/** The CSS class of a warning: errors and warnings stand out, hints are plain. */
export function warningClass(w: Warning): string {
  return w.level === "error" ? "flash error" : w.level === "warn" ? "flash warn" : "flash";
}

/** The current month as "YYYY-MM" (the default period of a pay run). */
export function thisMonth(now = new Date()): string {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

/** The answer of the check "Is this a job?" before a new employment:
 * only real costs or flat expenses within the limits: expenses; booked for single events and
 * self-employed: an invoice; else it is an employment. */
export function jobCheck(costsOnly: string, selfEmployed: string): "expenses" | "invoice" | "job" | "" {
  if (costsOnly === "yes") return "expenses";
  if (costsOnly !== "no") return "";
  if (selfEmployed === "yes") return "invoice";
  return selfEmployed === "no" ? "job" : "";
}

/** The lines of the payslip editor from the form: one row per id (`type_<id>`, `text_<id>` …), empty rows left out. */
export function linesFrom(fd: FormData, ids: string[]): LineIn[] {
  const get = (name: string) => String(fd.get(name) ?? "").trim();
  const out: LineIn[] = [];
  for (const id of ids) {
    const line: LineIn = {
      type: get(`type_${id}`) || "wage", text: get(`text_${id}`), units: get(`units_${id}`), rate: get(`rate_${id}`),
      amount: get(`amount_${id}`), field: get(`field_${id}`), locked: false,
    };
    if (!line.text && !line.amount && !(line.units && line.rate)) continue;
    out.push(line);
  }
  return out;
}

/** A decimal text ("2.5", "28,40", "1'000") as an integer and its number of decimals, or null. */
function scaled(text: string): [bigint, number] | null {
  const m = /^(-?)(\d*)(?:\.(\d*))?$/.exec(text.trim().replace(",", ".").replace(/['’]/g, ""));
  if (!m || !(m[2] || m[3])) return null;
  const frac = m[3] ?? "";
  return [BigInt(`${m[1]}${m[2] || "0"}${frac}`), frac.length];
}

/** An amount from units × rate as the server computes it (exact decimals, rounded half up to the
 * centime), for the editor's preview: never through floating point (money is never a float). */
export function lineAmount(units: string, rate: string): string {
  const u = scaled(units), r = scaled(rate);
  if (!u || !r) return "";
  const product = u[0] * r[0], scale = u[1] + r[1];
  const negative = product < 0n;
  let cents = negative ? -product : product;
  if (scale >= 2) {
    const div = 10n ** BigInt(scale - 2), rest = cents % div;
    cents = cents / div + (rest * 2n >= div ? 1n : 0n);
  } else {
    cents *= 10n ** BigInt(2 - scale);
  }
  const sign = negative && cents > 0n ? "-" : "";
  return `${sign}${cents / 100n}.${String(cents % 100n).padStart(2, "0")}`;
}

/** The body of a new or changed employment from its form (checkboxes: ticked or not). */
export function employmentBody(fd: FormData): EmploymentIn {
  const s = (name: string) => String(fd.get(name) ?? "").trim();
  return {
    person: s("person"), new_person: null, function: s("function"), start: s("start"), end: s("end"),
    pay_type: s("pay_type"), rate: s("rate"), holiday_pct: s("holiday_pct"), hours_per_week: s("hours_per_week"),
    expected_units: s("expected_units"), ahv_number: s("ahv_number"), reference_age_from: s("reference_age_from"),
    waives_allowance: fd.has("waives_allowance"), withholding: fd.has("withholding"), iban: s("iban"),
    bvg_employee: s("bvg_employee"), bvg_employer: s("bvg_employer"), project: s("project"),
    transport_free: fd.has("transport_free"), canteen: fd.has("canteen"), informed_on: s("informed_on"), notes: s("notes"),
  };
}

/** The fields of a new external person (prefixed `p_` in the new employment form). */
export function personBody(fd: FormData): Model<"PersonIn"> {
  const s = (name: string) => String(fd.get(`p_${name}`) ?? "").trim();
  return {
    first_name: s("first_name"), last_name: s("last_name"), street: s("street"), house_no: s("house_no"),
    postcode: s("postcode"), city: s("city"), country: s("country") || "CH", birthdate: s("birthdate"),
    email: s("email"), language: s("language"), iban: s("iban"),
  };
}
