import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { setSession, type Session } from "../src/session";

const ALL_MODULES = ["invoices", "reminders", "bank", "mail", "groups"];

function session(permissions: string[] | null, modules = ALL_MODULES): Session {
  return {
    csrf: "x", language: "de", languages: { de: "Deutsch" }, version: "test", modules,
    association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
    user: permissions && { username: "carla", member_id: "M0003", roles: ["member"], name: "Carla", permissions },
  };
}

async function show(permissions: string[] | null, modules = ALL_MODULES) {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { headers: { "content-type": "application/json" } })));
  setSession(session(permissions, modules));
  const Router = createRouter({ routes: [{ path: "/", component: () => <p>start</p> }], history: memoryHistory("/") });
  const el = document.createElement("div");
  const dispose = render(() => <Router>{(p) => <Layout>{p.children}</Layout>}</Router>, el);
  flush();
  await new Promise((r) => setTimeout(r, 0));
  flush();
  return { el, dispose, links: () => [...el.querySelectorAll(".mainnav a")].map((a) => a.textContent) };
}

afterEach(() => vi.unstubAllGlobals());

describe("navigation", () => {
  it("shows a plain member only their own pages", async () => {
    const { links, dispose } = await show([]);
    expect(links()).toContain("Meine Daten");
    expect(links()).toEqual(expect.arrayContaining(["Gruppen", "Termine"]));
    expect(links()).not.toContain("Mitglieder");
    expect(links()).not.toContain("Buchhaltung");
    expect(links()).not.toContain("Logins");
    dispose();
  });
  it("shows finance and administration to the treasurer and admin", async () => {
    const { links, dispose } = await show(["members.read", "finance.read", "users.manage", "settings.manage", "repo.manage"]);
    expect(links()).toEqual(expect.arrayContaining(["Mitglieder", "Buchhaltung", "Rechnungen", "Jahresrechnung", "Logins", "Einstellungen", "Daten & Backup"]));
    dispose();
  });
  it("leaves out the menu entries of switched-off modules", async () => {
    const { links, dispose } = await show(["members.read", "finance.read", "settings.manage"], []);
    expect(links()).not.toContain("Gruppen");
    expect(links()).not.toContain("Termine");
    expect(links()).not.toContain("Rechnungen");
    expect(links()).toEqual(expect.arrayContaining(["Mitglieder", "Buchhaltung", "Jahresrechnung", "Module"]));
    dispose();
  });
  it("has the inventory in the menu for those who read the member list, while the module is on", async () => {
    const board = await show(["members.read"], [...ALL_MODULES, "inventory"]);
    expect(board.links()).toEqual(expect.arrayContaining(["Mitglieder", "Inventar"]));
    board.dispose();
    const member = await show([], [...ALL_MODULES, "inventory"]);
    expect(member.links()).not.toContain("Inventar");
    member.dispose();
    const off = await show(["members.read"]);
    expect(off.links()).not.toContain("Inventar");
    off.dispose();
  });
  it("keeps a plain member's menu in one row, without dropdowns", async () => {
    const { el, dispose } = await show([], [...ALL_MODULES, "assembly", "documents", "events", "addressbooks"]);
    expect(el.querySelector(".mainnav details")).toBeNull();
    expect([...el.querySelectorAll(".mainnav > a")].map((a) => a.textContent))
      .toEqual(expect.arrayContaining(["GV", "Dokumente", "Gruppen", "Termine", "Anlässe", "Adressbücher"]));
    dispose();
  });
  it("groups the board's menu into dropdowns, so it fits with every module on", async () => {
    const all = [...ALL_MODULES, "assembly", "documents", "events", "addressbooks", "inventory", "employment", "tokens", "oidc", "expenses"];
    const { el, links, dispose } = await show(["members.read", "finance.read", "employment.read", "users.manage",
      "settings.manage", "repo.manage", "tokens.manage"], all);
    const groups = [...el.querySelectorAll(".mainnav details.navgroup")];
    expect(groups.map((d) => d.querySelector("summary")?.textContent)).toEqual(["Verein", "Mitglieder", "Finanzen", "Verwaltung"]);
    const inGroup = (label: string) => [...groups.find((d) => d.querySelector("summary")?.textContent === label)!
      .querySelectorAll("a")].map((a) => a.textContent);
    expect(inGroup("Finanzen")).toEqual(["Buchhaltung", "Rechnungen", "Jahresrechnung", "Löhne"]);
    expect(inGroup("Verwaltung")).toEqual(["Logins", "Einstellungen", "Module", "Kalender und Adressbücher",
      "Anmeldung mit OpenID Connect", "Daten & Backup", "API-Tokens"]);
    // the top level keeps only the personal pages
    expect([...el.querySelectorAll(".mainnav > a")].map((a) => a.textContent)).toEqual(["Übersicht", "Meine Daten", "Spesen", "Hilfe"]);
    expect(links()).toContain("Inventar");
    // at most one dropdown is open at a time (the browser does it through the shared name)
    expect(new Set(groups.map((d) => d.getAttribute("name")))).toEqual(new Set(["mainnav"]));
    dispose();
  });
  it("shows a section with a single entry as a plain link", async () => {
    const { el, dispose } = await show(["members.read"], ALL_MODULES);
    const summaries = [...el.querySelectorAll(".mainnav summary")].map((s) => s.textContent);
    expect(summaries).not.toContain("Mitglieder");
    expect([...el.querySelectorAll(".mainnav > a")].map((a) => a.textContent)).toContain("Mitglieder");
    dispose();
  });
  it("closes an open dropdown on a click outside and on Escape", async () => {
    const { el, dispose } = await show(["members.read", "finance.read", "users.manage", "settings.manage", "repo.manage"]);
    document.body.appendChild(el);
    const finance = [...el.querySelectorAll("details")].find((d) => d.querySelector("summary")?.textContent === "Finanzen")!;
    finance.setAttribute("open", "");
    finance.querySelector(".navmenu")!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    expect(finance.hasAttribute("open")).toBe(true);                    // a click inside the menu leaves it open
    document.body.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    expect(finance.hasAttribute("open")).toBe(false);
    finance.setAttribute("open", "");
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    expect(finance.hasAttribute("open")).toBe(false);
    el.remove();
    dispose();
  });
  it("asks for a login when nobody is logged in", async () => {
    const { el, dispose } = await show(null);
    expect(el.querySelector(".topbar")).toBeNull();
    expect(el.querySelector("input[name=password]")).not.toBeNull();
    dispose();
  });
});
