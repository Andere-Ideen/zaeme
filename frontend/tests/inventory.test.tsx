// Module "inventory": the list with filters, the item page (lend, take back, retire), the loans on
// "My data" and on the member page.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { filterItems, itemBody, whereIs, type Item } from "../src/modules/inventory/inventory";
import { cleanup, fill, META, mount, settle } from "./helpers";

const item = (id: string, name: string, more: Partial<Item> = {}): Item => ({
  id, name, category: "Instrumente", serial: "", value: null, location: "Probelokal", notes: "", retired: null,
  holder: null, since: null, ...more,
});
const trumpet = item("I0001", "Trompete", { serial: "YTR-551208", value: "850.00", holder: { id: "M0004", name: "Dario Beispiel" }, since: "2026-07-28" });
const stands = item("I0003", "Notenständer", { category: "Material", value: "250.00" });
const flag = item("I0005", "Alte Fahne", { category: "Material", retired: "2026-01-10" });
const LIST = { rows: [trumpet, stands, flag], categories: ["Instrumente", "Material"], total_value: "1100.00", lent: 1 };
const view = (it: Item, loans: unknown[] = []) => ({ item: it, loans, history: [] });
const members = { rows: [{ id: "M0004", first_name: "Dario", last_name: "Beispiel", name: "Dario Beispiel" },
  { id: "M0005", first_name: "Erika", last_name: "Jung", name: "Erika Jung" }] };
const BOARD = { modules: ["inventory"], permissions: ["members.read", "inventory.manage"], roles: ["board"] };
const loan = (item: string, name: string, until: string | null = null) =>
  ({ item, name, category: "Instrumente", serial: "YTR-551208", since: "2026-07-28", until, note: "" });

