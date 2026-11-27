import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { adoptLang } from "../src/i18n";
import { byStatus, moneyFor, type Claim } from "../src/modules/expenses/claims";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

const acc = (name: string, display: string, root: string) =>
  ({ name, label: display, display, root, number: display.slice(0, 4), role: "", parent: null });
const BANK = acc("Assets:1020-Bank", "1020 Bank", "Assets");
const CASH = acc("Assets:1000-Kasse", "1000 Kasse", "Assets");
const MATERIAL = acc("Expenses:4400-Material", "4400 Material", "Expenses");

const claim = (id: string, status: string, over: Partial<Claim> = {}): Claim => ({
  id, member_id: "M0004", member_name: "Dario Beispiel", date: "2026-11-20", amount: "48.00", text: "Notenständer",
  kind: "expense", kind_label: "Spesen", hours: null, rate: null, self_employed: false, wage_hint: null, work_year: null, external: false, generated: false,
  status, status_label: status, reason: "", account: null, account_label: null, project: null, project_label: null, txn_id: null, payment_id: null,
  submitted: "2026-11-21T10:00:00", decided: null, decided_by: null, withdrawn: null, self_approved: false, self_paid: false, receipt_name: "quittung.jpg", receipt_image: true, has_iban: true, ...over,
});

describe("expense claim helpers", () => {
  it("filter by status", () => {
    const all = [claim("S2026-0001", "eingereicht"), claim("S2026-0002", "genehmigt")];
    expect(byStatus(all, "genehmigt").map((c) => c.id)).toEqual(["S2026-0002"]);
    expect(byStatus(all, "")).toHaveLength(2);
  });
  it("pay from the account of the chosen IBAN, else the bank", () => {
    const debtors = [{ iban: "CH52 0900 0000 2500 1234 5", account: "Assets:1021-Post" }, { iban: "CH49 0023 0000 0123 4567 8", account: null }];
    expect(moneyFor("CH52 0900 0000 2500 1234 5", debtors, [CASH, BANK])).toBe("Assets:1021-Post");
    expect(moneyFor("CH49 0023 0000 0123 4567 8", debtors, [CASH, BANK])).toBe(BANK.name);
    expect(moneyFor("", [], [CASH])).toBe(CASH.name);
  });
});

let API: Record<string, unknown> = {};

