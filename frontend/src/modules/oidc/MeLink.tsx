import { refresh, Show } from "solid-js";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date } from "../../format";
import { t } from "../../i18n";
import { user } from "../../session";
import { useSubmit } from "../../components/ui";
import { nav, reauthBody } from "./oidc";

/** The own password (and second factor) that confirm linking or unlinking. */
export function Confirm(props: { needsCode: boolean }) {
  return (
    <>
      <input type="text" value={user()?.username ?? ""} autocomplete="username" aria-hidden="true" hidden />
      <label class="field"><span>{t("Dein Zäme-Passwort")}</span>
        <input type="password" name="current_password" autocomplete="current-password" required /></label>
      <Show when={props.needsCode}>
        <label class="field"><span>{t("Code aus der Authenticator-App")}</span>
          <input name="code" inputmode="numeric" autocomplete="one-time-code" required /></label>
      </Show>
    </>
  );
}

/** "Meine Daten": link the login to the provider account, or remove the link (module "oidc"). */
export function OidcLink() {
  const data = useData(() => api.get("/api/me/oidc"));
  const [link, linking] = useSubmit(async (form) => {
    const res = await api.post("/api/me/oidc/link", reauthBody(form));
    nav.assign(res.url);   // to the provider; it sends the browser back to /login/oidc
  });
  const [unlink, unlinking] = useSubmit(async (form) => {
    flash((await api.post("/api/me/oidc/unlink", reauthBody(form))).message);
    refresh(data);
  });
  return (
    <Show when={data().available || data().linked}>
      <section class="card" id="oidc-link">
        <h2>{t("Anmeldung mit %(label)s", { label: data().label || data().issuer })}</h2>
        <Show when={data().linked} fallback={
          <>
            <p class="small">{t("Verknüpfe dein Login mit deinem Konto bei %(label)s. Danach meldest du dich mit einem Klick an; deine Rollen und die Zwei-Faktor-Anmeldung bleiben, wie sie sind.", { label: data().label })}</p>
            <Show when={data().has_password} fallback={
              <p class="small muted">{t("Dein Login hat kein Passwort. Der Vorstand kann dir einen Link erstellen, mit dem du eines festlegst.")}</p>}>
              <form onSubmit={link}>
                <Confirm needsCode={data().needs_code} />
                <div class="actions"><button class="btn primary" disabled={linking()}>{t("Verknüpfen")}</button></div>
              </form>
            </Show>
          </>
        }>
          <p class="small">{t("Verknüpft seit %(date)s.", { date: date(data().linked_at?.slice(0, 10)) })}
            <Show when={data().by === "hosting"}>{" "}{t("Der Hosting-Dienst hat die Verknüpfung eingerichtet.")}</Show></p>
          <Show when={!data().password_login}>
            <p class="small muted">{t("Mit dem Passwort meldest du dich nicht mehr an, solange die Verknüpfung besteht.")}</p>
          </Show>
          <Show when={data().has_password}>
            <form onSubmit={unlink} data-confirm={t("Die Verknüpfung lösen?")}>
              <Confirm needsCode={data().needs_code} />
              <div class="actions"><button class="btn danger-outline" disabled={unlinking()}>{t("Verknüpfung lösen")}</button></div>
            </form>
          </Show>
        </Show>
      </section>
    </Show>
  );
}
