import { Errored, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, fields } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { t, tHtml } from "../i18n";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";
import { Wordmark } from "../components/Logo";
import { nav } from "../modules/oidc/oidc";

/** An invitation or reset link. A login linked to the provider (module "oidc") is led there: with
 *  password login off it can't set a password at all, with it on a password is an optional fallback.
 *  Without a link the page asks for a password, as it always did. */
export default function Invite(props: { params: { token?: string } }) {
  useTitle(() => t("Passwort festlegen"));
  const navigate = useNavigate();
  const token = () => props.params.token ?? "";
  const info = useData(() => api.get("/api/auth/invite/{token}", { token: token() }));
  const [onSubmit, busy] = useSubmit(async (form) => {
    const res = await api.post("/api/auth/invite/{token}", fields(form, "password", "password2"), { token: token() });
    flash(res.message, "ok", "/");
    navigate("/");
  });
  // the same way in as the sign-in page's button: to the provider and back to /login/oidc, then the app
  const [onProvider, leaving] = useSubmit(async () => {
    const res = await api.post("/api/auth/oidc/start", { return_to: "/" });
    nav.assign(res.url);
  });
  const passwordForm = (primary: boolean) => (
    <form onSubmit={onSubmit}>
      <input type="text" name="username" value={info().username} autocomplete="username" hidden />
      <label class="field"><span>{t("Neues Passwort")}</span>
        <input type="password" name="password" minlength={10} autocomplete="new-password" required autofocus={primary} /></label>
      <label class="field"><span>{t("Passwort wiederholen")}</span>
        <input type="password" name="password2" minlength={10} autocomplete="new-password" required /></label>
      <button class={primary ? "btn primary block" : "btn block"} disabled={busy()}>{t("Passwort speichern")}</button>
    </form>
  );
  return (
    <div class="card authcard">
      <Wordmark />
      <Errored fallback={
        <>
          <h1>{t("Link ungültig")}</h1>
          <p>{t("Dieser Einladungs- oder Rücksetzlink ist ungültig oder abgelaufen. Bitte beim Vorstand einen neuen Link anfordern.")}</p>
          <a class="btn" href="/">{t("Zur Anmeldung")}</a>
        </>
      }>
        <h1>{t("Willkommen!")}</h1>
        <Show when={info().linked} fallback={
          <Show when={info().password_login} fallback={
            <p>{t("Dieses Login meldet sich mit %(label)s an. Das geht zurzeit nicht; bitte wende dich an den Vorstand.",
              { label: info().provider })}</p>
          }>
            <p innerHTML={tHtml("Lege ein Passwort für dein Login <strong>%(name)s</strong> fest (mind. 10 Zeichen).", { name: info().username })} />
            {passwordForm(true)}
          </Show>
        }>
          <p innerHTML={tHtml("Dein Login <strong>%(name)s</strong> ist bereits mit %(label)s verknüpft. Melde dich damit an.",
            { name: info().username, label: info().provider })} />
          <form onSubmit={onProvider} class="oidc-login">
            <button class="btn primary block" disabled={leaving()}>{t("Anmelden mit %(label)s", { label: info().provider })}</button>
          </form>
          <Show when={info().password_login}>
            <details class="small">
              {/* the provider is the way in; a password only for when it fails, or to export and move away */}
              <summary>{t("Notfall-Passwort für Zäme festlegen (nur falls %(label)s ausfällt oder für Export und Umzug)",
                { label: info().provider })}</summary>
              <p class="muted">{t("Du brauchst kein Passwort: Du meldest dich mit %(label)s an. Ein Passwort für Zäme ist nur ein Notzugang, falls %(label)s ausfällt, und für den Export und den Umzug, wenn euer Verein Zäme später selbst betreibt (mind. 10 Zeichen).",
                { label: info().provider })}</p>
              {passwordForm(false)}
            </details>
          </Show>
        </Show>
      </Errored>
    </div>
  );
}
