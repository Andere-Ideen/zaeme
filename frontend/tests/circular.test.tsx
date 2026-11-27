import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { adoptLang } from "../src/i18n";
import { describeFilter, fromSearch, toSearch } from "../src/modules/mail/filter";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

const labels = {
  statuses: [{ key: "active", label: "Mitglied" }, { key: "resigning", label: "Austritt erklärt" }],
  categories: [{ key: "aktiv", label: "Aktivmitglied" }, { key: "jugend", label: "Jugend" }],
  groups: [{ key: "chor", name: "Chor" }],
};

describe("circular filter", () => {
  beforeEach(() => { adoptLang("de"); flush(); });
  it("goes into the URL and back, leaving empty parts out", () => {
    const f = fromSearch({ status: "active,resigning", category: " aktiv ,", group: "" });
    expect(f).toEqual({ statuses: ["active", "resigning"], categories: ["aktiv"], group: "" });
    expect(toSearch(f)).toEqual({ status: "active,resigning", category: "aktiv", group: undefined });
    expect(fromSearch({})).toEqual({ statuses: [], categories: [], group: "" });
    expect(toSearch(fromSearch({}))).toEqual({ status: undefined, category: undefined, group: undefined });
  });
  it("describes a sent circular's filter in words", () => {
    expect(describeFilter({ statuses: ["active"], categories: [], group: "" }, labels)).toBe("Mitglied · Alle Kategorien");
    expect(describeFilter({ statuses: ["active", "resigning"], categories: ["jugend"], group: "chor" }, labels))
      .toBe("Mitglied, Austritt erklärt · Jugend · Chor");
    expect(describeFilter({ statuses: ["gone"], categories: ["x"] }, labels)).toBe("gone · x");   // removed since
  });
});

const API: Record<string, unknown> = {
  "/api/mail/circulars": {
    circulars: [{ id: "abc", date: "2026-11-24T19:02:11+01:00", user: "anna", subject: "Generalversammlung",
      filter: { statuses: ["active"], categories: [], group: "" }, recipients: 4, delivered: 3, without_email: 1, opted_out: 1 }],
    statuses: labels.statuses, default_statuses: ["active", "resigning"], categories: labels.categories, groups: labels.groups,
  },
  "/api/mail/recipients": {
    recipients: [{ id: "M0001", name: "Anna Muster" }, { id: "M0005", name: "Erika Jung" }],
    without_email: [{ id: "M0006", name: "Fritz Ehrenmann" }],
    opted_out: [{ id: "M0004", name: "Dario Beispiel" }],
  },
};

async function show(path: string, modules: string[], permissions: string[]) {
  const fetch = vi.fn(async (url: string) =>
    new Response(JSON.stringify(API[url.split("?")[0]] ?? {}), { headers: { "content-type": "application/json" } }));
  vi.stubGlobal("fetch", fetch);
  setSession({
    csrf: "x", language: "de", languages: { de: "Deutsch" }, version: "test", modules, association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
    user: { username: "anna", member_id: "M0001", roles: ["board"], name: "Anna", permissions },
  });
  const Router = createRouter({ routes, history: memoryHistory(path) });
  const el = document.createElement("div");
  const dispose = render(() => <Router>{(p) => <Layout>{p.children}</Layout>}</Router>, el);
  for (let i = 0; i < 5; i++) {
    flush();
    await new Promise((r) => setTimeout(r, 0));
  }
  flush();
  return { el, dispose, fetch };
}

afterEach(() => vi.unstubAllGlobals());

describe("circular page", () => {
  it("shows who gets the mail, who has no address and who opted out, before sending", async () => {
    const { el, dispose, fetch } = await show("/members/mail?category=aktiv", ["mail", "groups"], ["mail.send", "members.read"]);
    expect(el.textContent).toContain("2 Mitglieder erhalten die E-Mail.");
    expect(el.querySelector(".without-email")?.textContent).toBe("Fritz Ehrenmann");
    expect(el.querySelector(".opted-out")?.textContent).toBe("Dario Beispiel");
    const ticked = (name: string) => [...el.querySelectorAll<HTMLInputElement>(`input[name=${name}]`)].filter((i) => i.checked).map((i) => i.value);
    expect(ticked("status")).toEqual(["active", "resigning"]);           // the default: current members
    expect(ticked("category")).toEqual(["aktiv"]);
    expect(el.querySelector("select[name=group]")).not.toBeNull();
    expect(el.querySelector("#circular button")?.textContent).toBe("An 2 Mitglieder senden");
    expect(el.querySelector(".sent")?.textContent).toContain("Generalversammlung");
    expect(el.querySelector(".sent")?.textContent).toContain("4 Empfänger, 3 zugestellt");
    expect(fetch.mock.calls.some(([u]) => String(u).startsWith("/api/mail/recipients?category=aktiv"))).toBe(true);
    dispose();
  });
  it("explains that the module is off", async () => {
    const { el, dispose } = await show("/members/mail", ["groups"], []);
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect(el.querySelector("#circular")).toBeNull();
    dispose();
  });
});
