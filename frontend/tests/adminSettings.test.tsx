import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { clearFlash } from "../src/flash";
import { cleanup, fill, META, mount, settle } from "./helpers";

const SETTINGS = () => ({
  name: "Musikverein Zäme", street: "Dorfstrasse", house_no: "1", postcode: "3000", city: "Bern", country: "CH",
  email: "vorstand@example.ch", iban: "CH4431999123000889012", fiscal_year_start_month: 1, resignation_notice_months: 6,
  member_retention_years: 5, commercial_register: false, envelope_window: "right", statutes_url: "", privacy_url: "", language: "de",
  reminders: {
    pay_days: 20,
    levels: [
      { after_days: 10, fee: "0.00", title: "", text: "" },
      { after_days: 20, fee: "5.00", title: "2. Mahnung", text: "Bitte zahle bis %(due)s." },
    ],
  },
  categories: [
    { key: "aktiv", label: "Aktivmitglied", fee: "50.00", household: false },
    { key: "familie", label: "Familienmitgliedschaft", fee: "80.00", household: true },
  ],
  member_fields: [{ key: "instrument", label: "Instrument", type: "choice", options: ["Trompete", "Posaune"], member_visible: true, member_editable: true }],
  assembly_notice_days: 20, assembly_majority: "present",
  donation_exemption: "Steuerbefreit seit 2020.", donation_signer: "Beat Kassier",
  majorities: { present: "Mehrheit der Anwesenden", cast: "Mehrheit der Stimmen", two_thirds: "Zwei Drittel" },
  languages: { de: "Deutsch", fr: "Français" }, qr_problem: null,
});
const MAIL = { enabled: false, module: true, dry_run: false, host: "", port: 587, sender: "", queued: 0, failed: [], recent: [] };
const ADMIN = { permissions: ["settings.manage", "members.read"], roles: ["admin"] };

let GET: Record<string, unknown> = {};

beforeEach(() => {
  adoptLang("de");
  flush();
  GET = { "/api/meta": META, "/api/admin/settings": SETTINGS(), "/api/admin/mail": MAIL };
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  clearFlash();
});

const settingsForm = (el: HTMLElement) => el.querySelector<HTMLFormElement>("form.grid.two")!;
const put = (writes: () => { method: string; url: string; body: unknown }[]) =>
  writes().find((w) => w.method === "PUT" && w.url === "/api/admin/settings")?.body as Record<string, unknown>;

