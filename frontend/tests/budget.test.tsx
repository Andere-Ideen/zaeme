import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { adoptLang } from "../src/i18n";
import { diffClass, lineShown, showBudget, type ReportBudget } from "../src/modules/budget/report";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

const cell = (budget: string, diff: string) => ({ budget, diff });
const acc = (name: string, display: string, root: string) =>
  ({ name, label: display, display, root, number: display.slice(0, 4), role: "", parent: null });
const FEES = acc("Income:3000-Mitgliederbeitraege", "3000 Mitgliederbeiträge", "Income");
const GIFTS = acc("Income:3100-Spenden", "3100 Spenden", "Income");
const RENT = acc("Expenses:6000-Miete", "6000 Miete", "Expenses");
const budget: ReportBudget = {
  empty: false,
  accounts: { [FEES.name]: cell("250.00", "-50.00"), [GIFTS.name]: cell("400.00", "-400.00"), [RENT.name]: cell("1200.00", "-600.00") },
  sum_income: cell("650.00", "-450.00"), sum_expenses: cell("1200.00", "-600.00"), result: cell("-550.00", "150.00"),
};

describe("budget columns", () => {
  it("are shown only for a year with a budget", () => {
    expect(showBudget(null)).toBe(false);
    expect(showBudget({ ...budget, empty: true })).toBe(false);
    expect(showBudget(budget)).toBe(true);
  });
  it("keep lines that have only a budget", () => {
    expect(lineShown(GIFTS.name, "0.00", {}, null)).toBe(false);
    expect(lineShown(GIFTS.name, "0.00", {}, budget)).toBe(true);
    expect(lineShown(GIFTS.name, "0.00", { [GIFTS.name]: "5.00" }, null)).toBe(true);
    expect(lineShown(RENT.name, "12.00", {}, null)).toBe(true);
  });
  it("mark less income and more expense than planned", () => {
    expect(diffClass("-50.00", "Income")).toBe("neg");
    expect(diffClass("50.00", "Income")).toBe("");
    expect(diffClass("50.00", "Expenses")).toBe("neg");
    expect(diffClass("-50.00", "Expenses")).toBe("");
    expect(diffClass("-1.00", "result")).toBe("neg");
    expect(diffClass("0.00", "Expenses")).toBe("");
  });
});

const line = (account: typeof FEES, amount: string | null, prev_budget: string | null = null) =>
  ({ account, amount, prev_budget, prev_actual: "0.00" });
const sums = (sum_income: string, sum_expenses: string, result: string) => ({ sum_income, sum_expenses, result });
const statement = (inc: string, exp: string) => ({
  start: "2026-01-01", end: "2026-12-31", sum_income: inc, sum_expenses: exp, result: String(Number(inc) - Number(exp)),
  income: [{ account: FEES, amount: "200.00" }, { account: GIFTS, amount: "0.00" }], expenses: [{ account: RENT, amount: "600.00" }],
});
const sheet = { date: "2026-12-31", sections: {}, prior_results: "0.00", current_result: "0.00", sum_assets: "0.00",
  sum_liabilities: "0.00", sum_equity: "0.00", balanced: true };

let API: Record<string, unknown> = {};
const reports = (b: ReportBudget | null) => ({
  fy: "2026", fys: ["2026"], prev_label: "2025", upto: "2026-11-24", final: false, association: "Testverein",
  address: { street: "", house_no: "", postcode: "", city: "" }, income: statement("200.00", "600.00"),
  income_prev: statement("0.00", "0.00"), balance: sheet, balance_prev: sheet, budget: b,
});

async function show(path: string, modules: string[], permissions: string[]) {
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.method && init.method !== "GET" ? { message: "Gespeichert.", fy: "2026", lines: 1 } : API[url.split("?")[0]] ?? {};
    return new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetch);
  setSession({
    csrf: "x", language: "de", languages: { de: "Deutsch" }, version: "test", modules, association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
    user: { username: "beat", member_id: "M0002", roles: ["treasurer"], name: "Beat", permissions },
  });
  const Router = createRouter({ routes, history: memoryHistory(path) });
  const el = document.createElement("div");
  const dispose = render(() => <Router>{(p) => <Layout>{p.children}</Layout>}</Router>, el);
  const settle = async () => {
    for (let i = 0; i < 5; i++) {
      flush();
      await new Promise((r) => setTimeout(r, 0));
    }
    flush();
  };
  await settle();
  return { el, dispose, fetch, settle };
}

