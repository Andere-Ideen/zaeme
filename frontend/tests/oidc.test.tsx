// Module "oidc": the login page's button, the callback page /login/oidc (code and state posted
// once, the second factor, errors), the link on "Meine Daten", the board's page, the logout.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { callbackParams, nav, returnPath, settingsBody } from "../src/modules/oidc/oidc";
import { cleanup, fill, mount, settle } from "./helpers";

const OIDC = { label: "Vereinskonto", password_login: true };
const USER = { username: "anna", member_id: "M0001", roles: ["admin"], name: "Anna", permissions: ["settings.manage"] };
const SESSION = { csrf: "neu", language: "de", languages: { de: "Deutsch" }, version: "test", modules: ["oidc"],
  association: { name: "Testverein", language: "de" }, password_reset: true, oidc: OIDC, user: USER };
const MINE = { available: true, label: "Vereinskonto", linked: false, issuer: "", linked_at: null, by: "", has_password: true,
  needs_code: false, password_login: true };
const CLIENT = { issuer: "https://id.example.ch/realms/verein", client_id: "zaeme", scopes: "openid email profile", label: "",
  button: "id.example.ch", password_login: true, match_email: false, token_auth: "", auth_method: "client_secret_basic",
  managed: "", secret_set: true, secret_set_at: "2026-11-25T09:00:00", secret_problem: "" };
const SETTINGS = { client: CLIENT, redirect_uri: "https://verein.example.ch/login/oidc",
  post_logout_redirect_uri: "https://verein.example.ch/", backchannel_logout_uri: "https://verein.example.ch/api/auth/oidc/backchannel-logout",
  public_address: true, needs_code: false, allow_private: false, allow_http: false, linked: 3 };
const me = { member: { id: "M0001", name: "Anna", status: "active", status_label: "Mitglied", category_label: "" }, invoices: [],
  household_invoices: [], household: null, donations: [], loans: [], documents: [] };
const META = { roles: {}, statuses: {}, permissions: [], self_fields: [], board_fields: [], custom_fields: [], categories: [],
  invoice_statuses: {}, roots: {}, currency: "CHF", languages: { de: "Deutsch" }, mail: false };

let assign: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  adoptLang("de");
  flush();
  assign = vi.spyOn(nav, "assign").mockImplementation(() => {});
  vi.stubGlobal("confirm", () => true);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("oidc helpers", () => {
  it("read the callback, keep the way back inside the app and read the board's form", () => {
    expect(callbackParams("?code=abc&state=xyz")).toEqual({ code: "abc", state: "xyz", error: "" });
    expect(callbackParams("?error=access_denied&state=s")).toEqual({ code: "", state: "s", error: "access_denied" });
    expect(returnPath("/members", "?q=1")).toBe("/members?q=1");
    expect(returnPath("/login", "")).toBe("/");
    expect(returnPath("/login/oidc", "?code=x")).toBe("/");
    const form = document.createElement("form");
    form.innerHTML = `<input name="issuer" value=" https://id.example.ch/realms/verein "><input name="client_id" value="zaeme ">
      <input name="client_secret" value=""><input name="scopes" value="openid email"><input name="label" value="">
      <select name="token_auth"><option value="none" selected></option></select><input name="current_password" value="pw">
      <input type="checkbox" name="password_login"><input type="checkbox" name="match_email" checked>`;
    expect(settingsBody(form)).toEqual({ issuer: "https://id.example.ch/realms/verein", client_id: "zaeme", client_secret: "",
      scopes: "openid email", label: "", token_auth: "none", current_password: "pw", code: "", password_login: false, match_email: true });
  });
});

