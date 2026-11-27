import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { adoptLang } from "../src/i18n";
import { clearFlash } from "../src/flash";
import { batchUrl, counted, donorBody, donorGroups, isMember, minimumValue, needsReceipt, openReceipts, receiptLabel, receiptState, receiptUrl, withdrawable, yearRows,
  type DonationRow, type Donor, type ReceiptRow } from "../src/modules/donations/donations";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

const acc = (name: string, display: string, root: string) =>
  ({ name, label: display, display, root, number: display.slice(0, 4), role: "", parent: null });
const BANK = acc("Assets:1020-Bank", "1020 Bank", "Assets");
const GIFTS = acc("Income:3100-Spenden", "3100 Spenden", "Income");
const row = (id: string, donor: string, name: string, amount: string, reversed_by: string | null = null): DonationRow => ({
  id, date: "2026-07-01", donor, name, amount, text: "Spende", account: GIFTS.name, account_label: GIFTS.display,
  project: null, project_label: null, reversed_by,
});
const issued = (number: string, more: Partial<ReceiptRow> = {}): ReceiptRow => ({
  number, donor: "D0001", name: "Gertrud Gönner", year: 2026, date: "2027-01-15", count: 1, total: "500.00",
  replaces: null, replaced_by: null, outdated: false, voided: false, archived: true, ...more,
});
const gertrud: Donor = {
  id: "D0001", name: "Gertrud Gönner", organisation: "", first_name: "Gertrud", last_name: "Gönner", street: "Lindenweg",
  house_no: "3", postcode: "3000", city: "Bern", country: "CH", email: "", language: "", note: "",
};

describe("donation helpers", () => {
  it("split the donor choice into members and external donors", () => {
    const groups = donorGroups([{ id: "M0001", name: "Anna" }, { id: "D0001", name: "Gertrud" }, { id: "M0002", name: "Beat" }]);
    expect(groups.members.map((p) => p.id)).toEqual(["M0001", "M0002"]);
    expect(groups.external.map((p) => p.id)).toEqual(["D0001"]);
    expect(isMember("M0001")).toBe(true);
    expect(isMember("D0001")).toBe(false);
  });
  it("build links to the receipts", () => {
    expect(receiptUrl("D0001", 2026)).toBe("/api/donations/receipt.pdf?donor=D0001&year=2026");
    expect(receiptUrl("D0001", 2026, "2026-D0001-2")).toBe("/api/donations/receipt.pdf?donor=D0001&year=2026&number=2026-D0001-2");
    expect(batchUrl(2026)).toBe("/api/donations/receipts.pdf?year=2026");
    expect(batchUrl(2026, "1a2b3c4d")).toBe("/api/donations/receipts.pdf?year=2026&batch=1a2b3c4d");
    expect(minimumValue("0")).toBe("");
    expect(minimumValue("1'000")).toBe("1000");
    expect(minimumValue("50,5")).toBe("50.5");
    expect(minimumValue("viel")).toBe("viel");   // the API says what is wrong
  });
  it("tell issued, outdated and replaced receipts apart", () => {
    expect(needsReceipt({ receipt: null, outdated: false })).toBe(true);
    expect(needsReceipt({ receipt: "2026-D0001", outdated: true })).toBe(true);
    expect(needsReceipt({ receipt: "2026-D0001", outdated: false })).toBe(false);
    expect(receiptLabel("2026-D0001")).toBe("Bestätigung 2026-D0001 (PDF)");
    expect(receiptLabel(null)).toBe("Entwurf (PDF)");
    expect(receiptState(issued("2026-D0001", { replaced_by: "2026-D0001-2" }))).toBe("ersetzt durch 2026-D0001-2");
    expect(receiptState(issued("2026-D0001-2", { outdated: true }))).toBe("veraltet");
    expect(receiptState(issued("2026-D0001-2"))).toBe("gültig");
    expect(receiptState(issued("2026-D0001", { voided: true }))).toBe("widerrufen");   // withdrawn, whatever else it says
  });
  it("count the receipts of donors with all donations reversed as open", () => {
    const rows = [{ donor: "M0001", receipt: "2026-M0001", outdated: false }];
    expect(openReceipts(rows, [issued("2026-M0001", { donor: "M0001" })])).toBe(0);
    expect(openReceipts(rows, [issued("2026-D0001", { outdated: true })])).toBe(1);        // D0001 has no row any more
    expect(openReceipts(rows, [issued("2026-D0001", { voided: true })])).toBe(0);
    expect(openReceipts(rows, [issued("2026-D0001", { outdated: true, replaced_by: "2026-D0001-2" })])).toBe(0);
  });
  it("offer a donor's receipt for withdrawal once all donations of its year are reversed", () => {
    const years = [{ year: 2026 }];
    const old = issued("2025-D0001", { year: 2025, outdated: true });
    expect(withdrawable(years, [old]).map((r) => r.number)).toEqual(["2025-D0001"]);
    expect(withdrawable(years, [issued("2026-D0001", { outdated: true })])).toEqual([]);          // 2026 still has donations
    expect(withdrawable(years, [issued("2025-D0001", { year: 2025, voided: true })])).toEqual([]);
    expect(withdrawable(years, [issued("2025-D0001", { year: 2025 })])).toEqual([]);              // not outdated: matches the books
    expect(yearRows([{ year: 2027 }, { year: 2024 }], [old]).map((r) => [r.year, !!r.voidable])).toEqual([[2027, false], [2025, true], [2024, false]]);
  });
  it("read the donor form and leave out reversed donations", () => {
    expect(donorBody({ last_name: " Gönner ", city: "Bern", extra: "x" })).toEqual({
      organisation: "", first_name: "", last_name: "Gönner", street: "", house_no: "", postcode: "", city: "Bern", country: "",
      email: "", language: "", note: "",
    });
    expect(counted([row("2026-0001", "D0001", "G", "5.00"), row("2026-0002", "D0001", "G", "5.00", "2026-0003")])).toHaveLength(1);
  });
});

