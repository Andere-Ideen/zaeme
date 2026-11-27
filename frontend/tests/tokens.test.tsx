// Module "tokens": the API token page (create, shown once, list, revoke), the menu entry and the helpers.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { example, maxExpiry, stamp, stateLabel, tokenBody, type Token } from "../src/modules/tokens/tokens";
import { cleanup, fill, mount, settle } from "./helpers";

const FIN = { key: "finance.read", label: "Buchhaltung und Berichte einsehen" };
const MEM = { key: "members.read", label: "Mitgliederliste sehen" };
const token = (id: string, name: string, more: Partial<Token> = {}): Token => ({
  id, name, user: "beat", by: "Beat Beispiel", scope: [FIN], created: "2026-11-20T09:15:00+01:00",
  expires: "2027-02-18", last_used: null, state: "active", mine: true, ...more,
});
const LIST = { rows: [token("T1a2b3c4d", "Kassabuch", { last_used: "2026-11-24T18:05:12+01:00" }),
  token("T00000001", "Alt", { state: "expired", expires: "2026-11-01" })],
  scopes: [MEM, FIN], all: false, max_days: 366, default_expires: "2027-02-23" };
const BOARD = { modules: ["tokens"], permissions: ["members.read", "finance.read", "tokens.manage"], roles: ["board"] };

beforeEach(() => {
  adoptLang("de");
  flush();
  vi.stubGlobal("confirm", () => true);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("token helpers", () => {
  it("read the form, format times and states, build the example", () => {
    const form = document.createElement("form");
    form.innerHTML = `<input name="name" value=" Website "><input type="checkbox" name="scope" value="members.read" checked>
      <input type="checkbox" name="scope" value="finance.read"><input name="expires" value="2027-01-31">`;
    expect(tokenBody(form)).toEqual({ name: "Website", scope: ["members.read"], expires: "2027-01-31" });
    expect(stamp("2026-11-24T18:05:12+01:00")).toBe("24.11.2026 18:05");
    expect(stamp("2026-11-24")).toBe("24.11.2026");
    expect(stamp(null)).toBe("");
    expect(stateLabel("expired")).toBe("abgelaufen");
    expect(stateLabel("inactive")).toBe("Login inaktiv");
    expect(stateLabel("ended")).toBe("beendet");
    expect(maxExpiry(366, new Date(2026, 10, 25))).toBe("2027-11-26");
    expect(example("https://verein.ch", "zaeme_x", ["finance.read"])).toBe(
      'curl -H "Authorization: Bearer zaeme_x" https://verein.ch/api/finance/journal');
    expect(example("https://verein.ch", "zaeme_x", ["finance.read", "members.read"])).toContain("/api/members");
  });
});

describe("token page", () => {
  it("lists the tokens with their last use and shows a new one once", async () => {
    const { el, writes } = await mount("/tokens", { ...BOARD, get: { "/api/tokens": LIST },
      write: () => [201, { token: token("T99999999", "Website", { scope: [MEM] }), secret: "zaeme_secret123",
        message: "Token «Website» erstellt." }] });
    expect(el.querySelector("h1")?.textContent).toBe("API-Tokens");
    const rows = [...el.querySelectorAll("table.list tbody tr")].map((tr) => tr.textContent);
    expect(rows[0]).toContain("Kassabuch");
    expect(rows[0]).toContain("24.11.2026 18:05");
    expect(rows[1]).toContain("abgelaufen");
    expect(rows[1]).toContain("nie");
    expect(el.querySelector("table.list thead")?.textContent).not.toContain("Login");   // own tokens only
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).toContain("/tokens");

    const form = el.querySelector<HTMLFormElement>("form.form-grid")!;
    expect(form.querySelector<HTMLInputElement>("[name=expires]")?.value).toBe("2027-02-23");
    fill(form, "name", "Website");
    form.querySelector<HTMLInputElement>("input[value='members.read']")!.checked = true;
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/tokens", headers: { "X-CSRF-Token": "tok" },
      body: { name: "Website", scope: ["members.read"], expires: "2027-02-23" } }]);
    expect(el.querySelector<HTMLInputElement>("input.copy")?.value).toBe("zaeme_secret123");
    expect(el.querySelector("code")?.textContent).toContain("/api/members");
  });

  it("revokes after asking", async () => {
    const { el, writes } = await mount("/tokens", { ...BOARD, get: { "/api/tokens": LIST },
      write: () => ({ message: "Token «Kassabuch» widerrufen." }) });
    const button = [...el.querySelectorAll("button")].find((b) => b.textContent === "Token widerrufen")!;
    button.click();
    await settle();
    expect(writes()).toMatchObject([{ method: "DELETE", url: "/api/tokens/T1a2b3c4d" }]);
  });

  it("shows every login's tokens to an admin", async () => {
    const { el } = await mount("/tokens", { ...BOARD, roles: ["admin"], get: { "/api/tokens": { ...LIST, all: true,
      rows: [token("T1", "Kassabuch", { mine: false })] } } });
    expect(el.querySelector("table.list thead")?.textContent).toContain("Login");
    expect(el.querySelector("table.list tbody")?.textContent).toContain("Beat Beispiel");
  });

  it("explains a switched-off module and has no menu entry", async () => {
    const { el } = await mount("/tokens", { modules: [], permissions: ["finance.read"], get: {} });
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).not.toContain("/tokens");
  });
});