describe("login page", () => {
  it("offers the provider's button and goes there", async () => {
    const { el, writes } = await mount("/members", { get: {}, anonymous: true, modules: ["oidc"], oidc: OIDC,
      write: () => ({ url: "https://id.example.ch/auth?state=s" }) });
    const button = [...el.querySelectorAll("button")].find((b) => b.textContent === "Anmelden mit Vereinskonto")!;
    expect(button).toBeTruthy();
    expect(el.querySelector("details")).toBeNull();               // the password form stays open
    expect(el.querySelector("input[name=password]")).not.toBeNull();
    button.click();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/auth/oidc/start", body: { return_to: "/members" },
      headers: { "X-CSRF-Token": "tok" } }]);
    expect(assign).toHaveBeenCalledWith("https://id.example.ch/auth?state=s");
  });

  it("folds the password form when linked logins use the provider only", async () => {
    const { el } = await mount("/", { get: {}, anonymous: true, modules: ["oidc"], oidc: { ...OIDC, password_login: false } });
    expect(el.querySelector("details input[name=password]")).not.toBeNull();
    expect(el.querySelector("details summary")?.textContent).toBe("Mit Benutzername und Passwort anmelden");
  });

  it("shows no button without a provider", async () => {
    const { el } = await mount("/", { get: {}, anonymous: true, modules: ["oidc"] });
    expect([...el.querySelectorAll("button")].some((b) => b.textContent?.startsWith("Anmelden mit"))).toBe(false);
  });
});

describe("callback page", () => {
  it("posts code and state once and goes back where the login began", async () => {
    const { el, writes } = await mount("/login/oidc?code=abc&state=xyz", { get: {}, anonymous: true, modules: ["oidc"], oidc: OIDC,
      write: () => ({ ...SESSION, return_to: "/me" }) });
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/auth/oidc/callback", body: { code: "abc", state: "xyz", error: "" },
      headers: { "X-CSRF-Token": "tok" } }]);
    expect(writes().length).toBe(1);
    expect(el.textContent).not.toContain("Anmeldung nicht möglich");
    expect(el.textContent).not.toContain("Anmeldung wird abgeschlossen");
  });

  it("asks for the second factor after the provider", async () => {
    const { el, writes } = await mount("/login/oidc?code=abc&state=xyz", { get: {}, anonymous: true, modules: ["oidc"], oidc: OIDC,
      write: (url) => url.endsWith("/callback") ? { ...SESSION, user: null, totp_required: true, return_to: "/" } : SESSION });
    await settle();
    const form = el.querySelector<HTMLFormElement>("form:has([name=code])")!;
    expect(form).not.toBeNull();
    fill(form, "code", "123456");
    form.requestSubmit();
    await settle();
    expect(writes()[1]).toMatchObject({ method: "POST", url: "/api/auth/totp", body: { code: "123456" } });
  });

  it("shows why the login failed", async () => {
    const { el } = await mount("/login/oidc?code=abc&state=xyz", { get: {}, anonymous: true, modules: ["oidc"], oidc: OIDC,
      write: () => [403, { message: "Mit diesem Konto ist hier keine Anmeldung möglich." }] });
    await settle();
    expect(el.textContent).toContain("Anmeldung nicht möglich");
    expect(el.textContent).toContain("keine Anmeldung möglich");
    expect(el.querySelector("a[href='/']")).not.toBeNull();
  });

  it("does not post without a state", async () => {
    const { el, writes } = await mount("/login/oidc", { get: {}, anonymous: true, modules: ["oidc"], oidc: OIDC });
    await settle();
    expect(writes()).toEqual([]);
    expect(el.textContent).toContain("von vorne an");
  });
});

