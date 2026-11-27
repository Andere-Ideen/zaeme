import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { adoptLang } from "../src/i18n";
import { projectChoices, readProjectRows, resultClass } from "../src/projects";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

const FEST = { key: "sommerfest", label: "Sommerfest", active: true };
const KONZERT = { key: "konzert", label: "Jahreskonzert", active: true };
const line = (key: string | null, label: string, income: string, expenses: string, result: string, active = true) =>
  ({ key, label, active, income, expenses, result, count: 1 });
const RESULTS = {
  fy: "2026", fys: ["2026"], start: "2026-01-01", end: "2026-11-25",
  projects: [line("konzert", "Jahreskonzert", "1280.00", "245.50", "1034.50"), line("altlast", "altlast", "0.00", "20.00", "-20.00", false)],
  none: line(null, "Ohne Projekt", "700.00", "612.00", "88.00"), total: line(null, "Total", "1980.00", "877.50", "1102.50"),
};

describe("project helpers", () => {
  it("read the form rows: ticked rows are active, rows without label are dropped", () => {
    const fd = new FormData();
    const row = (key: string, label: string, i: number, on: boolean) => {
      fd.append("pr_key", key); fd.append("pr_label", label);
      if (on) fd.append("pr_active", String(i));
    };
    row("konzert", " Jahreskonzert ", 0, true);
    row("sommerfest", "Sommerfest", 1, false);
    row("", "", 2, true);                 // the empty new row
    row("", "Vereinsreise", 3, true);
    expect(readProjectRows(fd)).toEqual([
      { key: "konzert", label: "Jahreskonzert", active: true },
      { key: "sommerfest", label: "Sommerfest", active: false },
      { key: "", label: "Vereinsreise", active: true },
    ]);
  });
  it("offer the booking's own project even when it is closed", () => {
    expect(projectChoices([FEST], "sommerfest", "Sommerfest")).toEqual([FEST]);
    expect(projectChoices([FEST], "alt", "Altes Fest")).toEqual([FEST, { key: "alt", label: "Altes Fest", active: false }]);
    expect(projectChoices([FEST], null)).toEqual([FEST]);
  });
  it("mark a loss", () => {
    expect(resultClass({ result: "-0.05" })).toBe("neg");
    expect(resultClass({ result: "0.00" })).toBe("");
  });
});

let API: Record<string, unknown> = {};

async function show(path: string, permissions: string[]) {
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.method && init.method !== "GET" ? { message: "Gespeichert.", projects: [KONZERT] } : API[url.split("?")[0]] ?? {};
    return new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetch);
  setSession({
    csrf: "x", language: "de", languages: { de: "Deutsch" }, version: "test", modules: [], association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
    user: { username: "beat", member_id: "M0002", roles: ["treasurer"], name: "Beat", permissions },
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
    "/api/finance/projects/results": RESULTS,
    "/api/finance/projects": { projects: [{ ...KONZERT, in_use: true }, { ...FEST, active: false, in_use: false }] },
    "/api/finance/accounts": { accounts: [], money: [], roots: {}, projects: [KONZERT, FEST] },
  };
});
afterEach(() => vi.unstubAllGlobals());

describe("projects page", () => {
  it("shows the result per project and saves the list", async () => {
    const { el, dispose, fetch, settle } = await show("/finance/projects", ["finance.read", "finance.write"]);
    const rows = [...el.querySelectorAll(".report-table tbody tr")].map((tr) => [...tr.querySelectorAll("td")].map((td) => td.textContent));
    expect(rows[0]).toEqual(["Jahreskonzert", "1'280.00", "245.50", "1'034.50"]);
    expect(rows[1][0]).toBe("altlast · abgeschlossen");
    expect(el.querySelectorAll(".report-table tbody tr")[1].querySelectorAll("td")[3].classList.contains("neg")).toBe(true);
    expect(rows.at(-1)?.[0]).toBe("Total (wie Erfolgsrechnung)");
    const labels = [...el.querySelectorAll<HTMLInputElement>("#projects input[name=pr_label]")];
    expect(labels.map((i) => i.value)).toEqual(["Jahreskonzert", "Sommerfest", "", ""]);
    labels[2].value = "Vereinsreise";
    el.querySelector<HTMLFormElement>("#projects")!.requestSubmit();
    await settle();
    const put = fetch.mock.calls.find(([u, i]) => u === "/api/finance/projects" && i?.method === "PUT");
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({ projects: [
      { key: "konzert", label: "Jahreskonzert", active: true }, { key: "sommerfest", label: "Sommerfest", active: false },
      { key: "", label: "Vereinsreise", active: true }] });
    dispose();
  });
  it("is read-only for the auditor", async () => {
    const { el, dispose } = await show("/finance/projects", ["finance.read"]);
    expect(el.querySelector("#projects")).toBeNull();
    expect(el.textContent).toContain("#projekt-konzert");
    dispose();
  });
});

describe("booking form", () => {
  it("offers the active projects", async () => {
    const { el, dispose } = await show("/finance/book?kind=expense", ["finance.read", "finance.write"]);
    const select = el.querySelector<HTMLSelectElement>("select[name=project]")!;
    expect([...select.options].map((o) => o.value)).toEqual(["", "konzert", "sommerfest"]);
    dispose();
  });
  it("has no project field while there are no projects", async () => {
    API["/api/finance/accounts"] = { accounts: [], money: [], roots: {}, projects: [] };
    const { el, dispose } = await show("/finance/book", ["finance.read", "finance.write"]);
    expect(el.querySelector("select[name=project]")).toBeNull();
    dispose();
  });
});
