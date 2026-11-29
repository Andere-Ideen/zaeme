// The invitation (and reset) page /invite/:token: a password to choose, or, for a login linked to
// the provider (module "oidc"), the provider first, with the password optional or not offered at all.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { nav } from "../src/modules/oidc/oidc";
import { cleanup, fill, mount, settle } from "./helpers";

const OIDC = { label: "Vereinskonto", password_login: true };
const PLAIN = { username: "erika", linked: false, provider: "", password_login: true };
const LINKED_ON = { username: "erika", linked: true, provider: "Vereinskonto", password_login: true };
const LINKED_OFF = { ...LINKED_ON, password_login: false };

let assign: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  adoptLang("de");
  flush();
  assign = vi.spyOn(nav, "assign").mockImplementation(() => {});
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

type Oidc = typeof OIDC;
async function open(info: object, lang = "de", oidc: Oidc | undefined = OIDC) {
  const page = await mount("/invite/tok123", { get: { "/api/auth/invite/tok123": info }, anonymous: true,
    modules: ["oidc"], oidc, write: (url) => url.startsWith("/api/auth/oidc/start")
      ? { url: "https://id.example.ch/authorize?state=s" } : { username: "erika", message: "Passwort gesetzt." } });
  if (lang !== "de") {
    adoptLang(lang);   // after the session, which brings German
    await settle();
  }
  return page;
}

const buttons = (el: HTMLElement) => [...el.querySelectorAll("button")].map((b) => b.textContent);

describe("invitation page", () => {
  it("asks for a password as before when the login has no link", async () => {
    const { el, writes } = await open(PLAIN, "de", undefined);
    expect(el.querySelector("p")?.innerHTML).toBe("Lege ein Passwort für dein Login <strong>erika</strong> fest (mind. 10 Zeichen).");
    expect(el.querySelector("details")).toBeNull();
    expect(buttons(el)).toEqual(["Passwort speichern"]);
    expect(el.querySelector("button")?.className).toBe("btn primary block");
    const form = el.querySelector("form")!;
    fill(form, "password", "Erika-Passwort-1");
    fill(form, "password2", "Erika-Passwort-1");
    form.querySelector("button")!.click();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/auth/invite/tok123",
      body: { password: "Erika-Passwort-1", password2: "Erika-Passwort-1" } }]);
  });

  it("is the same page in English without a link", async () => {
    const { el } = await open(PLAIN, "en", undefined);
    expect(el.querySelector("h1")?.textContent).toBe("Welcome!");
    expect(buttons(el)).toEqual(["Save password"]);
  });

  it("leads a linked login to the provider and offers the password as a folded fallback", async () => {
    const { el, writes } = await open(LINKED_ON);
    expect(el.querySelector("p")?.innerHTML).toBe("Dein Login <strong>erika</strong> ist bereits mit Vereinskonto verknüpft. Melde dich damit an.");
    const provider = el.querySelector<HTMLButtonElement>("form.oidc-login button")!;
    expect(provider.textContent).toBe("Anmelden mit Vereinskonto");
    expect(provider.className).toBe("btn primary block");
    const details = el.querySelector("details")!;
    expect(details.open).toBe(false);
    expect(details.querySelector("summary")?.textContent)
      .toBe("Notfall-Passwort für Zäme festlegen (nur falls Vereinskonto ausfällt oder für Export und Umzug)");
    // it says what the password is for: an emergency way in, export and moving to self-hosting
    expect(details.querySelector("p")?.textContent).toBe("Du brauchst kein Passwort: Du meldest dich mit Vereinskonto an. "
      + "Ein Passwort für Zäme ist nur ein Notzugang, falls Vereinskonto ausfällt, und für den Export und den Umzug, "
      + "wenn euer Verein Zäme später selbst betreibt (mind. 10 Zeichen).");
    // the password form sits inside the folded part, secondary and without taking the focus
    expect(details.querySelector("input[name=password]")?.hasAttribute("autofocus")).toBe(false);
    expect(details.querySelector("button")?.className).toBe("btn block");
    expect(el.querySelectorAll("input[name=password]").length).toBe(1);
    provider.click();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/auth/oidc/start", body: { return_to: "/" },
      headers: { "X-CSRF-Token": "tok" } }]);
    expect(assign).toHaveBeenCalledWith("https://id.example.ch/authorize?state=s");
  });

  it("says the same in English", async () => {
    const { el } = await open(LINKED_ON, "en");
    expect(el.querySelector("p")?.innerHTML).toBe("Your login <strong>erika</strong> is already linked to Vereinskonto. Log in with it.");
    expect(el.querySelector("form.oidc-login button")?.textContent).toBe("Log in with Vereinskonto");
    expect(el.querySelector("details summary")?.textContent).toBe("Set an emergency password for Zäme (only if Vereinskonto fails, or for export and moving)");
    expect(el.querySelector("details p")?.textContent).toContain("only an emergency way in if Vereinskonto fails, and for export and moving");
  });

  it("offers no password at all when linked logins sign in with the provider only", async () => {
    const { el } = await open(LINKED_OFF, "de", { ...OIDC, password_login: false });
    expect(el.querySelector("input[name=password]")).toBeNull();
    expect(el.querySelector("details")).toBeNull();
    expect(buttons(el)).toEqual(["Anmelden mit Vereinskonto"]);
    expect(el.querySelector("p")?.textContent).toBe("Dein Login erika ist bereits mit Vereinskonto verknüpft. Melde dich damit an.");
  });

  it("offers no password in English either", async () => {
    const { el } = await open(LINKED_OFF, "en", { ...OIDC, password_login: false });
    expect(el.querySelector("input[name=password]")).toBeNull();
    expect(buttons(el)).toEqual(["Log in with Vereinskonto"]);
  });

  it("sends a login that can neither use a password nor reach the provider to the board", async () => {
    const { el } = await open({ ...PLAIN, provider: "Vereinskonto", password_login: false });
    expect(el.querySelector("input[name=password]")).toBeNull();
    expect(el.querySelector("button")).toBeNull();
    expect(el.querySelector("p")?.textContent)
      .toBe("Dieses Login meldet sich mit Vereinskonto an. Das geht zurzeit nicht; bitte wende dich an den Vorstand.");
  });

  it("escapes the provider's label in the text with markup", async () => {
    const { el } = await open({ ...LINKED_ON, provider: "<b>x</b>" });
    expect(el.querySelector("p strong")?.textContent).toBe("erika");
    expect(el.querySelector("p b")).toBeNull();
  });
});