let API: Record<string, unknown> = {};
/** The messages after an action (not the page's own warning boxes). */
const flashes = (el: HTMLElement) => [...el.querySelectorAll(".flash[role=status]")].map((f) => f.textContent);

async function show(path: string, modules: string[], permissions: string[]) {
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.method && init.method !== "GET"
      ? { message: "Gespeichert.", id: "2026-0020", donor: gertrud, issued: ["2026-M0001"], batch: "1a2b3c4d" }
      : API[url.split("?")[0]] ?? {};
    return new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal("confirm", () => true);
  vi.stubGlobal("scrollTo", () => {});   // the router scrolls after navigating; jsdom has no scrolling
  setSession({
    csrf: "x", language: "de", languages: { de: "Deutsch", fr: "Français" }, version: "test", modules, association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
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
    "/api/donations": {
      year: 2026, years: [2026, 2025], total: "600.00", exemption: false,
      rows: [{ donor: "M0001", name: "Anna Muster", member: true, count: 1, total: "100.00", receipt: null, outdated: false },
        { donor: "D0001", name: "Gertrud Gönner", member: false, count: 1, total: "500.00", receipt: "2026-D0001", outdated: true }],
      donations: [row("2026-0015", "M0001", "Anna Muster", "100.00"), row("2026-0014", "D0001", "Gertrud Gönner", "500.00")],
      receipts: [issued("2026-D0001", { outdated: true })],
      choices: [{ id: "M0001", name: "Anna Muster" }, { id: "D0001", name: "Gertrud Gönner" }],
      money_accounts: [BANK], income_accounts: [GIFTS], income_account: GIFTS.name, projects: [],
    },
    "/api/donations/donors": { rows: [{ ...gertrud, last_donation: "2026-07-01" }] },
    "/api/donations/donors/D0001": {
      donor: gertrud, member: false, years: [{ year: 2026, count: 1, total: "500.00", receipt: "2026-D0001-2", outdated: false }],
      donations: [row("2026-0014", "D0001", "Gertrud Gönner", "500.00")],
      receipts: [issued("2026-D0001-2", { replaces: "2026-D0001" }), issued("2026-D0001", { replaced_by: "2026-D0001-2" })],
      delete_after: "2031-07-01", deletable: false, history: [],
    },
    "/api/donations/donors/M0001": {
      donor: { ...gertrud, id: "M0001", name: "Anna Muster", first_name: "Anna", last_name: "Muster" }, member: true, years: [],
      donations: [], receipts: [], delete_after: null, deletable: false, history: [],
    },
  };
});
afterEach(() => {
  vi.unstubAllGlobals();
  clearFlash();
});

