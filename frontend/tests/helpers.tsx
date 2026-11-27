// Shared set-up for the page tests: a fake API (fetch stub), a session and the app's router in
// memory. Not a test file itself (vitest only runs tests/**/*.test.*).
import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { vi } from "vitest";
import Layout from "../src/components/Layout";
import { modulePage } from "../src/components/ModuleSlots";
import { moduleRoutes, setExternalModules, type FrontendModule } from "../src/moduleRegistry";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

export const acc = (name: string, display: string, root: string, role = "") =>
  ({ name, label: display.slice(5), display, root, number: display.slice(0, 4), role, parent: null });

export const META = {
  roles: {}, statuses: {}, permissions: [], self_fields: [], board_fields: [], custom_fields: [], categories: [],
  invoice_statuses: {}, roots: {}, currency: "CHF", languages: { de: "Deutsch" }, mail: false,
};

/** An answer of the fake API: a JSON body, or [status, body] for an error. */
export type Answer = unknown | [number, unknown];
export interface Mount {
  /** GET answers by path (without the query string). */
  get: Record<string, unknown>;
  /** Answer to a write (POST/PUT/DELETE); default `{ message: "Gespeichert." }`. */
  write?: (url: string, init: RequestInit) => Answer | Promise<Answer>;
  modules?: string[];
  permissions?: string[];
  roles?: string[];
  /** Nobody logged in (the login page and the public pages). */
  anonymous?: boolean;
  /** `password_reset` of the session: "forgot password" works here (default true). */
  passwordReset?: boolean;
  /** `oidc` of the session: the login page's button for OpenID Connect (default none). */
  oidc?: { label: string; password_login: boolean } | null;
  /** External modules' frontends (`defineModule({...})`) as if compiled in; put their keys in `modules` to switch them on. */
  external?: FrontendModule[];
}

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

export async function settle() {
  for (let i = 0; i < 6; i++) {
    flush();
    await new Promise((r) => setTimeout(r, 0));
  }
  flush();
}

const open: (() => void)[] = [];
/** Close the pages a test left open (also after a failed assertion); call in afterEach. */
export function cleanup() {
  open.splice(0).forEach((close) => close());
}

let compiledIn: FrontendModule[] | null = null;

/** Render the app at `path`. Returns the container, the fetch mock and helpers. */
export async function mount(path: string, m: Mount) {
  // flash messages belong to location.pathname, which the memory router doesn't change
  window.history.replaceState(null, "", path);
  const session = {
    csrf: "tok", language: "de", languages: { de: "Deutsch" }, version: "test", modules: m.modules ?? [],
    association: { name: "Testverein", language: "de" }, password_reset: m.passwordReset ?? true,
    oidc: m.oidc ?? null,
    user: m.anonymous ? null : { username: "beat", member_id: "M0002", roles: m.roles ?? ["treasurer"], name: "Beat", permissions: m.permissions ?? [] },
  };
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const route = url.split("?")[0];
    // pages that reload the session (after saving the settings) get the same one
    const answer = method === "GET" ? m.get[route] ?? (route === "/api/session" ? session : {})
      : await (m.write?.(url, init!) ?? { message: "Gespeichert." });
    return Array.isArray(answer) && typeof answer[0] === "number" ? json(answer[1], answer[0]) : json(answer);
  });
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal("scrollTo", () => {});   // the router and the error handling scroll; jsdom has no scrolling
  setSession(session);
  flush();   // Solid 2 applies the write on flush: without it the page would render with the last test's session
  if (m.external) {
    const before = setExternalModules(m.external);
    compiledIn ??= before;
  } else if (compiledIn) {
    setExternalModules(compiledIn);
    compiledIn = null;
  }
  const all = m.external ? [...routes, ...moduleRoutes(m.external, modulePage)] : routes;
  const Router = createRouter({ routes: all, history: memoryHistory(path) });
  const el = document.createElement("div");
  document.body.append(el);
  const dispose = render(() => <Router>{(p) => <Layout>{p.children}</Layout>}</Router>, el);
  await settle();
  /** The writes sent so far: [method, url, parsed JSON body or the FormData, headers]. */
  const writes = () => fetch.mock.calls
    .filter(([, i]) => i?.method && i.method !== "GET")
    .map(([u, i]) => {
      const body = i!.body;
      return {
        method: i!.method!, url: u, headers: (i!.headers ?? {}) as Record<string, string>,
        body: body instanceof FormData ? body : body === undefined ? undefined : JSON.parse(String(body)),
      };
    });
  let closed = false;
  const close = () => {
    if (closed) return;
    closed = true;
    dispose();
    el.remove();
  };
  open.push(close);
  /** How often `path` was loaded (GET). */
  const loads = (url: string) => fetch.mock.calls.filter(([u, i]) => u.split("?")[0] === url && (i?.method ?? "GET") === "GET").length;
  return { el, fetch, writes, loads, close };
}

/** Set a form field by name (input, select or textarea). */
export function fill(form: HTMLFormElement, name: string, value: string) {
  const field = form.elements.namedItem(name) as HTMLInputElement | HTMLSelectElement | null;
  if (!field) throw new Error(`no field ${name}`);
  field.value = value;
}
