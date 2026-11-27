// Expense claims: a member withdraws an open claim, the treasurer's dashboard card,
// and the help page that explains only the modules that are switched on.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import type { Claim } from "../src/modules/expenses/claims";
import { cleanup, META, mount, settle } from "./helpers";

const claim = (id: string, status: string, over: Partial<Claim> = {}): Claim => ({
  id, member_id: "M0002", member_name: "Beat Kassier", date: "2026-11-20", amount: "48.00", text: "Notenständer",
  kind: "expense", kind_label: "Spesen", hours: null, rate: null, self_employed: false, wage_hint: null, work_year: null, external: false, generated: false,
  status, status_label: status, reason: "", account: null, account_label: null, project: null, project_label: null, txn_id: null,
  payment_id: null, submitted: "2026-11-21T10:00:00", decided: null, decided_by: null, withdrawn: null, self_approved: false,
  self_paid: false, receipt_name: "quittung.pdf", receipt_image: false, has_iban: true, ...over,
});
const MINE = { claims: [claim("S2026-0002", "eingereicht"), claim("S2026-0001", "genehmigt")], member: true, iban: "CH93 0076 2011 6238 5295 7" };
const me = { id: "M0002", first_name: "Beat", last_name: "Kassier", category_label: "Aktiv", status_label: "Mitglied", joined: "2020-01-01" };

beforeEach(() => {
  adoptLang("de");
  flush();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("withdrawing an expense claim", () => {
  it("is offered for open claims only and asks first", async () => {
    const { el, writes } = await mount("/expenses", { modules: ["expenses"], roles: ["member"], get: { "/api/meta": META, "/api/expenses/mine": MINE } });
    const rows = [...el.querySelectorAll("table.list tbody tr")];
    expect(rows.map((tr) => tr.querySelector("button")?.textContent ?? null)).toEqual(["Zurückziehen", null]);
    const ask = vi.fn(() => false);
    vi.stubGlobal("confirm", ask);
    rows[0].querySelector("button")!.click();
    await Promise.resolve();
    expect(ask).toHaveBeenCalledWith(expect.stringContaining("S2026-0002"));
    expect(writes()).toEqual([]);
    vi.stubGlobal("confirm", () => true);
    rows[0].querySelector("button")!.click();
    await new Promise((r) => setTimeout(r, 0));
    expect(writes().map((w) => [w.method, w.url])).toEqual([["POST", "/api/expenses/S2026-0002/withdraw"]]);
  });
  it("is on the claim page for the member whose claim it is, not for the treasurer's other claims", async () => {
    const own = await mount("/finance/expenses/S2026-0002", { modules: ["expenses"], roles: ["member"], get: {
      "/api/meta": META, "/api/expenses/S2026-0002": { claim: claim("S2026-0002", "eingereicht"), expense_accounts: [], projects: [], closed_through: null } } });
    expect([...own.el.querySelectorAll(".pagehead button")].map((b) => b.textContent)).toEqual(["Zurückziehen"]);
    expect(own.el.querySelector('.pagehead a[href="/expenses"]')).not.toBeNull();   // no "all claims" for a member
    own.close();
    const other = await mount("/finance/expenses/S2026-0003", { modules: ["expenses"], permissions: ["finance.read", "finance.write"], get: {
      "/api/meta": META, "/api/expenses/S2026-0003": { claim: claim("S2026-0003", "eingereicht", { member_id: "M0004" }),
        expense_accounts: [], projects: [], closed_through: null } } });
    expect(other.el.querySelector(".pagehead button")).toBeNull();
    expect(other.el.querySelector("#approve")).not.toBeNull();
  });
  it("shows when it was withdrawn", async () => {
    const { el } = await mount("/finance/expenses/S2026-0002", { modules: ["expenses"], roles: ["member"], get: {
      "/api/meta": META, "/api/expenses/S2026-0002": { claim: claim("S2026-0002", "zurückgezogen", { withdrawn: "2026-11-22T08:00:00" }),
        expense_accounts: [], projects: [], closed_through: null } } });
    expect(el.querySelector(".kv")?.textContent).toContain("Zurückgezogen22.11.2026");
    expect(el.querySelector(".badge.s-zurueckgezogen")).not.toBeNull();
    expect(el.querySelector(".pagehead button")).toBeNull();
  });
});

describe("the dashboard card of open claims", () => {
  const card = { submitted: [{ id: "S2026-0002", member_name: "Dario Beispiel", date: "2026-11-20", amount: "48.00", text: "Notenständer" }],
    submitted_count: 1, submitted_sum: "48.00", payable_count: 2, payable_sum: "57.40" };
  it("lists the claims to check with links and the ones to pay", async () => {
    const { el } = await mount("/", { modules: ["expenses"], permissions: ["finance.write"], get: {
      "/api/meta": META, "/api/dashboard": { me, my_invoices: [], expenses: card } } });
    const section = el.querySelector("#open-claims")!;
    expect(section.querySelector("h2")?.textContent).toBe("Offene Spesen");
    expect(section.textContent).toContain("Zu prüfen: 1 (48.00 CHF)");
    expect(section.querySelector('a[href="/finance/expenses/S2026-0002"]')?.textContent).toBe("Notenständer");
    expect(section.textContent).toContain("Genehmigt, noch nicht ausbezahlt: 2 (57.40 CHF)");
  });
  it("says so when nothing waits for a decision", async () => {
    const { el } = await mount("/", { modules: ["expenses"], permissions: ["finance.write"], get: {
      "/api/meta": META, "/api/dashboard": { me, my_invoices: [], expenses: { ...card, submitted: [], submitted_count: 0, submitted_sum: "0.00" } } } });
    expect(el.querySelector("#open-claims")?.textContent).toContain("Keine Spesen zu prüfen.");
  });
  it("is missing when the API sends none", async () => {
    const { el } = await mount("/", { modules: ["expenses"], roles: ["member"], get: { "/api/meta": META, "/api/dashboard": { me, my_invoices: [] } } });
    expect(el.querySelector("#open-claims")).toBeNull();
  });
});

describe("the help page", () => {
  const cards = (el: HTMLElement) => [...el.querySelectorAll("section[id^=help-]")].map((s) => s.id.slice(5));
  it("explains only the modules that are on", async () => {
    const all = ["groups", "budget", "mail", "expenses", "assembly", "households", "donations"];
    const on = await mount("/help", { modules: all, permissions: ["finance.read"], get: { "/api/meta": META } });
    expect(cards(on.el)).toEqual(["totp", "groups", "expenses", "assembly", "circulars", "households", "budget", "projects", "donations"]);
    expect(on.el.querySelector("#help-expenses")?.textContent).toContain("Zurückziehen");
    on.close();
    const off = await mount("/help", { modules: ["expenses"], roles: ["member"], get: { "/api/meta": META } });
    expect(cards(off.el)).toEqual(["totp", "expenses"]);   // projects: only for who sees the books
    expect(off.el.textContent).toContain("Für Mitglieder");
  });
  it("is translated", async () => {
    const { el } = await mount("/help", { modules: ["donations"], get: { "/api/meta": META } });
    adoptLang("fr");   // after the session, which brings German
    await settle();
    expect(el.querySelector("#help-donations h2")?.textContent).toBe("Dons");
    expect(el.querySelector("#help-donations")?.innerHTML).toContain("<strong>Attestation de dons</strong>");
  });
});
