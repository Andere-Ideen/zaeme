import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { clearFlash } from "../src/flash";
import { acc, cleanup, fill, META, mount, settle } from "./helpers";

const BANK = acc("Assets:1020-Bank", "1020 Bank", "Assets", "money");
const POST = acc("Assets:1021-Post", "1021 Post", "Assets", "money");
const FEES = acc("Income:3000-Beitraege", "3000 Beiträge", "Income");
const RENT = acc("Expenses:4500-Miete", "4500 Miete", "Expenses");
const OPEN = acc("Equity:2900-Vortrag", "2900 Vortrag", "Equity");

const line = (index: number, action: string, amount: string, over: Record<string, unknown> = {}) => ({
  index, booked: "2026-05-02", amount, currency: "CHF", reference: "", text: `Zeile ${index + 1}`, counterparty: "Erika Jung",
  action, how: "", by_reference: false, needs_review: false, checked: action === "payment" || action === "booking", notes: [], account: null,
  invoice: null, claim: null, ...over,
});
const INVOICE = {
  number: "R2026-0002", member_id: "M0005", member_name: "Erika Jung", date: "2026-02-01", due: "2026-03-31", text: "Beitrag",
  amount: "20.00", base_amount: "20.00", paid: "0.00", open: "20.00", status: "offen", status_label: "offen",
  reference: "RF0420260002", txn_id: "2026-0003", cancelled: false, payments: [], charges: [],
};
const preview = (over: Record<string, unknown> = {}) => ({
  token: "abc123", meta: { filename: "auszug.xml" }, kind: "camt.053", iban: "CH5604835012345678009", currency: "CHF",
  period: ["2026-05-01", "2026-05-31"],
  lines: [
    line(0, "payment", "20.00", { invoice: INVOICE, how: "QR-Referenz", reference: "RF0420260002" }),
    line(1, "booking", "-450.00", { counterparty: "Gemeinde", text: "Miete Probelokal", needs_review: true, notes: ["Gegenkonto wählen"] }),
    line(2, "duplicate", "30.00", { notes: ["bereits gebucht"] }),
    line(3, "blocked", "15.00", { currency: "EUR", notes: ["Fremdwährung"] }),
  ],
  counts: { payment: 1, claim: 0, booking: 1, duplicate: 1, blocked: 1 },
  money: [BANK, POST], money_selected: BANK.name, remembered: true,
  accounts: { income: [FEES], expenses: [RENT], others: [OPEN] }, projects: [], ...over,
});

let GET: Record<string, unknown> = {};
const TREASURER = { modules: ["bank", "invoices"], permissions: ["finance.read", "finance.write"] };

beforeEach(() => {
  adoptLang("de");
  flush();
  GET = {
    "/api/meta": META,
    "/api/bank/imports": { imported: [{ id: "2026-0060", date: "2026-04-30", narration: "Zahlung R2026-0001", amount: "50.00" }] },
    "/api/bank/imports/abc123": preview(),
  };
  vi.stubGlobal("confirm", vi.fn(() => true));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  clearFlash();
});

