// UI translations. German is the source language: the German text is the key, the catalogs in
// src/locale/ hold French, Italian and English. Placeholders are named: t("Rechnung %(number)s", {number}).
import { createSignal } from "solid-js";
import fr from "./locale/fr.json";
import it from "./locale/it.json";
import en from "./locale/en.json";

export const LANGUAGES: Record<string, string> = { de: "Deutsch", fr: "Français", it: "Italiano", en: "English" };
const CATALOGS: Record<string, Record<string, string>> = { fr, it, en };
const COOKIE = "zaeme_lang";

function initial(): string {
  const fromCookie = /(?:^|;\s*)zaeme_lang=([a-z]{2})/.exec(typeof document === "undefined" ? "" : document.cookie)?.[1];
  if (fromCookie && fromCookie in LANGUAGES) return fromCookie;
  const nav = typeof navigator === "undefined" ? "" : navigator.language.slice(0, 2);
  return nav in LANGUAGES ? nav : "de";
}

const [lang, setLangSignal] = createSignal(initial());
export { lang };

/** Switch the language: remembered in the same cookie the API reads, so both speak it. */
export function setLang(code: string) {
  if (!(code in LANGUAGES)) return;
  document.cookie = `${COOKIE}=${code}; path=/; max-age=31536000; samesite=strict`;
  document.documentElement.lang = `${code}-CH`;
  setLangSignal(code);
}

/** Use the language the server answered in (Accept-Language, association default …). */
export function adoptLang(code: string) {
  if (code in LANGUAGES && code !== lang()) {
    document.documentElement.lang = `${code}-CH`;
    setLangSignal(code);
  }
}

/** Mark a text for translation without translating it yet (lists, labels); translate with t(). */
export const N_ = (msg: string) => msg;

export type Params = Record<string, string | number | null | undefined>;

/** Catalogs by language ("fr", "it", "en"), e.g. a module's own. */
export type Catalogs = Record<string, Record<string, string>>;

export function translate(code: string, msg: string, params?: Params): string {
  return translateWith(undefined, code, msg, params);
}

/** Translate with `own` catalogs first (a module's), then core's, then the German source. */
export function translateWith(own: Catalogs | undefined, code: string, msg: string, params?: Params): string {
  const text = (code !== "de" && (own?.[code]?.[msg] || CATALOGS[code]?.[msg])) || msg;
  if (!params) return text;
  return text.replace(/%\((\w+)\)s/g, (m, k) => (k in params ? String(params[k] ?? "") : m));
}

/** Translate into the current language (reactive: re-renders when the language changes). */
export function t(msg: string, params?: Params): string {
  return translate(lang(), msg, params);
}

const ESC: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const escapeHtml = (s: string) => s.replace(/[&<>"']/g, (c) => ESC[c]);

/** For catalog texts that contain markup (<strong>): parameters are escaped, the text is trusted. */
export function tHtml(msg: string, params?: Params): string {
  const safe: Params = {};
  for (const [k, v] of Object.entries(params ?? {})) safe[k] = escapeHtml(String(v ?? ""));
  return t(msg, safe);
}
