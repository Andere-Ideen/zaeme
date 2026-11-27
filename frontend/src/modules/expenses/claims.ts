// Expense claims: the small bits of logic the pages share (tested in tests/expenses.test.tsx).
import { ApiError, type Model } from "../../api";

export type Claim = Model<"ClaimOut">;
export type DebtorAccount = Model<"DebtorAccount">;

/** Statuses in the order of the filter tabs (German keys, labels from the server). */
export const STATUS_ORDER = ["eingereicht", "genehmigt", "bezahlt", "abgelehnt", "storniert", "zurückgezogen"];

/** Claims shown under a status tab ("" = all). */
export function byStatus(claims: Claim[], status: string): Claim[] {
  return status ? claims.filter((c) => c.status === status) : claims;
}

/** The money account the payments go out of: the one of the chosen IBAN, else the first bank account. */
export function moneyFor(iban: string, debtors: DebtorAccount[], money: { name: string }[]): string {
  return debtors.find((d) => d.iban === iban)?.account ?? money.find((m) => m.name.includes("1020"))?.name ?? money[0]?.name ?? "";
}

/** Download a file from the API; an error answer (JSON) becomes an ApiError with the server's message. */
export async function download(path: string, filename: string): Promise<void> {
  const resp = await fetch(path, { credentials: "same-origin" });
  if (!resp.ok) {
    const data = (resp.headers.get("content-type") ?? "").includes("application/json") ? await resp.json() : {};
    throw new ApiError(resp.status, String(data?.message || resp.statusText));
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await resp.blob());
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