beforeEach(() => {
  adoptLang("de");
  flush();
  vi.stubGlobal("confirm", () => true);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("inventory helpers", () => {
  it("filter by text, category and state; retired items only on their own", () => {
    const rows = [trumpet, stands, flag];
    expect(filterItems(rows).map((i) => i.id)).toEqual(["I0001", "I0003"]);
    expect(filterItems(rows, "dario").map((i) => i.id)).toEqual(["I0001"]);
    expect(filterItems(rows, "ytr 551").map((i) => i.id)).toEqual(["I0001"]);
    expect(filterItems(rows, "", "Material").map((i) => i.id)).toEqual(["I0003"]);
    expect(filterItems(rows, "", "", "lent").map((i) => i.id)).toEqual(["I0001"]);
    expect(filterItems(rows, "", "", "available").map((i) => i.id)).toEqual(["I0003"]);
    expect(filterItems(rows, "", "", "retired").map((i) => i.id)).toEqual(["I0005"]);
  });
  it("read the form and say where an item is", () => {
    expect(itemBody({ name: " Pauke ", value: "2400", extra: "x" })).toEqual(
      { name: "Pauke", category: "", serial: "", value: "2400", location: "", notes: "" });
    expect(whereIs(trumpet)).toBe("bei Dario Beispiel");
    expect(whereIs(stands)).toBe("verfügbar");
    expect(whereIs(flag)).toBe("ausgemustert");
  });
});

describe("inventory pages", () => {
  it("list the items with who has them and enter a new one", async () => {
    const { el, writes } = await mount("/inventory", { ...BOARD, get: { "/api/inventory": LIST },
      write: () => [201, { item: item("I0006", "Pauke"), message: "Pauke ist als I0006 im Inventar." }] });
    expect(el.querySelector("h1")?.textContent).toBe("Inventar (2)");   // the retired flag is not in the list
    const rows = [...el.querySelectorAll("table.list tbody tr")].map((tr) => tr.textContent);
    expect(rows[0]).toContain("Dario Beispiel");
    expect(rows[1]).toContain("verfügbar");
    expect(el.textContent).toContain("Wert des Inventars: 1'100.00; ausgeliehen: 1");
    expect([...el.querySelectorAll("#inventory-categories option")].map((o) => o.getAttribute("value"))).toEqual(["Instrumente", "Material"]);
    const form = el.querySelector<HTMLFormElement>("form.form-grid")!;
    fill(form, "name", "Pauke");
    fill(form, "value", "2400");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/inventory", headers: { "X-CSRF-Token": "tok" },
      body: { name: "Pauke", value: "2400", category: "" } }]);
  });
  it("show the retired items on request, read-only without inventory.manage", async () => {
    const { el } = await mount("/inventory?show=retired", { modules: ["inventory"], permissions: ["members.read"],
      get: { "/api/inventory": LIST } });
    expect(el.querySelector("h1")?.textContent).toBe("Inventar (1)");
    expect(el.querySelector("tbody")?.textContent).toContain("ausgemustert 10.01.2026");
    expect(el.textContent).not.toContain("Neuer Gegenstand");
  });
  it("lend an available item", async () => {
    const { el, writes } = await mount("/inventory/I0003", { ...BOARD,
      get: { "/api/inventory/I0003": view(stands), "/api/inventory": LIST, "/api/members": members } });
    expect(el.textContent).toContain("Noch nie ausgeliehen.");
    const form = [...el.querySelectorAll<HTMLFormElement>("form")].find((f) => f.querySelector("select[name=member]"))!;
    fill(form, "member", "M0005");
    fill(form, "since", "2026-11-01");
    fill(form, "note", "für das Lager");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/inventory/I0003/lend",
      body: { member: "M0005", since: "2026-11-01", note: "für das Lager" } }]);
  });
  it("take a lent item back, and keep earlier loans in view", async () => {
    const loans = [{ member: "M0004", name: "Dario Beispiel", since: "2026-07-28", until: null, note: "mit Koffer" },
      { member: "M0001", name: "", since: "2025-01-01", until: "2025-03-01", note: "" }];
    const { el, writes } = await mount("/inventory/I0001", { ...BOARD,
      get: { "/api/inventory/I0001": view(trumpet, loans), "/api/inventory": LIST, "/api/members": members } });
    expect(el.textContent).toContain("bei Dario Beispiel");
    expect(el.querySelector("select[name=member]")).toBeNull();              // lent: no second loan
    const retire = [...el.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent === "Ausmustern")!;
    expect(retire.disabled).toBe(true);                                       // only after the return
    const rows = [...el.querySelectorAll("table.list tbody tr")].map((tr) => tr.textContent);
    expect(rows[0]).toContain("ausgeliehen");
    expect(rows[1]).toContain("M0001");                                       // the member's data is gone: only the number
    const back = [...el.querySelectorAll<HTMLFormElement>("form")].find((f) => f.querySelector("input[name=date]"))!;
    fill(back, "date", "2026-11-20");
    back.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/inventory/I0001/return", body: { date: "2026-11-20" } }]);
  });
  it("retire an item that is back", async () => {
    const { el, writes } = await mount("/inventory/I0003", { ...BOARD,
      get: { "/api/inventory/I0003": view(stands), "/api/inventory": LIST, "/api/members": members } });
    [...el.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent === "Ausmustern")!.click();
    await settle();
    expect(writes()).toMatchObject([{ method: "PUT", url: "/api/inventory/I0003", body: { retired: true } }]);
  });
  it("label the value with the association's currency, new item and item page", async () => {
    const meta = { ...META, currency: "EUR" };
    const valueLabel = (el: HTMLElement) => el.querySelector("input[name=value]")?.closest("label")?.querySelector("span")?.textContent;
    const list = await mount("/inventory", { ...BOARD, get: { "/api/meta": meta, "/api/inventory": LIST } });
    expect(valueLabel(list.el)).toBe("Wert (EUR)");
    list.close();
    const page = await mount("/inventory/I0003", { ...BOARD,
      get: { "/api/meta": meta, "/api/inventory/I0003": view(stands), "/api/inventory": LIST, "/api/members": members } });
    expect(valueLabel(page.el)).toBe("Wert (EUR)");
  });
  it("are read-only without inventory.manage", async () => {
    const { el } = await mount("/inventory/I0003", { modules: ["inventory"], permissions: ["members.read"],
      get: { "/api/inventory/I0003": view(stands), "/api/inventory": LIST } });
    expect(el.querySelector("select[name=member]")).toBeNull();
    expect(el.textContent).not.toContain("Speichern");
    expect(el.querySelector<HTMLInputElement>("input[name=name]")?.readOnly).toBe(true);
  });
  it("are explained on the help page while the module is on", async () => {
    const on = await mount("/help", { modules: ["inventory"], get: { "/api/meta": META } });
    expect(on.el.querySelector("#help-inventory h2")?.textContent).toBe("Inventar");
    on.close();
    const off = await mount("/help", { modules: [], get: { "/api/meta": META } });
    expect(off.el.querySelector("#help-inventory")).toBeNull();
  });
  it("explain that the module is off", async () => {
    const { el } = await mount("/inventory", { modules: [], permissions: ["members.read"], get: {} });
    expect(el.textContent).toContain("Modul ausgeschaltet");
  });
});

