import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { adoptLang } from "../src/i18n";
import { byState, candidates, memberNames, suggestName, type Household } from "../src/modules/households/households";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

const link = (id: string, name: string, until: string | null = null) =>
  ({ id, name, category_label: "Aktivmitglied", status_label: "Mitglied", since: "2026-11-25", until });
const family: Household = {
  id: "H0001", name: "Familie Beispiel-Jung", contact: "M0004", contact_name: "Dario Beispiel",
  members: [link("M0004", "Dario Beispiel"), link("M0005", "Erika Jung")], former: [link("M0001", "Anna Muster", "2026-11-25")],
};
const empty: Household = { ...family, id: "H0002", name: "Alt", contact: "", contact_name: "", members: [], former: [] };
const member = (id: string, first_name: string, last_name: string) => ({ id, first_name, last_name, name: `${first_name} ${last_name}` });

describe("household helpers", () => {
  it("offer only members who are in no household now", () => {
    const members = [member("M0001", "Anna", "Muster"), member("M0004", "Dario", "Beispiel"), member("M0005", "Erika", "Jung")];
    expect(candidates(members, [family, empty]).map((m) => m.id)).toEqual(["M0001"]);   // Anna left the household
  });
  it("suggest a name, list members and split off dissolved households", () => {
    expect(suggestName(member("M0001", "Anna", "Muster"))).toBe("Haushalt Muster");
    expect(suggestName(undefined)).toBe("");
    expect(memberNames(family)).toBe("Dario Beispiel, Erika Jung");
    expect(byState([family, empty])).toEqual({ current: [family], dissolved: [empty] });
  });
});

let API: Record<string, unknown> = {};

async function show(path: string, modules: string[], permissions: string[]) {
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.method && init.method !== "GET" ? { message: "Gespeichert.", household: family } : API[url.split("?")[0]] ?? {};
    return new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal("confirm", () => true);
  setSession({
    csrf: "x", language: "de", languages: { de: "Deutsch" }, version: "test", modules, association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
    user: { username: "anna", member_id: "M0001", roles: ["board"], name: "Anna", permissions },
  });
  const Router = createRouter({ routes, history: memoryHistory(path) });
  const el = document.createElement("div");
  const dispose = render(() => <Router>{(p) => <Layout>{p.children}</Layout>}</Router>, el);
  const settle = async () => {
    for (let i = 0; i < 5; i++) {
      flush();
      await new Promise((r) => setTimeout(r, 0));
    }
    flush();
  };
  await settle();
  return { el, dispose, fetch, settle };
}

beforeEach(() => {
  adoptLang("de");
  flush();
  API = {
    "/api/households": { rows: [family, empty] },
    "/api/households/H0001": { household: family, invoices: [], history: [] },
    "/api/members": { rows: [member("M0001", "Anna", "Muster"), member("M0004", "Dario", "Beispiel")] },
  };
});
afterEach(() => vi.unstubAllGlobals());

describe("household pages", () => {
  it("list households and offer a new one for a free member", async () => {
    const { el, dispose } = await show("/households", ["invoices", "households"], ["members.read", "members.write"]);
    expect(el.querySelector("h1")?.textContent).toBe("Haushalte (1)");
    expect(el.querySelector("tbody")?.textContent).toContain("Dario Beispiel, Erika Jung");
    expect(el.textContent).toContain("Aufgelöste Haushalte (1)");
    const options = [...el.querySelectorAll<HTMLOptionElement>("select[name=member] option")].map((o) => o.value);
    expect(options).toEqual(["M0001"]);
    expect(el.querySelector<HTMLInputElement>("input[name=name]")?.value).toBe("Haushalt Muster");
    dispose();
  });
  it("keep a typed name when another contact is chosen, and preselect ?member=", async () => {   // choosing a contact must not reset the other fields
    API["/api/members"] = { rows: [member("M0001", "Anna", "Muster"), member("M0002", "Beat", "Muster"), member("M0003", "Carla", "Graf")] };
    const warn = vi.spyOn(console, "warn");
    const { el, dispose, settle } = await show("/households?member=M0003", ["invoices", "households"], ["members.read", "members.write"]);
    const select = el.querySelector<HTMLSelectElement>("select[name=member]")!;
    const name = el.querySelector<HTMLInputElement>("input[name=name]")!;
    expect(select.value).toBe("M0003");
    expect(name.value).toBe("Haushalt Graf");
    select.value = "M0001";                 // the untouched name follows the contact
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(name.value).toBe("Haushalt Muster");
    name.value = "Meine WG";
    select.value = "M0002";                 // same suggestion: the typed name stays
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(name.value).toBe("Meine WG");
    expect(warn.mock.calls.flat().join(" ")).not.toMatch(/UNCOMMITTED_INPUT_OVERWRITTEN|STRICT_READ_UNTRACKED/);
    warn.mockRestore();
    dispose();
  });
  it("unlink a member and keep the former ones in view", async () => {
    const { el, dispose, fetch, settle } = await show("/households/H0001", ["invoices", "households"], ["members.read", "members.write"]);
    expect(el.querySelector("h1")?.textContent).toContain("Familie Beispiel-Jung");
    expect(el.textContent).toContain("Früher in diesem Haushalt");
    const erika = [...el.querySelectorAll("tbody tr")].find((tr) => tr.textContent?.includes("Erika"))!;
    erika.querySelector("form")!.requestSubmit();
    await settle();
    expect(fetch.mock.calls.some(([u, i]) => u === "/api/households/H0001/members/M0005/unlink" && i?.method === "POST")).toBe(true);
    dispose();
  });
  it("are read-only without members.write", async () => {
    const { el, dispose } = await show("/households/H0001", ["invoices", "households"], ["members.read"]);
    expect(el.textContent).not.toContain("Lösen");
    expect(el.textContent).not.toContain("Mitglied hinzufügen");
    dispose();
  });
  it("explain that the module is off", async () => {
    const { el, dispose } = await show("/households", ["invoices"], ["members.read"]);
    expect(el.textContent).toContain("Modul ausgeschaltet");
    dispose();
  });
});