beforeEach(() => {
  adoptLang("de");
  flush();
  API = {
    "/api/budget": {
      fy: "2027", fys: ["2027", "2026"], prev_label: "2026", closed: false, empty: true, prev_empty: false,
      income: [line(FEES, null, "250.00"), line(GIFTS, null, "400.00")], expenses: [line(RENT, null, "1200.00")],
      sums: sums("0.00", "0.00", "0.00"), prev_sums: sums("650.00", "1200.00", "-550.00"), prev_actual_sums: sums("200.00", "600.00", "-400.00"),
    },
  };
});
afterEach(() => vi.unstubAllGlobals());

describe("budget page", () => {
  it("lets the treasurer copy last year's budget and save amounts per account", async () => {
    const { el, dispose, fetch, settle } = await show("/finance/budget?fy=2027", ["budget"], ["finance.read", "finance.write"]);
    expect(el.querySelector("h1")?.textContent).toBe("Budget 2027");
    const inputs = [...el.querySelectorAll<HTMLInputElement>("#budget input.amount")];
    expect(inputs.map((i) => i.name)).toEqual([FEES.name, GIFTS.name, RENT.name]);
    expect(el.textContent).toContain("1'200.00");                          // last year's budget for comparison
    const copy = [...el.querySelectorAll("button")].find((b) => b.textContent === "Budget 2026 übernehmen")!;
    copy.click();
    await settle();
    expect(fetch.mock.calls.some(([u, i]) => u === "/api/budget/copy" && i?.method === "POST" && i.body === JSON.stringify({ fy: "2027" }))).toBe(true);
    el.querySelector<HTMLInputElement>("#budget input.amount")!.value = "300";   // the page was reloaded after the copy
    el.querySelector<HTMLFormElement>("#budget")!.requestSubmit();
    await settle();
    const put = fetch.mock.calls.find(([u, i]) => u === "/api/budget" && i?.method === "PUT");
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({ fy: "2027", amounts: { [FEES.name]: "300", [GIFTS.name]: "", [RENT.name]: "" } });
    dispose();
  });
  it("is read-only for the auditor", async () => {
    const { el, dispose } = await show("/finance/budget", ["budget"], ["finance.read"]);
    expect(el.querySelector("#budget input")).toBeNull();
    expect(el.querySelector("#budget button")).toBeNull();
    expect(el.textContent).not.toContain("übernehmen");
    dispose();
  });
  it("explains that the module is off", async () => {
    const { el, dispose } = await show("/finance/budget", [], ["finance.read", "finance.write"]);
    expect(el.textContent).toContain("Modul ausgeschaltet");
    dispose();
  });
});

describe("annual accounts with a budget", () => {
  it("show budget and difference next to the actual figures", async () => {
    API["/api/finance/reports"] = reports(budget);
    const { el, dispose } = await show("/reports", ["budget"], ["finance.read"]);
    const table = el.querySelector(".report-table")!;
    expect([...table.querySelectorAll("thead th")].map((th) => th.textContent)).toEqual(["", "2026", "Budget", "Abweichung", "Vorjahr 2025"]);
    const gifts = [...table.querySelectorAll("tbody tr")].find((tr) => tr.textContent?.startsWith("3100"))!;
    expect([...gifts.querySelectorAll("td")].map((td) => td.textContent)).toEqual(["3100 Spenden", "0.00", "400.00", "-400.00", ""]);
    expect(gifts.querySelectorAll("td")[3].classList.contains("neg")).toBe(true);
    dispose();
  });
  it("stay as before without the module", async () => {
    API["/api/finance/reports"] = reports(null);
    const { el, dispose } = await show("/reports", [], ["finance.read"]);
    expect(el.querySelectorAll(".report-table")[0].querySelectorAll("thead th").length).toBe(3);
    expect(el.textContent).not.toContain("3100 Spenden");             // nothing booked, nothing planned
    dispose();
  });
});
