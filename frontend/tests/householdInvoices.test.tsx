// A household member who is not the contact sees the household's invoice that covers them,
// read-only (no link: the invoice page and its PDF are the contact's), on "My data" and the dashboard.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { adoptLang } from "../src/i18n";
import { cleanup, META, mount } from "./helpers";

const invoice = (number: string, member_id: string, member_name: string, over: Record<string, unknown> = {}) => ({
  number, member_id, member_name, date: "2026-02-01", due: "2026-03-31", text: "Mitgliederbeitrag 2026 (Dario Beispiel, Erika Jung)",
  amount: "70.00", base_amount: "70.00", paid: "0.00", open: "70.00", status: "offen", status_label: "offen", reference: "",
  txn_id: "2026-0003", cancelled: false, payments: [], charges: [], ...over,
});
const erika = { id: "M0002", first_name: "Erika", last_name: "Jung", category_label: "Jugendmitglied", status_label: "Mitglied", joined: "2020-01-01" };
const household = { id: "H0001", name: "Familie Beispiel-Jung", contact: "M0004", contact_name: "Dario Beispiel",
  members: [{ id: "M0004", name: "Dario Beispiel" }, { id: "M0002", name: "Erika Jung" }] };
const covering = invoice("R2026-0003", "M0004", "Dario Beispiel");
const MEMBER = { modules: ["invoices", "households"], roles: ["member"] };

beforeEach(() => {
  adoptLang("de");
  flush();
});
afterEach(cleanup);

describe("household invoices for a covered member", () => {
  it("are listed apart on My data, without a link, with the payer", async () => {
    const own = invoice("R2026-0009", "M0002", "", { text: "Lagerbeitrag", amount: "50.00" });
    const { el } = await mount("/me", { ...MEMBER, get: {
      "/api/meta": META, "/api/me": { member: erika, invoices: [own], household_invoices: [covering], household, donations: [] } } });
    expect(el.textContent).toContain("Rechnungen an deinen Haushalt");
    const table = el.querySelector("table.household-invoices")!;
    expect(table.textContent).toContain("an Dario Beispiel");
    expect(table.textContent).toContain("70.00");
    expect(table.querySelector("a")).toBeNull();                                        // read-only
    expect(el.querySelector('a[href="/invoices/R2026-0009"]')).not.toBeNull();           // her own stays a link
    expect(el.querySelector('a[href="/invoices/R2026-0003"]')).toBeNull();
  });
  it("replace the 'no invoices yet' note when they are the only ones", async () => {
    const { el } = await mount("/me", { ...MEMBER, get: {
      "/api/meta": META, "/api/me": { member: erika, invoices: [], household_invoices: [covering], household, donations: [] } } });
    expect(el.querySelector("table.household-invoices")?.textContent).toContain("an Dario Beispiel");
    expect(el.textContent).not.toContain("Noch keine Rechnungen.");
  });
  it("are left out when there are none", async () => {
    const { el } = await mount("/me", { ...MEMBER, get: {
      "/api/meta": META, "/api/me": { member: erika, invoices: [], household_invoices: [], household, donations: [] } } });
    expect(el.textContent).not.toContain("Rechnungen an deinen Haushalt");
    expect(el.textContent).toContain("Noch keine Rechnungen.");
  });
  it("show on the dashboard among the open invoices", async () => {
    const { el } = await mount("/", { ...MEMBER, get: {
      "/api/meta": META, "/api/dashboard": { me: erika, my_invoices: [], household_invoices: [covering] } } });
    const li = el.querySelector("li.household-invoice")!;
    expect(li.textContent).toContain("an Dario Beispiel (Haushalt)");
    expect(li.querySelector("a")).toBeNull();
    expect(el.textContent).not.toContain("Keine offenen Rechnungen");
  });
});