describe("donation pages", () => {
  it("list the year per donor, warn without exemption text and book a donation", async () => {
    const { el, dispose, fetch, settle } = await show("/donations", ["donations"], ["finance.read", "finance.write", "members.read"]);
    expect(el.querySelector("h1")?.textContent).toBe("Spenden 2026");
    expect(el.querySelector("tbody")?.textContent).toContain("Gertrud Gönner");
    expect(el.textContent).toContain("Text zur Steuerbefreiung");
    const receipt = [...el.querySelectorAll<HTMLAnchorElement>("a")].find((a) => a.href.includes("donor=D0001"));
    expect(receipt?.getAttribute("href")).toBe("/api/donations/receipt.pdf?donor=D0001&year=2026");
    expect(receipt?.textContent).toBe("Bestätigung 2026-D0001 (PDF)");
    const groups = [...el.querySelectorAll("select[name=donor] optgroup")].map((g) => g.getAttribute("label"));
    expect(groups).toEqual(["Externe Spender/innen", "Mitglieder"]);
    const form = el.querySelector<HTMLSelectElement>("select[name=donor]")!.form!;
    form.querySelector<HTMLSelectElement>("select[name=donor]")!.value = "D0001";
    form.querySelector<HTMLInputElement>("input[name=amount]")!.value = "50";
    form.requestSubmit();
    await settle();
    const call = fetch.mock.calls.find(([u, i]) => u === "/api/donations" && i?.method === "POST");
    expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({ donor: "D0001", amount: "50", money: BANK.name, account: GIFTS.name });
    dispose();
  });
  it("issue the receipts of the year and offer the new ones for printing", async () => {
    const { el, dispose, fetch, settle } = await show("/donations", ["donations"], ["finance.read", "finance.write", "members.read"]);
    expect(el.textContent).toContain("Entwurf (PDF)");                        // Anna: not issued yet
    expect(el.querySelector(".badge.warn")?.textContent).toBe("veraltet");   // Gertrud: a donation changed
    const button = [...el.querySelectorAll("button")].find((b) => b.textContent === "Bestätigungen ausstellen (2)")!;
    expect(button.disabled).toBe(false);
    button.form!.querySelector<HTMLInputElement>("input[name=minimum]")!.value = "1'000";
    button.form!.requestSubmit();
    await settle();
    const call = fetch.mock.calls.find(([u, i]) => u === "/api/donations/receipts" && i?.method === "POST");
    expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({ year: 2026, minimum: "1000" });
    const link = [...el.querySelectorAll<HTMLAnchorElement>("a")].find((a) => a.textContent === "Neu ausgestellte Bestätigungen öffnen (PDF)");
    expect(link?.getAttribute("href")).toBe("/api/donations/receipts.pdf?year=2026&batch=1a2b3c4d");
    // one donor at a time
    [...el.querySelectorAll("button")].find((b) => b.textContent === "Ausstellen")!.click();
    await settle();
    const one = fetch.mock.calls.filter(([u, i]) => u === "/api/donations/receipts" && i?.method === "POST").at(-1);
    expect(JSON.parse(String(one?.[1]?.body))).toEqual({ year: 2026, donors: ["M0001"] });
    expect(el.textContent).toContain("Ausgestellte Bestätigungen 2026");
    dispose();
  });
  it("offer to withdraw a receipt whose donations were all reversed; receipt links open without opener", async () => {
    const overview = API["/api/donations"] as Record<string, unknown>;
    API["/api/donations"] = { ...overview, rows: [], donations: [], receipts: [issued("2026-D0001", { outdated: true })] };
    const { el, dispose } = await show("/donations", ["donations"], ["finance.read", "finance.write", "members.read"]);
    const button = [...el.querySelectorAll("button")].find((b) => b.textContent === "Bestätigungen ausstellen (1)")!;
    expect(button.disabled).toBe(false);
    const blank = [...el.querySelectorAll<HTMLAnchorElement>("a[target=_blank]")];
    expect(blank.length).toBeGreaterThan(0);
    expect(blank.filter((a) => a.rel !== "noopener")).toEqual([]);
    dispose();
  });
  it("show no booking form to the auditors", async () => {
    const { el, dispose } = await show("/donations", ["donations"], ["finance.read"]);
    expect(el.textContent).not.toContain("Spende buchen");
    expect(el.textContent).not.toContain("Ausstellen");
    expect(el.textContent).not.toContain("Bestätigungen ausstellen");
    expect(el.textContent).toContain("Alle ausgestellten Bestätigungen drucken (PDF)");
    expect(el.querySelector("a[href='/donations/donors/D0001']")).toBeNull();   // no addresses without members.read
    dispose();
  });
  it("add an external donor", async () => {
    const { el, dispose, fetch, settle } = await show("/donations/donors", ["donations"], ["finance.read", "finance.write", "members.read"]);
    expect(el.querySelector("tbody")?.textContent).toContain("Gertrud Gönner");
    const form = el.querySelector<HTMLInputElement>("input[name=organisation]")!.form!;
    form.querySelector<HTMLInputElement>("input[name=organisation]")!.value = "Beck AG";
    form.requestSubmit();
    await settle();
    const call = fetch.mock.calls.find(([u, i]) => u === "/api/donations/donors" && i?.method === "POST");
    expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({ organisation: "Beck AG", country: "CH" });
    expect(el.querySelector("h1")?.textContent).toBe("Spenden 2026");          // on to the donations
    expect(flashes(el)).toEqual(["Gespeichert."]);   // the message comes along with the redirect
    dispose();
  });
  it("delete a donor after the retention period and say so on the list", async () => {
    const detail = API["/api/donations/donors/D0001"] as Record<string, unknown>;
    API["/api/donations/donors/D0001"] = { ...detail, deletable: true };
    const { el, dispose, fetch, settle } = await show("/donations/donors/D0001", ["donations"], ["finance.read", "finance.write", "members.read"]);
    [...el.querySelectorAll("button")].find((b) => b.textContent === "Angaben löschen")!.form!.requestSubmit();
    await settle();
    expect(fetch.mock.calls.some(([u, i]) => u === "/api/donations/donors/D0001" && i?.method === "DELETE")).toBe(true);
    expect(el.querySelector("tbody")?.textContent).toContain("Gertrud Gönner");   // the donor list
    expect(flashes(el)).toEqual(["Gespeichert."]);
    dispose();
  });
  it("show a donor with receipts per year, deletion only after the retention period", async () => {
    const { el, dispose } = await show("/donations/donors/D0001", ["donations"], ["finance.read", "finance.write", "members.read"]);
    expect(el.querySelector("h1")?.textContent).toContain("Gertrud Gönner");
    expect(el.textContent).toContain("01.07.2031");
    expect(el.textContent).not.toContain("Angaben löschen");
    expect(el.querySelector<HTMLInputElement>("input[name=last_name]")?.readOnly).toBe(false);
    expect(el.textContent).toContain("Bestätigung 2026-D0001-2 (PDF)");
    expect(el.textContent).toContain("ersetzt durch 2026-D0001-2");
    const old = [...el.querySelectorAll<HTMLAnchorElement>("a")].find((a) => a.textContent === "2026-D0001");
    expect(old?.getAttribute("href")).toBe("/api/donations/receipt.pdf?donor=D0001&year=2026&number=2026-D0001");
    expect(el.textContent).not.toContain("Neu ausstellen");   // the receipt matches the books
    dispose();
  });
  it("withdraw a donor's receipt from the donor page when all donations of the year were reversed", async () => {
    API["/api/donations/donors/D0001"] = {
      ...(API["/api/donations/donors/D0001"] as Record<string, unknown>), years: [],
      donations: [row("2026-0014", "D0001", "Gertrud Gönner", "500.00", "2026-0016")],
      receipts: [issued("2026-D0001", { outdated: true })],
    };
    const { el, dispose, fetch, settle } = await show("/donations/donors/D0001", ["donations"], ["finance.read", "finance.write", "members.read"]);
    const row2026 = el.querySelector("tr.voidable")!;
    expect(row2026.textContent).toContain("alle storniert");
    expect(row2026.querySelector("a")?.getAttribute("href")).toBe("/api/donations/receipt.pdf?donor=D0001&year=2026&number=2026-D0001");
    expect(el.textContent).not.toContain("Noch keine Spenden.");
    [...row2026.querySelectorAll("button")].find((b) => b.textContent === "Widerrufen")!.click();
    await settle();
    const call = fetch.mock.calls.find(([u, i]) => u === "/api/donations/receipts" && i?.method === "POST");
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ year: 2026, donors: ["D0001"] });
    dispose();
  });
  it("show the withdrawal to the auditors without the button", async () => {
    API["/api/donations/donors/D0001"] = {
      ...(API["/api/donations/donors/D0001"] as Record<string, unknown>), years: [], receipts: [issued("2026-D0001", { outdated: true })],
    };
    const { el, dispose } = await show("/donations/donors/D0001", ["donations"], ["finance.read", "members.read"]);
    expect(el.querySelector("tr.voidable")?.textContent).toContain("alle storniert");
    expect(el.textContent).not.toContain("Widerrufen");
    dispose();
  });
  it("send to the member page for a member's address", async () => {
    const { el, dispose } = await show("/donations/donors/M0001", ["donations"], ["finance.read", "members.read"]);
    expect(el.querySelector("a[href='/members/M0001']")).not.toBeNull();
    expect(el.querySelector("input[name=last_name]")).toBeNull();
    dispose();
  });
  it("explain that the module is off", async () => {
    const { el, dispose } = await show("/donations", [], ["finance.read"]);
    expect(el.textContent).toContain("Modul ausgeschaltet");
    dispose();
  });
});
