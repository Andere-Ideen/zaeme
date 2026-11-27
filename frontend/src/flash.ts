// Short messages after an action ("Gespeichert."). A message belongs to the page it is shown on:
// navigating to another page drops it, so it never lingers.
import { createSignal } from "solid-js";
import { ApiError } from "./api";

export type FlashKind = "ok" | "error" | "warn";
export interface FlashMessage { id: number; kind: FlashKind; text: string; path: string }

const [messages, setMessages] = createSignal<FlashMessage[]>([]);
export { messages };
let next = 1;

const here = () => (typeof location === "undefined" ? "/" : location.pathname);

/** Show a message on `path` (default: the current page; pass the target when navigating). */
export function flash(text: string, kind: FlashKind = "ok", path = here()) {
  if (!text) return;
  setMessages((list) => [...list.filter((m) => m.path === path), { id: next++, kind, text, path }]);
}

export function flashError(err: unknown, path = here()) {
  flash(err instanceof ApiError || err instanceof Error ? err.message : String(err), "error", path);
}

export function clearFlash() {
  setMessages([]);
}
