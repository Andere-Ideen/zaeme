import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { clearFlash } from "../src/flash";
import { acc, cleanup, fill, META, mount, settle } from "./helpers";

const CASH = acc("Assets:1000-Kasse", "1000 Kasse", "Assets", "money");
const BANK = acc("Assets:1020-Bank", "1020 Bank", "Assets", "money");

const invoice = (over: Record<string, unknown> = {}) => ({
  number: "R2026-0002", member_id: "M0005", member_name: "Erika Jung", date: "2026-02-01", due: "2026-03-31",
  text: "Mitgliederbeitrag 2026", amount: "25.00", base_amount: "20.00", paid: "0.00", open: "25.00",
  status: "überfällig", status_label: "überfällig", reference: "RF0420260002", txn_id: "2026-0003", cancelled: false,
  payments: [], charges: [{ id: "2026-0040", date: "2026-04-15", text: "Mahngebühr", amount: "5.00" }], ...over,
});
const view = (over: Record<string, unknown> = {}, inv: Record<string, unknown> = {}) => ({
  invoice: invoice(inv),
  member: { id: "M0005", name: "Erika Jung", street: "Bahnhofstrasse", house_no: "14", postcode: "3000", city: "Bern" },
  creditor: { name: "Musikverein Zäme", street: "Dorfstrasse", house_no: "1", postcode: "3000", city: "Bern", country: "CH", email: "", iban: "CH4431999123000889012" },
  money: [CASH, BANK], qr_problem: null, reference: "000000000000000000202600029", original: true,
  reminders: [{ level: 1, date: "2026-04-15", due: "2026-05-05", fee: "5.00", original: true }],
  mails: [{ sent: "2026-02-01T08:00:00", subject: "Rechnung R2026-0002" }], ...over,
});

let GET: Record<string, unknown> = {};
const TREASURER = { modules: ["invoices"], permissions: ["finance.read", "finance.write", "members.read"] };

beforeEach(() => {
  adoptLang("de");
  flush();
  GET = { "/api/meta": META, "/api/invoices/R2026-0002": view() };
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  clearFlash();
});

describe("invoice page", () => {
  it("shows the letter with charges, QR part and the archived originals", async () => {
    const { el, close } = await mount("/invoices/R2026-0002", { get: GET, ...TREASURER });
    expect(el.querySelector("h1")?.textContent).toContain("R2026-0002");
    expect(el.querySelector("h1 .badge")?.className).toContain("s-ueberfaellig");
    const rows = [...el.querySelectorAll(".report-table tr")].map((tr) => tr.textContent);
    expect(rows[0]).toContain("20.00");
    expect(rows[1]).toContain("Mahngebühr");
    expect(rows.at(-1)).toContain("25.00 CHF");
    expect(el.querySelector(".addr")?.textContent).toContain("Erika Jung");
    expect(el.querySelector<HTMLImageElement>("img.qrbill")?.getAttribute("src")).toBe("/api/invoices/R2026-0002/qr.svg?lang=de");
    const links = [...el.querySelectorAll("a")].map((a) => a.getAttribute("href"));
    expect(links).toEqual(expect.arrayContaining([
      "/api/invoices/R2026-0002/pdf", "/api/invoices/R2026-0002/original.pdf", "/api/invoices/R2026-0002/reminders/1.pdf",
      "/finance/txn/2026-0003",
    ]));
    expect(el.textContent).toContain("Rechnung R2026-0002");   // the e-mail sent
    close();
  });
  it("lets the treasurer book a payment of the open amount to the bank", async () => {
    const { el, writes, loads, close } = await mount("/invoices/R2026-0002", { get: GET, ...TREASURER });
    const form = el.querySelector<HTMLFormElement>("form")!;
    expect((form.elements.namedItem("amount") as HTMLInputElement).value).toBe("25.00");
    expect((form.elements.namedItem("money") as HTMLSelectElement).value).toBe(BANK.name);
    fill(form, "date", "2026-05-02");
    fill(form, "amount", "20.00");
    const before = loads("/api/invoices/R2026-0002");
    GET["/api/invoices/R2026-0002"] = view({}, { paid: "20.00", open: "5.00", payments: [{ id: "2026-0050", date: "2026-05-02", amount: "20.00", reversed_by: null }] });
    form.requestSubmit();
    form.requestSubmit();   // double click
    await settle();
    expect(writes()).toHaveLength(1);
    const [w] = writes();
    expect(w).toMatchObject({ method: "POST", url: "/api/invoices/R2026-0002/payments", body: { date: "2026-05-02", amount: "20.00", money: BANK.name } });
    expect(w.headers["X-CSRF-Token"]).toBe("tok");
    expect(loads("/api/invoices/R2026-0002")).toBe(before + 1);   // reloaded after booking
    expect(el.querySelector(".flash")?.textContent).toBe("Gespeichert.");
    expect(el.textContent).toContain("2026-0050");
    close();
  });
  it("shows the server's message when the payment is refused", async () => {
    const { el, close } = await mount("/invoices/R2026-0002", {
      get: GET, ...TREASURER, write: () => [422, { message: "Das Geschäftsjahr 2026 ist abgeschlossen." }],
    });
    const form = el.querySelector<HTMLFormElement>("form")!;
    form.requestSubmit();
    await settle();
    expect(el.querySelector(".flash.error")?.textContent).toBe("Das Geschäftsjahr 2026 ist abgeschlossen.");
    expect(form.querySelector<HTMLButtonElement>("button")?.disabled).toBe(false);
    close();
  });
  it("has no payment form for the auditor, and no booking for a plain member", async () => {
    const auditor = await mount("/invoices/R2026-0002", { get: GET, modules: ["invoices"], permissions: ["finance.read"], roles: ["auditor"] });
    expect(auditor.el.querySelector("form")).toBeNull();
    expect(auditor.el.querySelector('a[href="/finance/txn/2026-0003"]')).not.toBeNull();
    auditor.close();
    const member = await mount("/invoices/R2026-0002", { get: GET, modules: ["invoices"], permissions: [], roles: ["member"] });
    expect(member.el.querySelector("form")).toBeNull();
    expect(member.el.querySelector('a[href^="/finance/txn/"]')).toBeNull();
    expect(member.el.querySelector("img.qrbill")).not.toBeNull();
    member.close();
  });
  it("leaves out the QR part of a paid invoice and explains a missing IBAN", async () => {
    GET["/api/invoices/R2026-0002"] = view({}, { paid: "25.00", open: "0.00", status: "bezahlt", status_label: "bezahlt" });
    const paid = await mount("/invoices/R2026-0002", { get: GET, ...TREASURER });
    expect(paid.el.querySelector("img.qrbill")).toBeNull();
    expect(paid.el.querySelector("form")).toBeNull();
    paid.close();
    GET["/api/invoices/R2026-0002"] = view({ qr_problem: "In den Einstellungen fehlt die IBAN." });
    const noIban = await mount("/invoices/R2026-0002", { get: GET, ...TREASURER });
    expect(noIban.el.querySelector("img.qrbill")).toBeNull();
    expect(noIban.el.querySelector(".flash.warn")?.textContent).toBe("In den Einstellungen fehlt die IBAN.");
    noIban.close();
  });
  it("explains that the module is off", async () => {
    const { el, loads, close } = await mount("/invoices/R2026-0002", { get: GET, modules: [], permissions: TREASURER.permissions });
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect(loads("/api/invoices/R2026-0002")).toBe(0);
    close();
  });
});
