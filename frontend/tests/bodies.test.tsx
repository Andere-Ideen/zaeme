// Typed request bodies: the forms stay plain HTML forms, the page turns their fields into the
// route's request model at the call (fields(), checked()). These check what goes over the wire.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { clearFlash } from "../src/flash";
import { cleanup, fill, mount, settle } from "./helpers";

beforeEach(() => {
  adoptLang("de");
  clearFlash();
});
afterEach(cleanup);

const TXN = {
  txn: { id: "2026-0007", date: "2026-03-01", narration: "Druckerpatronen", payee: null, amount: "45.00", kind: "expense",
         document: null, reversed_by: null, postings: [], meta: {}, source: null, project: null },
  closed: false, project_label: null, projects: [], movable: true,
};

describe("request bodies from forms", () => {
  it("send the password change as its model, without the form's hidden username", async () => {
    const { el, writes, close } = await mount("/me/password", { get: { "/api/me/totp": { enabled: false, recovery_left: 0 } } });
    const form = el.querySelector<HTMLFormElement>("form")!;
    fill(form, "old", "alt-passwort-1");
    fill(form, "new", "neu-passwort-1");
    fill(form, "new2", "neu-passwort-1");
    form.requestSubmit();
    await settle();
    expect(writes()).toHaveLength(1);
    expect(writes()[0]).toMatchObject({ method: "POST", url: "/api/me/password" });
    expect(writes()[0].body).toEqual({ old: "alt-passwort-1", new: "neu-passwort-1", new2: "neu-passwort-1" });
    close();
  });
  it("send switching off two-factor login with the password and a code", async () => {
    const { el, writes, close } = await mount("/me/password", {
      get: { "/api/me/totp": { enabled: true, recovery_left: 8 } }, write: () => ({ message: "Ausgeschaltet." }),
    });
    const form = el.querySelector<HTMLFormElement>("form:has([name=code])")!;
    expect(form.querySelector<HTMLInputElement>("[name=code]")!.required).toBe(true);
    fill(form, "password", "demo-passwort-1");
    fill(form, "code", "123456");
    form.requestSubmit();
    await settle();
    expect(writes()[0]).toMatchObject({ method: "POST", url: "/api/me/totp/disable" });
    expect(writes()[0].body).toEqual({ password: "demo-passwort-1", code: "123456" });
    close();
  });
  it("send a reversal with its date and reason", async () => {
    vi.stubGlobal("confirm", () => true);
    const { el, writes, close } = await mount("/finance/txn/2026-0007", {
      get: { "/api/finance/transactions/2026-0007": TXN }, permissions: ["finance.read", "finance.write"],
      write: () => ({ id: "2026-0008", message: "Storniert." }),
    });
    const form = [...el.querySelectorAll<HTMLFormElement>("form")].find((f) => f.elements.namedItem("date"))!;
    fill(form, "reason", "falscher Betrag");
    fill(form, "date", "2026-03-02");
    form.requestSubmit();
    await settle();
    expect(writes()[0]).toMatchObject({ method: "POST", url: "/api/finance/transactions/2026-0007/reverse" });
    expect(writes()[0].body).toEqual({ date: "2026-03-02", reason: "falscher Betrag" });
    close();
  });
  it("send the application's consents as booleans", async () => {
    const { el, writes, close } = await mount("/apply", {
      get: { "/api/apply": { open: true, name: "Testverein", statutes_url: "", privacy_url: "", currency: "CHF", token: "t1",
                             languages: { de: "Deutsch" }, categories: [{ key: "aktiv", label: "Aktiv", fee: "50.00", household: false }] } },
      write: () => ({ message: "Danke!" }),
    });
    const form = el.querySelector<HTMLFormElement>("form")!;
    for (const [k, v] of [["first_name", "Ida"], ["last_name", "Neu"], ["street", "Weg"], ["postcode", "3000"], ["city", "Bern"],
                          ["email", "ida@example.ch"]]) fill(form, k, v);
    (form.elements.namedItem("consent_privacy") as HTMLInputElement).checked = true;
    form.requestSubmit();
    await settle();
    const body = writes()[0].body;
    expect(body).toMatchObject({ token: "t1", first_name: "Ida", city: "Bern", category: "aktiv", phone: "", website: "",
                                 consent_privacy: true, consent_statutes: false });
    expect(Object.values(body).filter((v) => typeof v !== "string" && typeof v !== "boolean")).toEqual([]);
    close();
  });
});