describe("loans of a member", () => {
  const dario = { id: "M0004", first_name: "Dario", last_name: "Beispiel", category_label: "Aktivmitglied", status_label: "Mitglied", joined: "2024-01-01" };
  const me = (loans: unknown[]) => ({ member: dario, invoices: [], household_invoices: [], household: null, donations: [], loans });
  it("are on My data when the module is on", async () => {
    const { el } = await mount("/me", { modules: ["inventory"], roles: ["member"],
      get: { "/api/meta": META, "/api/me": me([loan("I0001", "Trompete"), loan("I0004", "Festzelt", "2026-10-19")]) } });
    const card = el.querySelector("#my-loans")!;
    expect(card.textContent).toContain("Bei mir ausgeliehen");
    expect(card.textContent).toContain("Trompete YTR-551208");
    expect(card.textContent).toContain("seit 28.07.2026");
    expect(card.textContent).toContain("28.07.2026 bis 19.10.2026");
    expect(card.querySelector("a")).toBeNull();   // members have no inventory pages
  });
  it("are left out without loans or with the module off", async () => {
    const off = await mount("/me", { modules: [], roles: ["member"], get: { "/api/meta": META, "/api/me": me([loan("I0001", "Trompete")]) } });
    expect(off.el.querySelector("#my-loans")).toBeNull();
    off.close();
    const none = await mount("/me", { modules: ["inventory"], roles: ["member"], get: { "/api/meta": META, "/api/me": me([]) } });
    expect(none.el.querySelector("#my-loans")).toBeNull();
  });
  it("are on the member page for the board, with links", async () => {
    const { el } = await mount("/members/M0004", { ...BOARD, get: { "/api/meta": META,
      "/api/members/M0004": { member: dario, login: null, invoices: [], household: null, loans: [loan("I0001", "Trompete")], history: [], purgeable: false } } });
    const card = el.querySelector("#member-loans")!;
    expect(card.querySelector('a[href="/inventory/I0001"]')?.textContent).toBe("Trompete");
    expect(card.querySelector('a[href="/inventory?show=available"]')).not.toBeNull();
  });
});

describe("the dashboard", () => {
  const me = { id: "M0004", first_name: "Dario", last_name: "Beispiel", category_label: "Aktivmitglied", status_label: "Mitglied", joined: "2024-01-01" };
  it("shows the board what is lent out, with links", async () => {
    const { el } = await mount("/", { ...BOARD, get: { "/api/meta": META,
      "/api/dashboard": { me, my_invoices: [], inventory: { lent: 1, items: 3, rows: [trumpet] } } } });
    const card = el.querySelector("#dash-inventory")!;
    expect(card.textContent).toContain("Ausgeliehen: 1 von 3 Gegenständen");
    expect(card.querySelector('a[href="/inventory/I0001"]')?.textContent).toBe("Trompete");
    expect(card.textContent).toContain("Dario Beispiel");
    expect(card.textContent).toContain("seit 28.07.2026");
  });
  it("shows a member what they have borrowed", async () => {
    const { el } = await mount("/", { modules: ["inventory"], roles: ["member"], get: { "/api/meta": META,
      "/api/dashboard": { me, my_invoices: [], my_loans: [loan("I0001", "Trompete")] } } });
    expect(el.querySelector("#dash-my-loans")?.textContent).toContain("Trompete YTR-551208");
    expect(el.querySelector("#dash-inventory")).toBeNull();
  });
  it("has no inventory cards with the module off or nothing lent", async () => {
    const off = await mount("/", { modules: [], roles: ["member"], get: { "/api/meta": META,
      "/api/dashboard": { me, my_invoices: [], my_loans: [loan("I0001", "Trompete")] } } });
    expect(off.el.querySelector("#dash-my-loans")).toBeNull();
    off.close();
    const none = await mount("/", { modules: ["inventory"], roles: ["member"], get: { "/api/meta": META, "/api/dashboard": { me, my_invoices: [] } } });
    expect(none.el.querySelector("#dash-my-loans")).toBeNull();
  });
});
