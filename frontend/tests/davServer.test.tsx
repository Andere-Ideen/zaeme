// Module "addressbooks": the page "Kalender und Adressbücher" (a CalDAV/CardDAV server): the
// connection form (password write-only, confirmation with the own password), the test, the
// choice per group, a connection managed by the hosting service, the menu entry, the helpers.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { connectionBody, found, mappingBody, options, statusLine } from "../src/modules/addressbooks/davServer";
import { cleanup, fill, mount, settle } from "./helpers";

const SYNC = { kind: "dav", where: "https://dav.example.ch/", at: "2026-11-25T10:15:00", checked: null, result: "3 Sammlungen",
  error: "", pending: false };
const COLLECTIONS = [{ kind: "calendar", href: "https://dav.example.ch/cal/verein/", name: "Vereinskalender" },
  { kind: "addressbook", href: "https://dav.example.ch/book/kontakte/", name: "Kontakte" }];
const GROUPS = [
  { key: "auto-directory", name: "Alle Mitglieder (Vorstand)", auto: true, calendar_possible: false, addressbook: "new",
    calendar: "", addressbook_status: { href: "x", at: "2026-11-25T10:15:00", ok: true, count: 6, conflicts: 0, error: "" },
    calendar_status: null },
  { key: "chor", name: "Chor", auto: false, calendar_possible: true, addressbook: "", calendar: "https://dav.example.ch/cal/verein/",
    addressbook_status: null, calendar_status: null },
];
const CONNECTION = { url: "https://dav.example.ch/", carddav_url: "", username: "verein", enabled: true, auto_create: true,
  managed: "", password_set: true, password_set_at: "2026-11-24T09:00:00", password_problem: "" };
const SERVER = { connection: CONNECTION, files_instead: false, allow_private: false, allow_http: false, needs_code: false,
  check: { at: "2026-11-25T10:00:00", ok: true, errors: [], caldav: true, carddav: true, current: true },
  check_pending: false, collections: COLLECTIONS, groups: GROUPS, sync: SYNC };
const EMPTY = { ...SERVER, connection: null, check: null, collections: [], groups: GROUPS };
const ADMIN = { modules: ["groups", "addressbooks"], roles: ["admin"], permissions: ["settings.manage", "members.read"] };