describe("my data: the link", () => {
  it("links with the own password, then goes to the provider", async () => {
    const { el, writes } = await mount("/me", { modules: ["oidc"], roles: ["member"],
      get: { "/api/me": me, "/api/meta": META, "/api/me/oidc": MINE }, write: () => ({ url: "https://id.example.ch/auth?x" }) });
    expect(el.textContent).toContain("Anmeldung mit Vereinskonto");
    const form = el.querySelector<HTMLFormElement>("#oidc-link form")!;
    expect(form.querySelector("[name=code]")).toBeNull();
    fill(form, "current_password", "mein-pw");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/me/oidc/link", body: { current_password: "mein-pw", code: "" } }]);
    expect(assign).toHaveBeenCalledWith("https://id.example.ch/auth?x");
  });

  it("unlinks with password and second factor", async () => {
    const { el, writes } = await mount("/me", { modules: ["oidc"], roles: ["member"],
      get: { "/api/me": me, "/api/meta": META, "/api/me/oidc": { ...MINE, linked: true, linked_at: "2026-11-20T10:00:00", by: "hosting", needs_code: true } },
      write: () => ({ message: "Die Verknüpfung ist gelöst." }) });
    expect(el.textContent).toContain("Verknüpft seit 20.11.2026");
    expect(el.textContent).toContain("Hosting-Dienst");
    const form = el.querySelector<HTMLFormElement>("#oidc-link form")!;
    fill(form, "current_password", "mein-pw");
    fill(form, "code", "654321");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/me/oidc/unlink", body: { current_password: "mein-pw", code: "654321" } }]);
  });

  it("is hidden without a provider and without the module", async () => {
    const { el } = await mount("/me", { modules: ["oidc"], roles: ["member"],
      get: { "/api/me": me, "/api/meta": META, "/api/me/oidc": { ...MINE, available: false } } });
    expect(el.querySelector("#oidc-link")).toBeNull();
    cleanup();
    const off = await mount("/me", { modules: [], roles: ["member"], get: { "/api/me": me, "/api/meta": META } });
    expect(off.el.querySelector("#oidc-link")).toBeNull();
    expect(off.loads("/api/me/oidc")).toBe(0);
  });
});

describe("board's page", () => {
  const ADMIN = { modules: ["oidc"], roles: ["admin"], permissions: ["settings.manage"] };

  it("shows what to register and saves with the own password", async () => {
    const { el, writes } = await mount("/admin/oidc", { ...ADMIN, get: { "/api/oidc/settings": SETTINGS },
      write: () => ({ message: "Gespeichert." }) });
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).toContain("/admin/oidc");
    expect(el.textContent).toContain("https://verein.example.ch/login/oidc");
    expect(el.textContent).toContain("3 Logins sind verknüpft.");
    const form = el.querySelector<HTMLFormElement>("form:has([name=issuer])")!;
    expect(form.querySelector<HTMLInputElement>("[name=client_secret]")!.value).toBe("");
    expect(form.querySelector<HTMLInputElement>("[name=client_secret]")!.placeholder).toContain("gesetzt am 25.11.2026");
    fill(form, "current_password", "mein-pw");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "PUT", url: "/api/oidc/settings", body: { issuer: CLIENT.issuer, client_id: "zaeme",
      client_secret: "", current_password: "mein-pw", password_login: true, match_email: false } }]);
  });

  it("shows a managed client read-only", async () => {
    const { el } = await mount("/admin/oidc", { ...ADMIN, get: { "/api/oidc/settings": { ...SETTINGS, client: { ...CLIENT, managed: "hosting" } } } });
    expect(el.textContent).toContain("Hosting-Dienst");
    expect(el.querySelector("[name=issuer]")).toBeNull();
    expect(el.querySelector("form[data-confirm]")).toBeNull();
  });

  it("is gated by the module", async () => {
    const { el } = await mount("/admin/oidc", { ...ADMIN, modules: [], get: {} });
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).not.toContain("/admin/oidc");
  });
});

describe("logout", () => {
  it("goes on to the provider's logout after an OIDC login", async () => {
    const { el } = await mount("/", { modules: ["oidc"], get: { "/api/dashboard": { me: null, my_invoices: [] } },
      write: () => ({ ...SESSION, user: null, logout_url: "https://id.example.ch/logout?id_token_hint=x" }) });
    [...el.querySelectorAll("button")].find((b) => b.textContent === "Abmelden")!.click();
    await settle();
    expect(assign).toHaveBeenCalledWith("https://id.example.ch/logout?id_token_hint=x");
  });
});