describe("bank import", () => {
  it("uploads the camt file and opens its preview", async () => {
    const { el, writes, close } = await mount("/finance/bank", {
      get: GET, ...TREASURER, write: () => ({ token: "abc123" }),
    });
    expect(el.querySelector('a[href="/finance/txn/2026-0060"]')).not.toBeNull();
    const form = el.querySelector<HTMLFormElement>("form")!;
    const file = form.elements.namedItem("file") as HTMLInputElement;
    expect(file.required).toBe(true);
    file.required = false;   // jsdom can't pick a file
    form.requestSubmit();
    await settle();
    expect(writes()).toHaveLength(1);
    expect(writes()[0]).toMatchObject({ method: "POST", url: "/api/bank/imports" });
    expect(writes()[0].body).toBeInstanceOf(FormData);
    expect(el.querySelector("form.bank-import")).not.toBeNull();
    expect(el.textContent).toContain("auszug.xml");
    close();
  });
  it("shows each line with its proposal; only payments and bookings can be booked", async () => {
    const { el, close } = await mount("/finance/bank/abc123", { get: GET, ...TREASURER });
    const rows = [...el.querySelectorAll<HTMLTableRowElement>("table.bank-lines tbody tr")];
    expect(rows.map((r) => r.className)).toEqual(["b-payment", "b-booking b-review", "b-duplicate", "b-blocked"]);
    expect(rows.map((r) => !!r.querySelector("input[type=checkbox]"))).toEqual([true, true, false, false]);
    expect(rows[0].querySelector('a[href="/invoices/R2026-0002"]')).not.toBeNull();
    expect(rows[0].textContent).toContain("erkannt an: QR-Referenz");
    // an expense line offers the expense accounts first
    expect(rows[1].querySelector("optgroup")?.getAttribute("label")).toBe("Aufwand");
    expect(rows[2].textContent).toContain("übersprungen");
    expect(rows[3].textContent).toContain("Fremdwährung");
    expect(el.querySelector<HTMLSelectElement>("select[name=money]")?.value).toBe(BANK.name);
    expect(el.querySelector("input[name=remember]")).toBeNull();   // the IBAN is already mapped
    close();
  });
  it("books the chosen lines after asking and goes to the journal", async () => {
    const { el, writes, close } = await mount("/finance/bank/abc123", {
      get: GET, ...TREASURER, write: () => ({ message: "2 Buchungen erstellt.", account: BANK.name, fy: "2026", booked: 2 }),
    });
    const form = el.querySelector<HTMLFormElement>("form.bank-import")!;
    fill(form, "acc_1", RENT.name);
    fill(form, "text_1", "Miete Mai");
    form.requestSubmit();
    form.requestSubmit();   // double click
    await settle();
    expect(window.confirm).toHaveBeenCalledWith("Ausgewählte Zeilen jetzt buchen?");
    expect(writes()).toHaveLength(1);
    expect(writes()[0]).toMatchObject({
      method: "POST", url: "/api/bank/imports/abc123",
      body: {
        money: BANK.name, remember: false,
        lines: [
          { index: 0, take: true, account: "", text: "", project: "" },
          { index: 1, take: true, account: RENT.name, text: "Miete Mai", project: "" },
        ],
      },
    });
    expect(el.querySelector("h1")?.textContent).not.toBe("Bankdatei importieren");   // on the journal now
    close();
  });
  it("sends nothing when the question is cancelled, and leaves out unticked lines", async () => {
    vi.stubGlobal("confirm", vi.fn(() => false));
    const { el, writes, close } = await mount("/finance/bank/abc123", { get: GET, ...TREASURER });
    const form = el.querySelector<HTMLFormElement>("form.bank-import")!;
    form.requestSubmit();
    await settle();
    expect(writes()).toEqual([]);
    vi.stubGlobal("confirm", vi.fn(() => true));
    form.querySelector<HTMLInputElement>("input[name=take_1]")!.checked = false;
    form.requestSubmit();
    await settle();
    expect((writes()[0].body as { lines: { take: boolean }[] }).lines.map((l) => l.take)).toEqual([true, false]);
    close();
  });
  it("proposes the payment of an expense claim and a project for the other bookings", async () => {
    GET["/api/bank/imports/abc123"] = preview({
      lines: [
        line(0, "claim", "-32.40", { claim: { id: "S2026-0001", member_name: "Erika Jung", amount: "32.40" }, how: "Spesennummer aus der Zahlungsdatei", checked: true }),
        line(1, "booking", "-450.00", { counterparty: "Gemeinde", text: "Miete Probelokal" }),
      ],
      counts: { payment: 0, claim: 1, booking: 1, duplicate: 0, blocked: 0 },
      projects: [{ key: "konzert", label: "Jahreskonzert" }],
    });
    const { el, writes, close } = await mount("/finance/bank/abc123", {
      get: GET, modules: ["bank", "expenses"], permissions: TREASURER.permissions,
      write: () => ({ message: "2 Buchungen erstellt.", account: BANK.name, fy: "2026", booked: 2, payments: 0, claims: 1 }),
    });
    expect(el.textContent).toContain("1 Spesenauszahlungen");
    const rows = [...el.querySelectorAll<HTMLTableRowElement>("table.bank-lines tbody tr")];
    expect(rows[0].className).toBe("b-claim");
    expect(rows[0].querySelector('a[href="/finance/expenses/S2026-0001"]')).not.toBeNull();
    expect(rows[0].textContent).toContain("erkannt an: Spesennummer aus der Zahlungsdatei");
    expect(rows[0].querySelector("select")).toBeNull();          // no account to pick: it is the claim's payment
    expect(rows[1].querySelector("select[name=proj_1]")).not.toBeNull();
    const form = el.querySelector<HTMLFormElement>("form.bank-import")!;
    fill(form, "acc_1", RENT.name);
    fill(form, "proj_1", "konzert");
    form.requestSubmit();
    await settle();
    expect((writes()[0].body as { lines: unknown[] }).lines).toEqual([
      { index: 0, take: true, account: "", text: "", project: "" },
      { index: 1, take: true, account: RENT.name, text: "Miete Probelokal", project: "konzert" },
    ]);
    close();
  });
  it("asks for the bank account of an unknown IBAN and offers to remember it", async () => {
    GET["/api/bank/imports/abc123"] = preview({ money_selected: null, remembered: false });
    const { el, writes, close } = await mount("/finance/bank/abc123", { get: GET, ...TREASURER });
    expect(el.querySelector(".flash.warn")?.textContent).toContain("noch keinem Konto zugeordnet");
    const form = el.querySelector<HTMLFormElement>("form.bank-import")!;
    expect((form.elements.namedItem("money") as HTMLSelectElement).value).toBe("");   // the treasurer must choose
    expect((form.elements.namedItem("remember") as HTMLInputElement).checked).toBe(true);
    fill(form, "money", POST.name);
    form.requestSubmit();
    await settle();
    expect(writes()[0].body).toMatchObject({ money: POST.name, remember: true });
    close();
  });
  it("cancels the import once, however often Cancel is clicked", async () => {
    const { el, writes, close } = await mount("/finance/bank/abc123", { get: GET, ...TREASURER });
    const cancel = [...el.querySelectorAll<HTMLButtonElement>("form.bank-import .actions button")].find((b) => b.type === "button")!;
    cancel.click();
    cancel.click();
    await settle();
    expect(writes()).toEqual([expect.objectContaining({ method: "DELETE", url: "/api/bank/imports/abc123" })]);
    expect(el.querySelector("form.bank-import")).toBeNull();   // back on the upload page
    expect(el.querySelector("input[type=file]")).not.toBeNull();
    close();
  });
  it("shows the server's message when booking fails", async () => {
    const { el, close } = await mount("/finance/bank/abc123", {
      get: GET, ...TREASURER, write: () => [422, { message: "Zeile 2: Gegenkonto fehlt." }],
    });
    el.querySelector<HTMLFormElement>("form.bank-import")!.requestSubmit();
    await settle();
    expect(el.querySelector(".flash.error")?.textContent).toBe("Zeile 2: Gegenkonto fehlt.");
    expect(el.querySelector<HTMLButtonElement>("form.bank-import .btn.primary")?.disabled).toBe(false);
    close();
  });
  it("keeps the chosen bank account when booking fails", async () => {
    GET["/api/bank/imports/abc123"] = preview({ money_selected: "", remembered: false });
    const warn = vi.spyOn(console, "warn");
    const { el, close } = await mount("/finance/bank/abc123", {
      get: GET, ...TREASURER, write: () => [422, { message: "Zeile 2: Gegenkonto fehlt." }],
    });
    const money = el.querySelector<HTMLSelectElement>("form.bank-import select[name=money]")!;
    expect(money.value).toBe("");          // not yet assigned: the treasurer has to choose
    money.value = POST.name;
    el.querySelector<HTMLFormElement>("form.bank-import")!.requestSubmit();
    await settle();
    expect(el.querySelector(".flash.error")?.textContent).toBe("Zeile 2: Gegenkonto fehlt.");
    expect(money.value).toBe(POST.name);
    expect(warn.mock.calls.flat().join(" ")).not.toContain("UNCOMMITTED_INPUT_OVERWRITTEN");
    warn.mockRestore();
    close();
  });
  it("explains that the module is off", async () => {
    const { el, loads, close } = await mount("/finance/bank/abc123", { get: GET, modules: ["invoices"], permissions: TREASURER.permissions });
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect(loads("/api/bank/imports/abc123")).toBe(0);
    close();
  });
});