beforeEach(() => {
  adoptLang("de");
  flush();
  vi.stubGlobal("confirm", () => true);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("DAV server helpers", () => {
  it("read the forms and describe the state", () => {
    const form = document.createElement("form");
    form.innerHTML = `<input name="url" value=" https://dav.example.ch/ "><input name="carddav_url" value="">
      <input name="username" value="verein "><input name="password" value=""><input name="current_password" value="pw">
      <input type="checkbox" name="enabled" checked><input type="checkbox" name="auto_create">`;
    expect(connectionBody(form)).toEqual({ url: "https://dav.example.ch/", carddav_url: "", username: "verein", password: "",
      current_password: "pw", code: "", enabled: true, auto_create: false });
    const map = document.createElement("form");
    map.innerHTML = `<select name="addressbook:auto-directory"><option value="new" selected></option></select>
      <select name="addressbook:chor"><option value=""></option></select>
      <select name="calendar:chor"><option value="https://dav.example.ch/cal/verein/" selected></option></select>`;
    expect(mappingBody(map, GROUPS)).toEqual({ addressbook: { "auto-directory": "new", chor: "" },
      calendar: { chor: "https://dav.example.ch/cal/verein/" } });
    expect(options("calendar", COLLECTIONS, "https://dav.example.ch/cal/zaeme-chor/").map((o) => o.label))
      .toEqual(["– nicht abgleichen –", "Neu anlegen", "Vereinskalender", "von Zäme angelegt"]);
    expect(options("addressbook", COLLECTIONS, "new").map((o) => o.value)).toEqual(["", "new", "https://dav.example.ch/book/kontakte/"]);
    expect(found(COLLECTIONS)).toBe("Gefunden: 1 Kalender, 1 Adressbücher");
    expect(statusLine(GROUPS[0].addressbook_status)).toBe("6 Einträge, 25.11.2026 10:15");
    expect(statusLine({ href: "", at: null, ok: false, count: 0, conflicts: 0, error: "Antwort 500" })).toBe("Fehler: Antwort 500");
  });
});

describe("DAV server page", () => {
  it("sets up a connection with the own password and an app password", async () => {
    const { el, writes } = await mount("/admin/dav", { ...ADMIN, get: { "/api/address-books/server": EMPTY },
      write: () => ({ message: "Gespeichert. Die Verbindung wird jetzt getestet." }) });
    expect(el.querySelector("h1")?.textContent).toBe("Kalender und Adressbücher");
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).toContain("/admin/dav");
    expect(el.textContent).toContain("App-Passwort");
    expect(el.textContent).not.toContain("Pro Gruppe");
    const form = el.querySelector<HTMLFormElement>("form:has([name=url])")!;
    fill(form, "url", "https://cloud.example.ch/remote.php/dav");
    fill(form, "username", "verein");
    fill(form, "password", "app-pw");
    fill(form, "current_password", "mein-pw");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "PUT", url: "/api/address-books/server", headers: { "X-CSRF-Token": "tok" },
      body: { url: "https://cloud.example.ch/remote.php/dav", username: "verein", password: "app-pw", current_password: "mein-pw",
        enabled: true, auto_create: true } }]);
    expect(el.querySelector("[name=code]")).toBeNull();
  });

  it("shows the connection without its password, the test and the choice per group", async () => {
    const { el, writes } = await mount("/admin/dav", { ...ADMIN, get: { "/api/address-books/server": { ...SERVER, needs_code: true } },
      write: () => ({ message: "Gespeichert." }) });
    const pw = el.querySelector<HTMLInputElement>("form:has([name=url]) [name=password]")!;
    expect(pw.value).toBe("");
    expect(pw.placeholder).toContain("gesetzt am 24.11.2026");
    expect(el.querySelectorAll("[name=code]").length).toBe(2);           // save and remove both ask for it
    expect(el.textContent).toContain("Verbindung in Ordnung");
    expect(el.textContent).toContain("Gefunden: 1 Kalender, 1 Adressbücher");
    expect(el.textContent).toContain("6 Einträge");
    const chor = el.querySelector<HTMLSelectElement>("[name='calendar:chor']")!;
    expect(chor.value).toBe("https://dav.example.ch/cal/verein/");
    expect(el.querySelector("[name='calendar:auto-directory']")).toBeNull();
    const map = el.querySelector<HTMLFormElement>("form:has([name='addressbook:chor'])")!;
    map.querySelector<HTMLSelectElement>("[name='addressbook:chor']")!.value = "new";
    map.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "PUT", url: "/api/address-books/server/collections",
      body: { addressbook: { "auto-directory": "new", chor: "new" }, calendar: { chor: "https://dav.example.ch/cal/verein/" } } }]);
    [...el.querySelectorAll("button")].find((b) => b.textContent === "Verbindung testen")!.click();
    await settle();
    expect(writes()[1]).toMatchObject({ method: "POST", url: "/api/address-books/server/check" });
  });

  it("asks to enter the password again after a key change and removes with confirmation", async () => {
    const { el, writes } = await mount("/admin/dav", { ...ADMIN,
      get: { "/api/address-books/server": { ...SERVER, connection: { ...CONNECTION, password_problem: "key" } } },
      write: () => ({ message: "Die Verbindung ist entfernt." }) });
    expect(el.textContent).toContain("Bitte das Passwort neu eingeben");
    expect(el.querySelector<HTMLInputElement>("form:has([name=url]) [name=password]")!.placeholder).toBe("");
    const form = el.querySelector<HTMLFormElement>("form[data-confirm]")!;
    fill(form, "current_password", "mein-pw");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/address-books/server/remove",
      body: { current_password: "mein-pw", code: "" } }]);
  });

  it("shows a connection of the hosting service read-only", async () => {
    const { el } = await mount("/admin/dav", { ...ADMIN,
      get: { "/api/address-books/server": { ...SERVER, connection: { ...CONNECTION, managed: "hosting" } } } });
    expect(el.textContent).toContain("Hosting-Dienst");
    expect(el.querySelector("[name=url]")).toBeNull();
    expect(el.querySelector("form[data-confirm]")).toBeNull();
    expect(el.querySelector("[name='addressbook:chor']")).not.toBeNull();     // the choice per group stays the board's
  });

  it("has no menu entry without the module", async () => {
    const { el } = await mount("/admin/dav", { ...ADMIN, modules: ["groups"], get: {} });
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).not.toContain("/admin/dav");
  });
});
