// Who is logged in, plus the vocabulary (/api/meta) shared by all pages.
import { createSignal } from "solid-js";
import { api, setCsrf, setUnauthorizedHandler, type Model } from "./api";
import { adoptLang } from "./i18n";
import { nav } from "./modules/oidc/oidc";

export type SessionUser = Model<"SessionUser">;
/** Who is logged in; ``modules``: the optional modules that are switched on (invoices, bank …). */
export type Session = Model<"Session">;

const [session, setSessionSignal] = createSignal<Session | null>(null);
/** Why the session could not be loaded (API down, instance not set up yet …). */
const [sessionError, setSessionError] = createSignal("");
export { session, sessionError };

export function setSession(s: Session) {
  setCsrf(s.csrf);
  adoptLang(s.language);
  metaCache = null;
  setSessionSignal(s);
}

export async function loadSession(): Promise<Session> {
  try {
    const s = await api.get("/api/session");
    setSessionError("");
    setSession(s);
    return s;
  } catch (err) {
    setSessionError(err instanceof Error ? err.message : String(err));
    throw err;
  }
}

setUnauthorizedHandler(() => {
  const s = session();
  if (s?.user) loadSession().catch(() => {});
});

export const user = () => session()?.user ?? null;

export function can(perm: string): boolean {
  return !!user()?.permissions.includes(perm);
}

/** Is the optional module switched on? Its pages, menu entries and cards exist only then. */
export function has(module: string): boolean {
  return !!session()?.modules?.includes(module);
}

export async function logout() {
  const res = await api.post("/api/auth/logout");
  setSession(res);
  // after a login with OpenID Connect: the provider's logout too (it sends the browser back here)
  if (res.logout_url) nav.assign(res.logout_url);
}

export type Field = Model<"FieldDef">;
export type Category = Model<"Category">;
export type Meta = Model<"Meta">;

let metaCache: { lang: string; promise: Promise<Meta> } | null = null;

/** /api/meta in the given language, fetched once per language and login. */
export function getMeta(lang: string): Promise<Meta> {
  if (!metaCache || metaCache.lang !== lang) {
    const promise = api.get("/api/meta");
    promise.catch(() => (metaCache = null));
    metaCache = { lang, promise };
  }
  return metaCache.promise;
}

/** After settings change (categories), so the next read fetches fresh labels. */
export function invalidateMeta() {
  metaCache = null;
}