async function show(path: string, modules: string[], permissions: string[], roles = ["treasurer"]) {
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.method && init.method !== "GET" ? { message: "Gespeichert.", id: "S2026-0003", ids: [] } : API[url.split("?")[0]] ?? {};
    return new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetch);
  setSession({
    csrf: "x", language: "de", languages: { de: "Deutsch" }, version: "test", modules, association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
    user: { username: "beat", member_id: "M0002", roles, name: "Beat", permissions },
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

const META = {
  roles: {}, statuses: {}, permissions: [], self_fields: [], board_fields: [], custom_fields: [], categories: [],
  invoice_statuses: {}, roots: {}, currency: "CHF", languages: { de: "Deutsch" }, mail: false,
};

beforeEach(() => {
  adoptLang("de");
  flush();
  API = {
    "/api/meta": META,
    "/api/expenses/mine": { claims: [claim("S2026-0001", "abgelehnt", { reason: "Kein Vereinsanlass" })], member: true, iban: "" },
    "/api/expenses": {
      claims: [claim("S2026-0002", "eingereicht"), claim("S2026-0001", "genehmigt", { member_name: "Erika Jung", amount: "32.40" })],
      expense_accounts: [MATERIAL], money_accounts: [CASH, BANK],
      debtor_accounts: [{ iban: "CH52 0900 0000 2500 1234 5", account: BANK.name }],
      payable_count: 1, payable_sum: "32.40", payable_without_iban: [],
      statuses: { eingereicht: "eingereicht", genehmigt: "genehmigt", bezahlt: "bezahlt", abgelehnt: "abgelehnt", storniert: "storniert" },
      pain001_problem: null,
    },
    "/api/expenses/S2026-0002": { claim: claim("S2026-0002", "eingereicht"), expense_accounts: [MATERIAL], projects: [], closed_through: null },
  };
});
afterEach(() => vi.unstubAllGlobals());

describe("expenses pages", () => {
  it("let a member submit a claim with the receipt and see the reason of a rejection", async () => {
    const { el, dispose, fetch, settle } = await show("/expenses", ["expenses"], [], ["member"]);
    expect(el.querySelector("h1")?.textContent).toBe("Spesen");
    expect(el.textContent).toContain("trage bitte deine IBAN");
    expect(el.textContent).toContain("Grund: Kein Vereinsanlass");
    expect(el.textContent).not.toContain("Alle Spesen");
    expect(el.querySelector(".mainnav")?.textContent).toContain("Spesen");
    const form = el.querySelector<HTMLFormElement>("#claim")!;
    (form.elements.namedItem("amount") as HTMLInputElement).value = "12.50";
    (form.elements.namedItem("text") as HTMLInputElement).value = "Kopien";
    const file = form.elements.namedItem("receipt") as HTMLInputElement;
    expect(file.required).toBe(true);
    file.required = false;   // jsdom can't pick a file
    form.requestSubmit();
    await settle();
    const post = fetch.mock.calls.find(([u, i]) => u === "/api/expenses" && i?.method === "POST");
    const body = post?.[1]?.body as FormData;
    expect(body).toBeInstanceOf(FormData);
    expect(body.get("amount")).toBe("12.50");
    expect(body.get("text")).toBe("Kopien");
    dispose();
  });
  it("let an external person bill work with hours and rate, without a file", async () => {
    const { el, dispose, fetch, settle } = await show("/expenses", ["expenses"], [], ["member"]);
    const form = el.querySelector<HTMLFormElement>("#claim")!;
    expect(form.elements.namedItem("hours")).toBeNull();
    const radio = form.querySelector<HTMLInputElement>("input[name=kind][value=work]")!;
    radio.checked = true;
    radio.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(el.textContent).toContain("Datum der Arbeit");
    expect((form.elements.namedItem("amount") as HTMLInputElement).required).toBe(false);
    expect((form.elements.namedItem("receipt") as HTMLInputElement).required).toBe(false);
    (form.elements.namedItem("hours") as HTMLInputElement).value = "3";
    (form.elements.namedItem("rate") as HTMLInputElement).value = "50";
    (form.elements.namedItem("text") as HTMLInputElement).value = "Website";
    (form.elements.namedItem("self_employed") as HTMLInputElement).checked = true;
    form.requestSubmit();
    await settle();
    const post = fetch.mock.calls.find(([u, i]) => u === "/api/expenses" && i?.method === "POST");
    const body = post?.[1]?.body as FormData;
    expect([body.get("kind"), body.get("hours"), body.get("rate"), body.get("self_employed")]).toEqual(["work", "3", "50", "true"]);
    dispose();
  });
  it("warn the treasurer about wages when the person is not self-employed", async () => {
    API["/api/expenses/S2026-0002"] = { claim: claim("S2026-0002", "eingereicht", { kind: "work", kind_label: "Arbeit", hours: "3",
      rate: "50.00", amount: "150.00", wage_hint: "Das ist Lohn.", work_year: "650.00", external: true, generated: true, receipt_image: false }),
      expense_accounts: [MATERIAL], projects: [], closed_through: null };
    const { el, dispose } = await show("/finance/expenses/S2026-0002", ["expenses"], ["finance.read", "finance.write"]);
    expect(el.querySelector("h1")?.textContent).toContain("Arbeit S2026-0002");
    expect(el.querySelector("#approve")?.previousElementSibling?.textContent).toContain("Das ist Lohn.");
    expect(el.querySelector("#approve")?.previousElementSibling?.textContent).toContain("Für Arbeit abgerechnet im Jahr 2026");
    expect(el.querySelector(".kv")?.textContent).toContain("Externe Person");
    expect(el.querySelector(".kv")?.textContent).toContain("Stundenansatz");
    expect(el.textContent).toContain("Arbeitsrapport");
    dispose();
  });
  it("let the treasurer book the payments of the approved claims", async () => {
    const { el, dispose, fetch, settle } = await show("/finance/expenses?status=genehmigt", ["expenses"], ["finance.read", "finance.write"]);
    expect(el.querySelector("h1")?.textContent).toBe("Alle Spesen");
    expect([...el.querySelectorAll("table.list tbody tr")].map((tr) => tr.querySelector("td")?.textContent)).toEqual(["S2026-0001"]);
    expect(el.querySelector<HTMLInputElement>("#pain001 input[name=iban]")?.value).toBe("CH52 0900 0000 2500 1234 5");
    expect(el.querySelector<HTMLSelectElement>("#pay select[name=money]")?.value).toBe(BANK.name);
    vi.stubGlobal("confirm", () => true);
    el.querySelector<HTMLFormElement>("#pay")!.requestSubmit();
    await settle();
    const post = fetch.mock.calls.find(([u, i]) => u === "/api/expenses/pay" && i?.method === "POST");
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ ids: ["S2026-0001"], money: BANK.name });
    dispose();
  });
  it("flag a claim the treasurer approved for themselves", async () => {   // self-approval is shown to the auditor
    API["/api/expenses"] = { ...(API["/api/expenses"] as object),
      claims: [claim("S2026-0003", "genehmigt", { member_id: "M0002", self_approved: true }), claim("S2026-0001", "genehmigt")] };
    API["/api/expenses/S2026-0003"] = { claim: claim("S2026-0003", "genehmigt", { member_id: "M0002", self_approved: true,
      decided: "2026-11-22T09:00:00", decided_by: "beat" }), expense_accounts: [MATERIAL], projects: [], closed_through: null };
    const list = await show("/finance/expenses?status=all", ["expenses"], ["finance.read"], ["auditor"]);
    const rows = [...list.el.querySelectorAll("table.list tbody tr")];
    expect(rows.map((tr) => !!tr.querySelector(".badge.self-approved"))).toEqual([true, false]);
    expect(rows[0].textContent).toContain("selbst genehmigt");
    list.dispose();
    const one = await show("/finance/expenses/S2026-0003", ["expenses"], ["finance.read"], ["auditor"]);
    expect(one.el.querySelector(".kv .badge.self-approved")?.textContent).toBe("selbst genehmigt");
    one.dispose();
  });
  it("flag a claim the treasurer paid to themselves", async () => {   // a payout to oneself is shown to the auditor
    API["/api/expenses"] = { ...(API["/api/expenses"] as object),
      claims: [claim("S2026-0003", "bezahlt", { member_id: "M0002", self_paid: true, payment_id: "2026-0042" }),
               claim("S2026-0001", "bezahlt", { payment_id: "2026-0041" })] };
    API["/api/expenses/S2026-0003"] = { claim: claim("S2026-0003", "bezahlt", { member_id: "M0002", self_paid: true,
      payment_id: "2026-0042", txn_id: "2026-0040" }), expense_accounts: [], projects: [], closed_through: null };
    const list = await show("/finance/expenses?status=all", ["expenses"], ["finance.read"], ["auditor"]);
    const rows = [...list.el.querySelectorAll("table.list tbody tr")];
    expect(rows.map((tr) => !!tr.querySelector(".badge.self-paid"))).toEqual([true, false]);
    expect(rows.some((tr) => !!tr.querySelector(".badge.self-approved"))).toBe(false);
    list.dispose();
    const one = await show("/finance/expenses/S2026-0003", ["expenses"], ["finance.read"], ["auditor"]);
    const badge = one.el.querySelector(".kv .badge.self-paid");
    expect(badge?.textContent).toBe("selbst ausbezahlt");
    expect(badge?.closest("dd")?.querySelector("a")?.textContent).toBe("2026-0042");
    one.dispose();
  });
  it("are read-only for the auditor", async () => {
    const { el, dispose } = await show("/finance/expenses", ["expenses"], ["finance.read"], ["auditor"]);
    expect(el.querySelector("#pay")).toBeNull();
    expect(el.querySelector("#pain001")).toBeNull();
    expect(el.textContent).toContain("S2026-0002");
    dispose();
  });
  it("approve a claim with an expense account", async () => {
    const { el, dispose, fetch, settle } = await show("/finance/expenses/S2026-0002", ["expenses"], ["finance.read", "finance.write"]);
    expect(el.querySelector("h1")?.textContent).toContain("Spesen S2026-0002");
    expect(el.querySelector<HTMLImageElement>("img.receipt")?.getAttribute("src")).toBe("/api/expenses/S2026-0002/receipt");
    expect(el.querySelector('a[download]')?.getAttribute("href")).toBe("/api/expenses/S2026-0002/receipt?download=1");
    const form = el.querySelector<HTMLFormElement>("#approve")!;
    (form.elements.namedItem("account") as HTMLSelectElement).value = MATERIAL.name;
    form.requestSubmit();
    await settle();
    const post = fetch.mock.calls.find(([u, i]) => u === "/api/expenses/S2026-0002/approve" && i?.method === "POST");
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ account: MATERIAL.name, date: "2026-11-20", project: "" });
    expect(form.querySelector("select[name=project]")).toBeNull();   // no projects: no field
    dispose();
  });
  it("approve a claim on a project and show it afterwards", async () => {
    API["/api/expenses/S2026-0002"] = { claim: claim("S2026-0002", "eingereicht"), expense_accounts: [MATERIAL],
      projects: [{ key: "konzert", label: "Jahreskonzert" }], closed_through: null };
    const { el, dispose, fetch, settle } = await show("/finance/expenses/S2026-0002", ["expenses"], ["finance.read", "finance.write"]);
    const form = el.querySelector<HTMLFormElement>("#approve")!;
    (form.elements.namedItem("account") as HTMLSelectElement).value = MATERIAL.name;
    (form.elements.namedItem("project") as HTMLSelectElement).value = "konzert";
    form.requestSubmit();
    await settle();
    const post = fetch.mock.calls.find(([u, i]) => u === "/api/expenses/S2026-0002/approve" && i?.method === "POST");
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ project: "konzert" });
    dispose();
    API["/api/expenses/S2026-0002"] = { claim: claim("S2026-0002", "genehmigt", { project: "konzert", project_label: "Jahreskonzert",
      txn_id: "2026-0050" }), expense_accounts: [], projects: [], closed_through: null };
    const done = await show("/finance/expenses/S2026-0002", ["expenses"], ["finance.read"], ["auditor"]);
    expect(done.el.querySelector(".kv")?.textContent).toContain("ProjektJahreskonzert");
    done.dispose();
  });
  it("point to the bank import for booking the payments while it is on", async () => {
    const on = await show("/finance/expenses", ["expenses", "bank"], ["finance.read", "finance.write"]);
    expect(on.el.textContent).toContain("Spesennummer");
    on.dispose();
    const off = await show("/finance/expenses", ["expenses"], ["finance.read", "finance.write"]);
    expect(off.el.textContent).not.toContain("Spesennummer");
    off.dispose();
  });
  it("explain that the module is off", async () => {
    const { el, dispose } = await show("/expenses", [], []);
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect(el.querySelector(".mainnav")?.textContent).not.toContain("Spesen");
    dispose();
  });
});
