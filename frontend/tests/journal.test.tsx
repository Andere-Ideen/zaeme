import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { acc, cleanup, META, mount } from "./helpers";

const BANK = acc("Assets:1020-Bank", "1020 Bank", "Assets", "money");
const txn = { id: "2026-0007", date: "2026-06-01", narration: "Fest", payee: "", document: null, project: "konzert",
  reversed_by: null, postings: [{ account: BANK.name, label: "1020 Bank", amount: "200.00" },
    { account: "Income:3800-Spenden", label: "3800 Spenden", amount: "-200.00" }] };
const sheet = (over: Record<string, unknown>) => ({
  fy: "2026", fys: ["2026"], account: BANK.name, account_label: "1020 Bank", accounts: [BANK],
  project: null, project_label: null, projects: [{ key: "konzert", label: "Jahreskonzert", active: true }], ...over,
});

beforeEach(() => {
  adoptLang("de");
  flush();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("journal", () => {
  it("shows the opening and the running balance on an account sheet", async () => {
    const get = { "/api/meta": META, "/api/finance/journal": sheet({ opening: "10000.00",
      rows: [{ txn, amount: "200.00", balance: "10200.00" }] }) };
    const { el, close } = await mount(`/finance/journal?account=${BANK.name}`, { get, permissions: ["finance.read"] });
    expect(el.textContent).toContain("Saldovortrag");
    expect([...el.querySelectorAll("thead th")].map((th) => th.textContent)).toContain("Saldo");
    expect(el.textContent).toContain("10'200.00");
    close();
  });
  it("leaves out the balances when the account sheet is filtered by a project", async () => {
    const get = { "/api/meta": META, "/api/finance/journal": sheet({ project: "konzert", project_label: "Jahreskonzert",
      opening: null, rows: [{ txn, amount: "200.00", balance: null }] }) };
    const { el, close } = await mount(`/finance/journal?account=${BANK.name}&project=konzert`, { get, permissions: ["finance.read"] });
    expect(el.textContent).not.toContain("Saldovortrag");
    expect([...el.querySelectorAll("thead th")].map((th) => th.textContent)).not.toContain("Saldo");
    const cells = [...el.querySelectorAll("tbody tr")][0].querySelectorAll("td");
    expect(cells).toHaveLength(5);
    expect(cells[3].textContent).toBe("3800 Spenden");   // the counter accounts, still without the bank itself
    expect(cells[4].textContent).toContain("200.00");
    close();
  });
});
