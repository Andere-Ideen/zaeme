// The external modules' frontends (src/moduleRegistry.ts): collected from a glob, their routes
// behind the module gate, their entries in core's slots only while the module is on, each in its
// own error boundary, and their labels translated with their own catalogs first.
import { flush } from "solid-js";
import { afterEach, describe, expect, it } from "vitest";
import { adoptLang } from "../src/i18n";
import { collect, moduleRoutes } from "../src/moduleRegistry";
import { defineModule, N_ } from "../src/plugin-api";
import { cleanup, META, mount, settle } from "./helpers";

const me = { id: "M0002", first_name: "Beat", last_name: "B", name: "Beat B" };

function Card() {
  return <section class="card"><h2>Turnier</h2></section>;
}
function Early() {
  return <section class="card"><h2>Zuerst</h2></section>;
}
function Broken(): never {
  throw new Error("kaputt");
}

const tournament = defineModule({
  key: "tournament",
  catalogs: { fr: { "Auslosung": "Tirage au sort" } },
  routes: [
    { path: "/tournament", component: () => <h1>Auslosung</h1> },
    { path: "/members", component: () => <h1>gestohlen</h1> },   // outside /tournament: left out
  ],
  menu: [
    { section: "verein", label: N_("Auslosung"), href: "/tournament" },
    { section: "admin", label: N_("Turnier-Einstellungen"), href: "/tournament/settings", when: () => false },
  ],
  dashboard: [{ order: 50, component: Card }, { order: 10, component: Early }, { order: 60, component: Broken }],
  help: [{ title: N_("Auslosung"), component: () => <p>So geht's.</p> }],
});

afterEach(() => {
  cleanup();
  adoptLang("de");
  flush();
});

describe("module registry", () => {
  it("collects modules whose key matches the folder and whose API version fits", () => {
    const glob = {
      "./modules/external/tournament/index.tsx": { default: tournament },
      "./modules/external/other/index.tsx": { default: defineModule({ key: "wrong" }) },
      "./modules/external/future/index.tsx": { default: defineModule({ key: "future", api: [2, 0] }) },
    };
    expect(collect(glob).map((m) => m.key)).toEqual(["tournament"]);
  });

  it("keeps a module's routes under its own prefix", () => {
    const paths = moduleRoutes([tournament], (_key, c) => c).map((r) => r.path);
    expect(paths).toEqual(["/tournament"]);
  });

  it("shows the page and the menu entry only while the module is on", async () => {
    const off = await mount("/tournament", { get: {}, external: [tournament] });
    expect(off.el.textContent).toContain("Modul ausgeschaltet");
    expect(off.el.querySelector(".mainnav")?.textContent).not.toContain("Auslosung");
    off.close();
    const on = await mount("/tournament", { get: {}, external: [tournament], modules: ["tournament"] });
    expect(on.el.querySelector("h1")?.textContent).toBe("Auslosung");
    const links = [...on.el.querySelectorAll(".mainnav a")].map((a) => a.textContent);
    expect(links).toContain("Auslosung");
    expect(links).not.toContain("Turnier-Einstellungen");          // its `when` says no
  });

  it("sorts the dashboard cards and keeps a broken card to itself", async () => {
    const { el } = await mount("/", {
      get: { "/api/meta": META, "/api/dashboard": { me, my_invoices: [] } },
      external: [tournament], modules: ["tournament"],
    });
    const titles = [...el.querySelectorAll(".card h2")].map((h) => h.textContent);
    expect(titles.indexOf("Zuerst")).toBeLessThan(titles.indexOf("Turnier"));
    expect(el.textContent).toContain("Fehler im Modul tournament: kaputt");
    expect(el.querySelector("h1")?.textContent).toContain("Grüezi");   // the rest of the page works
  });

  it("translates a module's labels with its catalogs first", async () => {
    const { el } = await mount("/help", {
      get: { "/api/instance": { name: "", language: "de", languages: {}, version: "t", provisioned: true, source_url: "", modules: [] } },
      external: [tournament], modules: ["tournament"],
    });
    adoptLang("fr");
    await settle();
    expect([...el.querySelectorAll(".mainnav a")].map((a) => a.textContent)).toContain("Tirage au sort");
    expect([...el.querySelectorAll(".card h2")].map((h) => h.textContent)).toContain("Tirage au sort");
  });

  it("lists the extensions and their source on the help page", async () => {
    const { el } = await mount("/help", {
      get: { "/api/instance": { name: "", language: "de", languages: {}, version: "0.2.0-beta", provisioned: true, source_url: "",
        modules: [{ key: "tournament", package: "zaeme-module-tournament", version: "1.2.0", source_url: "https://example.org/t", broken: false }] } },
    });
    const about = el.querySelector("#about")!;
    expect(about.textContent).toContain("Zäme 0.2.0-beta");
    expect(about.querySelector("a")?.getAttribute("href")).toBe("https://example.org/t");
  });
});