describe("settings page", () => {
  it("saves the association, the categories and a new one, then reloads the session", async () => {
    const all = ["reminders", "households", "assembly", "donations"];
    const { el, writes, loads, close } = await mount("/admin/settings", { get: GET, modules: all, ...ADMIN });
    const form = settingsForm(el);
    expect((form.elements.namedItem("name") as HTMLInputElement).value).toBe("Musikverein Zäme");
    fill(form, "city", "Thun");
    fill(form, "resignation_notice_months", "3");
    // the empty last row adds a category
    const keys = form.querySelectorAll<HTMLInputElement>("input[name=cat_key]");
    keys[2].value = "passiv";
    form.querySelectorAll<HTMLInputElement>("input[name=cat_label]")[2].value = "Passivmitglied";
    form.querySelectorAll<HTMLInputElement>("input[name=cat_fee]")[2].value = "30.00";
    form.querySelectorAll<HTMLInputElement>("input[name=cat_household]")[2].checked = true;
    const sessions = loads("/api/session");
    form.requestSubmit();
    form.requestSubmit();   // double click
    await settle();
    expect(writes().filter((w) => w.method === "PUT")).toHaveLength(1);
    const body = put(writes);
    expect(body).toMatchObject({
      name: "Musikverein Zäme", city: "Thun", resignation_notice_months: 3, member_retention_years: 5,
      fiscal_year_start_month: 1, commercial_register: false, envelope_window: "right", language: "de",
      categories: [
        { key: "aktiv", label: "Aktivmitglied", fee: "50.00", household: false },
        { key: "familie", label: "Familienmitgliedschaft", fee: "80.00", household: true },
        { key: "passiv", label: "Passivmitglied", fee: "30.00", household: true },
      ],
      member_fields: [{ key: "instrument", label: "Instrument", type: "choice", options: ["Trompete", "Posaune"], member_visible: true, member_editable: true }],
      assembly_notice_days: 20, assembly_majority: "present",
      donation_exemption: "Steuerbefreit seit 2020.", donation_signer: "Beat Kassier",
    });
    expect(writes()[0].headers["X-CSRF-Token"]).toBe("tok");
    expect(loads("/api/session")).toBe(sessions + 1);
    expect(el.querySelector(".flash")?.textContent).toBe("Gespeichert.");
    // the "new" fields are emptied after saving, so a second save doesn't add the category twice
    expect(settingsForm(el).querySelector<HTMLInputElement>("input[name=cat_key][data-new]")?.value).toBe("");
    // and the new row's "per household" tick too, so the next category isn't per household unasked
    const tick = settingsForm(el).querySelector<HTMLInputElement>("input[name=cat_household][data-new]");
    expect(tick?.checked).toBe(false);
    expect(tick?.value).toBe("2");
    close();
  });
  it("keeps the reminder letter texts and drops an empty new level", async () => {
    const { el, writes, close } = await mount("/admin/settings", { get: GET, modules: ["reminders"], ...ADMIN });
    const form = settingsForm(el);
    expect(form.querySelectorAll("input[name=rem_after]")).toHaveLength(3);   // two levels and an empty one
    fill(form, "rem_pay_days", "30");
    form.requestSubmit();
    await settle();
    expect(put(writes).reminders).toEqual({
      pay_days: 30,
      levels: [
        { after_days: 10, fee: "0.00", title: "", text: "" },
        { after_days: 20, fee: "5.00", title: "2. Mahnung", text: "Bitte zahle bis %(due)s." },
      ],
    });
    close();
  });
  it("sends nothing for switched-off modules, so their stored settings stay", async () => {
    const { el, writes, close } = await mount("/admin/settings", { get: GET, modules: [], ...ADMIN });
    const form = settingsForm(el);
    expect(form.querySelector("input[name=rem_after]")).toBeNull();
    expect(form.querySelector("input[name=cat_household]")).toBeNull();
    expect(form.querySelector("[name=assembly_notice_days]")).toBeNull();
    expect(form.querySelector("[name=donation_exemption]")).toBeNull();
    expect(el.textContent).not.toContain("E-Mail-Versand");
    form.requestSubmit();
    await settle();
    const body = put(writes);
    expect(body.reminders).toBeNull();
    expect(body.categories).toEqual([
      { key: "aktiv", label: "Aktivmitglied", fee: "50.00" }, { key: "familie", label: "Familienmitgliedschaft", fee: "80.00" },
    ]);
    expect(body).not.toHaveProperty("assembly_notice_days");
    expect(body).not.toHaveProperty("donation_exemption");
    close();
  });
  it("shows the server's message and lets the user try again", async () => {
    const { el, close } = await mount("/admin/settings", {
      get: GET, ...ADMIN, write: () => [422, { message: "Die IBAN ist ungültig." }],
    });
    const form = settingsForm(el);
    form.requestSubmit();
    await settle();
    expect(el.querySelector(".flash.error")?.textContent).toBe("Die IBAN ist ungültig.");
    expect(form.querySelector<HTMLButtonElement>(".actions button")?.disabled).toBe(false);
    close();
  });
  it("warns when the QR-bill can't be made and shows the mail status", async () => {
    GET["/api/admin/settings"] = { ...SETTINGS(), qr_problem: "In den Einstellungen fehlt die IBAN." };
    GET["/api/admin/mail"] = { ...MAIL, enabled: true, dry_run: true, sender: "vorstand@example.ch", queued: 2 };
    const { el, writes, close } = await mount("/admin/settings", { get: GET, modules: ["mail"], ...ADMIN });
    expect(el.querySelector(".flash.warn")?.textContent).toBe("In den Einstellungen fehlt die IBAN.");
    expect(el.textContent).toContain("Testmodus");
    const test = el.querySelector<HTMLFormElement>("form.inline")!;
    fill(test, "to", "anna@example.ch");
    test.requestSubmit();
    await settle();
    expect(writes()).toEqual([expect.objectContaining({ method: "POST", url: "/api/admin/mail/test", body: { to: "anna@example.ch" } })]);
    close();
  });
});
