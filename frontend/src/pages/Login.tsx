import { createSignal, Show } from "solid-js";
import { useLocation } from "@solidjs/router";
import type { JSX } from "@solidjs/web";
import { api, fields } from "../api";
import { clearFlash } from "../flash";
import { t } from "../i18n";
import { session, setSession } from "../session";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";
import { Wordmark } from "../components/Logo";
import { nav, returnPath } from "../modules/oidc/oidc";

export default function Login() {
  useTitle(() => t("Anmelden"));
  const loc = useLocation();
  // after the password, logins with two-factor login ask for the code from the app
  const [needCode, setNeedCode] = createSignal(false);
  const [onSubmit, busy] = useSubmit(async (form) => {
    const res = await api.post("/api/auth/login", fields(form, "username", "password"));
    clearFlash();
    setSession(res);
    if (res.totp_required) setNeedCode(true);
  });
  // module "oidc": to the provider and back to /login/oidc (the session goes on there)
  const [onProvider, leaving] = useSubmit(async () => {
    const res = await api.post("/api/auth/oidc/start", { return_to: returnPath(loc.pathname, loc.search) });
    nav.assign(res.url);
  });
  const oidc = () => session()?.oidc ?? null;
  const passwordForm = (): JSX.Element => (
    <form onSubmit={onSubmit}>
      <label class="field"><span>{t("Benutzername oder E-Mail")}</span>
        <input name="username" autocomplete="username" required autofocus={!oidc()} /></label>
      <label class="field"><span>{t("Passwort")}</span>
        <input type="password" name="password" autocomplete="current-password" required /></label>
      <button class={oidc() ? "btn block" : "btn primary block"} disabled={busy()}>{t("Anmelden")}</button>
    </form>
  );
  return (
    <div class="card authcard">
      <Wordmark />
      <h1>{session()?.association.name}</h1>
      <p class="muted">{t("Mitgliederbereich")}</p>
      <Show when={needCode()} fallback={
        <>
          <Show when={oidc()}>
            {(o) => (
              <form onSubmit={onProvider} class="oidc-login">
                <button class="btn primary block" disabled={leaving()}>{t("Anmelden mit %(label)s", { label: o().label })}</button>
              </form>
            )}
          </Show>
          {/* with password_login off, linked logins use the provider; the others keep their password */}
          <Show when={oidc() && !oidc()!.password_login} fallback={
            <>
              <Show when={oidc()}><p class="muted small">{t("oder mit Benutzername und Passwort")}</p></Show>
              {passwordForm()}
            </>
          }>
            <details class="small">
              <summary>{t("Mit Benutzername und Passwort anmelden")}</summary>
              {passwordForm()}
            </details>
          </Show>
          {/* only where the link can be mailed: e-mail and a public address (ZAEME_BASE_URL) */}
          <Show when={session()?.password_reset}>
            <p class="small"><a href="/forgot">{t("Passwort vergessen?")}</a></p>
          </Show>
          <p class="muted small">{t("Noch kein Login? Der Vorstand schickt dir einen persönlichen Einladungslink.")}</p>
        </>
      }>
        <TotpStep onBack={() => setNeedCode(false)} />
      </Show>
    </div>
  );
}

/** The second step of a login with two-factor login on: after the password or the OpenID provider. */
export function TotpStep(props: { onBack: () => void; onDone?: () => void }) {
  const [onCode, checking] = useSubmit(async (form) => {
    const res = await api.post("/api/auth/totp", fields(form, "code"));
    clearFlash();
    setSession(res);
    props.onDone?.();
  });
  return (
    <>
      <form onSubmit={onCode}>
        <label class="field"><span>{t("Code aus der Authenticator-App")}</span>
          <input name="code" inputmode="numeric" autocomplete="one-time-code" required autofocus /></label>
        <button class="btn primary block" disabled={checking()}>{t("Bestätigen")}</button>
      </form>
      <p class="muted small">{t("Kein Zugriff auf die App? Gib einen deiner Ersatzcodes ein.")}</p>
      <button class="linkbtn small" type="button" onClick={props.onBack}>{t("Zurück")}</button>
    </>
  );
}
