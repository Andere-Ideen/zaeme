// Module "oidc": login with OpenID Connect. Helpers shared by the login page, the callback page
// /login/oidc, the link on "Meine Daten" and the board's page.
import { checked, fields, type Model } from "../../api";

/** Leaving the app for the provider (a separate object, so tests can replace it). */
export const nav = { assign: (url: string) => window.location.assign(url) };

/** What the provider put into the address of /login/oidc. */
export function callbackParams(search: string): Model<"OidcCallback"> {
  const q = new URLSearchParams(search);
  return { code: q.get("code") ?? "", state: q.get("state") ?? "", error: q.get("error") ?? "" };
}

/** Where to come back to after the login: the page that asked for it, never the callback itself. */
export function returnPath(pathname: string, search: string): string {
  if (!pathname.startsWith("/") || pathname === "/login" || pathname.startsWith("/login/")) return "/";
  return pathname + search;
}

/** The own password (and second factor) that confirm a change. */
export function reauthBody(form: HTMLFormElement): Model<"OidcReauth"> {
  return fields(form, "current_password", "code");
}

/** The board's form; an empty secret keeps the stored one. */
export function settingsBody(form: HTMLFormElement): Model<"OidcSettingsIn"> {
  const f = fields(form, "issuer", "client_id", "client_secret", "scopes", "label", "token_auth", "current_password", "code");
  return { ...f, issuer: f.issuer.trim(), client_id: f.client_id.trim(), scopes: f.scopes.trim(), label: f.label.trim(),
    password_login: checked(form, "password_login"), match_email: checked(form, "match_email") };
}
