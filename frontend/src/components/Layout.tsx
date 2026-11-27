// The frame around every page: top bar with the navigation the user's permissions allow,
// flash messages, loading and error boundaries. Without a login it shows the login form.
import { createEffect, Errored, For, Loading, Match, onSettled, Show, Switch } from "solid-js";
import { useLocation, useNavigate } from "@solidjs/router";
import type { JSX } from "@solidjs/web";
import { ApiError } from "../api";
import { clearFlash } from "../flash";
import { t } from "../i18n";
import { can, has, loadSession, logout, session, sessionError, user } from "../session";
import { Flashes, LangSwitch, useAction } from "./ui";
import { moduleMenuItems } from "./ModuleSlots";
import Login from "../pages/Login";
import Logo, { Wordmark } from "./Logo";

// /login/oidc: the OpenID provider sends the browser back there, before the session exists
const PUBLIC = [/^\/invite\//, /^\/apply$/, /^\/forgot$/, /^\/signup(\/[^/]+)?$/, /^\/login\/oidc$/];

export default function Layout(props: { children?: JSX.Element }) {
  const loc = useLocation();
  const isPublic = () => PUBLIC.some((re) => re.test(loc.pathname));
  let resetError: (() => void) | null = null;
  createEffect(() => loc.pathname, () => {
    resetError?.();
    resetError = null;
  });
  return (
    <Show when={session()} fallback={<Unavailable />}>
      <Show when={user()}><TopBar /></Show>
      <main class={user() ? "page" : "auth"}>
        <Show when={user() || isPublic()} fallback={<><Flashes /><Login /></>}>
          <Flashes />
          <Errored fallback={(err, reset) => { resetError = reset; return <ErrorView error={err()} />; }}>
            <Loading fallback={<p class="loading">{t("Laden…")}</p>}>{props.children}</Loading>
          </Errored>
        </Show>
        <Show when={!user()}><footer class="authlangs"><LangSwitch /></footer></Show>
      </main>
    </Show>
  );
}

/** Before the first /api/session answer: loading, or why the API can't be reached. */
function Unavailable() {
  return (
    <main class="auth">
      <Show when={sessionError()} fallback={<p class="loading">{t("Laden…")}</p>}>
        <div class="card authcard">
          <Wordmark />
          <p>{sessionError()}</p>
          <button class="btn" type="button" onClick={() => loadSession().catch(() => {})}>{t("Erneut versuchen")}</button>
        </div>
      </Show>
    </main>
  );
}

/** One entry of the main menu. */
type NavItem = { href: string; label: string; on?: boolean };

/** Keep the entries whose condition holds (`cond && item`). */
const items = (...xs: (NavItem | false | null | undefined)[]): NavItem[] => xs.filter((x): x is NavItem => !!x);

function NavLink(props: { item: NavItem }) {
  return <a href={props.item.href} class={{ on: !!props.item.on }}>{props.item.label}</a>;
}

/** A section of the main menu: a dropdown (`<details>`, no script needed) with its entries, or the
 * entry itself when there is only one. `name` makes the browser keep at most one dropdown open. */
function NavGroup(props: { label: string; items: NavItem[] }) {
  return (
    <Switch>
      <Match when={props.items.length === 1}><NavLink item={props.items[0]} /></Match>
      <Match when={props.items.length > 1}>
        <details class="navgroup" name="mainnav">
          <summary class={{ on: props.items.some((i) => i.on) }}>{props.label}</summary>
          <div class="navmenu"><For each={props.items}>{(i) => <NavLink item={i} />}</For></div>
        </details>
      </Match>
    </Switch>
  );
}

function TopBar() {
  const navigate = useNavigate();
  const loc = useLocation();
  let toggle: HTMLInputElement | undefined;
  let nav: HTMLElement | undefined;
  const closeMenus = () => nav?.querySelectorAll("details[open]").forEach((d) => d.removeAttribute("open"));
  // close the mobile menu and any open dropdown after choosing a page
  createEffect(() => loc.pathname, () => { if (toggle) toggle.checked = false; closeMenus(); });
  // ... and on a click outside the menu or on Escape
  onSettled(() => {
    const click = (e: MouseEvent) => { if (!(e.target instanceof Node && nav?.contains(e.target))) closeMenus(); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") closeMenus(); };
    document.addEventListener("click", click);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("click", click); document.removeEventListener("keydown", key); };
  });
  const [doLogout, loggingOut] = useAction(async () => {
    await logout();
    clearFlash();
    navigate("/");
  });
  const at = (re: RegExp) => re.test(loc.pathname);
  const verein = () => items(
    has("assembly") && { href: "/assembly", label: t("GV"), on: at(/^\/assembly/) },
    has("documents") && { href: "/documents", label: t("Dokumente"), on: at(/^\/documents/) },
    has("groups") && { href: "/groups", label: t("Gruppen"), on: at(/^\/groups/) },
    has("groups") && { href: "/dates", label: t("Termine"), on: at(/^\/dates/) },
    has("groups") && has("events") && { href: "/events", label: t("Anlässe"), on: at(/^\/events/) },
    has("groups") && has("addressbooks") && { href: "/address-books", label: t("Adressbücher"), on: at(/^\/address-books/) },
    ...moduleMenuItems("verein"),
  );
  const mitglieder = () => items(
    can("members.read") && { href: "/members", label: t("Mitglieder"), on: at(/^\/(members|households)/) },
    can("members.read") && has("inventory") && { href: "/inventory", label: t("Inventar"), on: at(/^\/inventory/) },
    ...moduleMenuItems("mitglieder"),
  );
  const finanzen = () => items(
    can("finance.read") && { href: "/finance", label: t("Buchhaltung"), on: at(/^\/(finance|txn)/) },
    can("finance.read") && has("invoices") && { href: "/invoices", label: t("Rechnungen"), on: at(/^\/invoices/) },
    can("finance.read") && { href: "/reports", label: t("Jahresrechnung"), on: at(/^\/reports/) },
    has("employment") && can("employment.read") && { href: "/employment", label: t("Löhne"), on: at(/^\/employment/) },
    has("twint") && (can("finance.read") || can("twint.manage")) && { href: "/twint", label: t("TWINT"), on: at(/^\/(twint|finance\/twint)/) },
    ...moduleMenuItems("buchhaltung"),
  );
  const verwaltung = () => items(
    can("users.manage") && { href: "/admin/users", label: t("Logins"), on: at(/^\/admin\/users/) },
    can("settings.manage") && { href: "/admin/settings", label: t("Einstellungen"), on: at(/^\/admin\/settings/) },
    can("settings.manage") && { href: "/admin/modules", label: t("Module"), on: at(/^\/admin\/modules/) },
    can("settings.manage") && has("addressbooks") && { href: "/admin/dav", label: t("Kalender und Adressbücher"), on: at(/^\/admin\/dav/) },
    can("settings.manage") && has("oidc") && { href: "/admin/oidc", label: t("Anmeldung mit OpenID Connect"), on: at(/^\/admin\/oidc/) },
    can("repo.manage") && { href: "/admin/data", label: t("Daten & Backup"), on: at(/^\/admin\/data/) },
    has("tokens") && can("tokens.manage") && { href: "/tokens", label: t("API-Tokens"), on: at(/^\/tokens/) },
    ...moduleMenuItems("admin"),
  );
  // a plain member has few entries: they stay in one row; the board gets the sections as dropdowns
  const grouped = () => mitglieder().length + finanzen().length + verwaltung().length > 0;
  return (
    <header class="topbar">
      <a class="brand" href="/"><Logo />{session()?.association.name}</a>
      <input type="checkbox" id="navtoggle" class="navtoggle" ref={(el) => (toggle = el)} />
      <label for="navtoggle" class="navbtn" aria-label={t("Menü")}>☰</label>
      <nav class="mainnav" ref={(el) => (nav = el)}>
        <a href="/" class={{ on: loc.pathname === "/" }}>{t("Übersicht")}</a>
        <a href="/me" class={{ on: at(/^\/me(\/|$)/) }}>{t("Meine Daten")}</a>
        <Show when={has("expenses")}><a href="/expenses" class={{ on: at(/^\/expenses/) }}>{t("Spesen")}</a></Show>
        <Show when={grouped()} fallback={<For each={verein()}>{(i) => <NavLink item={i} />}</For>}>
          <NavGroup label={t("Verein")} items={verein()} />
          <NavGroup label={t("Mitglieder")} items={mitglieder()} />
          <NavGroup label={t("Finanzen")} items={finanzen()} />
          <Show when={verwaltung().length > 0}><span class="sep" /></Show>
          <NavGroup label={t("Verwaltung")} items={verwaltung()} />
        </Show>
        <span class="grow" />
        <LangSwitch />
        <a href="/help">{t("Hilfe")}</a>
        <button class="linkbtn" type="button" title={t("Angemeldet als %(name)s", { name: user()?.username })}
                disabled={loggingOut()} onClick={doLogout}>{t("Abmelden")}</button>
      </nav>
    </header>
  );
}

export function ErrorView(props: { error: unknown }) {
  const status = () => (props.error instanceof ApiError ? props.error.status : 0);
  const message = () => (props.error instanceof Error ? props.error.message : String(props.error));
  return (
    <div class="card narrow">
      <h1>
        {status() === 403 ? t("Kein Zugriff") : status() === 404 ? t("Nicht gefunden")
          : t("Fehler %(code)s", { code: status() || "" })}
      </h1>
      <p>
        {status() === 403
          ? t("Für diese Seite fehlt dir die Berechtigung. Mit einem Mitglieder-Login kannst du nur deine eigenen Daten sehen und ändern.")
          : message()}
      </p>
      <a class="btn" href="/">{t("Zur Übersicht")}</a>
    </div>
  );
}

export function NotFound() {
  return <ErrorView error={new ApiError(404, t("Diese Seite gibt es nicht."))} />;
}
