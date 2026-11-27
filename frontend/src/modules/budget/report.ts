// Budget columns in the annual accounts (GET /api/finance/reports answers `budget` while the
// module is on). Amounts and differences come from the server as strings: nothing is added here.
import type { Model } from "../../api";

export type ReportBudget = Model<"ReportBudget">;

/** The columns are shown when the module is on and the year has a budget. */
export function showBudget(b: ReportBudget | null | undefined): b is ReportBudget {
  return !!b && !b.empty;
}

/** An income statement line is worth a row when it has an amount this year, last year or in the budget. */
export function lineShown(account: string, amount: string, prev: Record<string, string>, b?: ReportBudget | null): boolean {
  return !!Number(amount) || !!Number(prev[account] ?? 0) || (showBudget(b) && !!Number(b.accounts[account]?.budget ?? 0));
}

/** A difference worse than planned (less income, more expense, a smaller result) is shown in red ("neg"). */
export function diffClass(diff: string, root: "Income" | "Expenses" | "result"): string {
  const n = Number(diff);
  return (root === "Expenses" ? n > 0 : n < 0) ? "neg" : "";
}
