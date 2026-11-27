// Module "tokens": helpers of the API token page (read the form, labels, the example request).
import type { Model } from "../../api";
import { date } from "../../format";
import { N_, t } from "../../i18n";

export type Token = Model<"TokenOut">;

export const STATES: Record<string, string> = {
  active: N_("gültig"),
  expired: N_("abgelaufen"),
  inactive: N_("Login inaktiv"),
  ended: N_("beendet"),
};

/** The request body of a new token: name, the ticked permissions, expiry date. */
export function tokenBody(form: HTMLFormElement): Model<"TokenIn"> {
  const fd = new FormData(form);
  return {
    name: String(fd.get("name") ?? "").trim(),
    scope: fd.getAll("scope").map(String),
    expires: String(fd.get("expires") ?? ""),
  };
}

/** An ISO timestamp as "24.11.2026 18:05" (the token list's created / last used). */
export function stamp(value: string | null | undefined): string {
  if (!value) return "";
  const time = /T(\d{2}:\d{2})/.exec(value)?.[1];
  return time ? `${date(value)} ${time}` : date(value);
}

export function stateLabel(state: string): string {
  return t(STATES[state] ?? state);
}

/** The last day a new token may be valid: `days` from today (the server's limit). */
export function maxExpiry(days: number, from = new Date()): string {
  const d = new Date(from.getFullYear(), from.getMonth(), from.getDate() + days);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** An example request with the new token, for the person setting up the other tool. */
export function example(origin: string, secret: string, scope: string[]): string {
  const path = scope.includes("members.read") ? "/api/members" : "/api/finance/journal";
  return `curl -H "Authorization: Bearer ${secret}" ${origin}${path}`;
}
