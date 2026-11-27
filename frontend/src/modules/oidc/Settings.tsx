import { createSignal, refresh, Show } from "solid-js";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { t } from "../../i18n";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { stamp } from "../addressbooks/addressBooks";
import { Confirm } from "./MeLink";
import { reauthBody, settingsBody } from "./oidc";

/** /admin/oidc: the board sets up login with OpenID Connect (any standard provider). A client of
 *  the instance configuration or the hosting service is shown read-only. */
export default function OidcSettings() {
  useTitle(() => t("Anmeldung mit OpenID Connect"));
  const data = useData(() => api.get("/api/oidc/settings"));
  const [result, setResult] = createSignal<{ ok: boolean; message: string } | null>(null);
  const [save, saving] = useSubmit(async (form) => {
    flash((await api.put("/api/oidc/settings", settingsBody(form))).message);
    form.reset();
    refresh(data);
  });
  const [remove, removing] = useSubmit(async (form) => {
    flash((await api.post("/api/oidc/settings/remove", reauthBody(form))).message);
    refresh(data);
  });
  const [check, checking] = useSubmit(async () => setResult(await api.post("/api/oidc/settings/check", {})));
  const c = () => data().client;
  const managed = () => !!c()?.managed;
  return (
    <>
      <h1>{t("Anmeldung mit OpenID Connect")}</h1>
      <p class="muted">{t("Mitglieder melden sich mit dem Konto eines Anmeldediensts an, der OpenID Connect spricht (zum Beispiel Keycloak, Authentik, Zitadel, Nextcloud, Microsoft Entra oder Google). Zäme legt dabei keine Logins an: jedes Mitglied verknüpft sein Login einmal unter «Meine Daten». Rollen und Zwei-Faktor-Anmeldung bleiben in Zäme.")}</p>
      <div class="grid two">
        <section class="card">
          <h2>{t("Anmeldedienst")}</h2>
          <Show when={!managed()} fallback={
            <>
              <p class="small">{c()!.managed === "hosting"
                ? t("Diese Anmeldung richtet der Hosting-Dienst ein; er verknüpft auch die Logins.")
                : t("Diese Anmeldung richtet der Betreiber in der Konfiguration des Servers ein.")}</p>
              <dl class="kv">
                <dt>{t("Adresse (Issuer)")}</dt><dd class="mono">{c()!.issuer}</dd>
                <dt>{t("Client-ID")}</dt><dd class="mono">{c()!.client_id}</dd>
                <dt>{t("Schaltfläche")}</dt><dd>{t("Anmelden mit %(label)s", { label: c()!.button })}</dd>
                <dt>{t("Passwort-Anmeldung")}</dt>
                <dd>{c()!.password_login ? t("weiterhin möglich") : t("nur für Logins ohne Verknüpfung")}</dd>
              </dl>
            </>
          }>
            <Show when={c()?.secret_problem === "key"}>
              <p class="flash warn small">{t("Das gespeicherte Client-Secret lässt sich nicht mehr lesen (der Schlüssel des Servers hat sich geändert). Bitte neu eingeben.")}</p>
            </Show>
            <form onSubmit={save}>
              <label class="field"><span>{t("Adresse des Anmeldediensts (Issuer)")}</span>
                <input name="issuer" type="url" defaultValue={c()?.issuer ?? ""} placeholder="https://id.example.ch/realms/verein" required /></label>
              <p class="small muted">{t("Genau so, wie der Anmeldedienst sie nennt (in Keycloak die Adresse des Realms). Zäme liest den Rest aus /.well-known/openid-configuration. Nur https://.")}</p>
              <label class="field"><span>{t("Client-ID")}</span>
                <input name="client_id" defaultValue={c()?.client_id ?? ""} autocomplete="off" required /></label>
              <label class="field"><span>{t("Client-Secret")}</span>
                <input type="password" name="client_secret" autocomplete="new-password"
                       placeholder={c()?.secret_set && c()?.secret_problem !== "key"
                         ? t("gesetzt am %(when)s – leer lassen zum Behalten", { when: stamp(c()?.secret_set_at) }) : ""} /></label>
              <p class="small muted">{t("Zäme speichert das Secret verschlüsselt und zeigt es nie mehr an. Leer bei einem öffentlichen Client (nur PKCE).")}</p>
              <label class="field"><span>{t("Client-Anmeldung am Token-Endpunkt")}</span>
                <select name="token_auth">
                  <option value="" defaultSelected={!c()?.token_auth}>{t("automatisch (mit Secret: client_secret_basic)")}</option>
                  <option value="client_secret_basic" defaultSelected={c()?.token_auth === "client_secret_basic"}>client_secret_basic</option>
                  <option value="client_secret_post" defaultSelected={c()?.token_auth === "client_secret_post"}>client_secret_post</option>
                  <option value="none" defaultSelected={c()?.token_auth === "none"}>{t("keine (öffentlicher Client)")}</option>
                </select></label>
              <label class="field"><span>{t("Scopes")}</span>
                <input name="scopes" defaultValue={c()?.scopes ?? "openid email profile"} /></label>
              <label class="field"><span>{t("Beschriftung der Schaltfläche")}</span>
                <input name="label" defaultValue={c()?.label ?? ""} maxlength={60} placeholder={t("z.B. Vereinskonto")} /></label>
              <label class="check"><input type="checkbox" name="password_login" defaultChecked={c()?.password_login ?? true} /> {t("Verknüpfte Logins dürfen sich auch mit dem Passwort anmelden")}</label>
              <p class="small muted">{t("Ohne Häkchen meldet sich ein verknüpftes Login nur noch über den Anmeldedienst an. Logins ohne Verknüpfung behalten ihr Passwort, damit sich niemand aussperrt.")}</p>
              <label class="check"><input type="checkbox" name="match_email" defaultChecked={c()?.match_email ?? false} /> {t("Beim ersten Anmelden über die bestätigte E-Mail-Adresse verknüpfen")}</label>
              <p class="small muted">{t("Nur wenn der Anmeldedienst die Adresse als bestätigt meldet und genau ein aktives Login diese Adresse hat.")}</p>
              <fieldset class="field"><legend>{t("Zur Bestätigung")}</legend><Confirm needsCode={data().needs_code} /></fieldset>
              <div class="actions"><button class="btn primary" disabled={saving()}>{t("Speichern")}</button></div>
            </form>
          </Show>
        </section>
        <div>
          <section class="card">
            <h2>{t("Beim Anmeldedienst eintragen")}</h2>
            <Show when={!data().public_address}>
              <p class="flash warn small">{t("Diese Instanz kennt ihre öffentliche Adresse nicht (ZAEME_BASE_URL); die Adressen unten gelten nur auf diesem Computer.")}</p>
            </Show>
            <dl class="kv">
              <dt>{t("Weiterleitungs-URI (Redirect URI)")}</dt><dd class="mono">{data().redirect_uri}</dd>
              <dt>{t("Nach dem Abmelden (Post Logout Redirect URI)")}</dt><dd class="mono">{data().post_logout_redirect_uri}</dd>
              <dt>{t("Back-Channel-Logout-URI")}</dt><dd class="mono">{data().backchannel_logout_uri}</dd>
            </dl>
            <p class="small muted">{t("Als vertraulichen Client mit «Authorization Code» und PKCE (S256) eintragen. Die Back-Channel-Logout-URI ist freiwillig: damit beendet ein Abmelden beim Anmeldedienst auch die Sitzung in Zäme.")}</p>
            <Show when={c()}>
              <p class="small">{t("%(n)s Logins sind verknüpft.", { n: data().linked })}</p>
              <form onSubmit={check}><button class="btn small" disabled={checking()}>{t("Verbindung testen")}</button></form>
              <Show when={result()}>{(r) => <p class={r().ok ? "small" : "small flash warn"}>{r().message}</p>}</Show>
            </Show>
          </section>
          <Show when={c() && !managed()}>
            <section class="card">
              <h2>{t("Anmeldedienst entfernen")}</h2>
              <p class="small">{t("Danach melden sich alle wieder mit Benutzername und Passwort an. Die Verknüpfungen bleiben gespeichert.")}</p>
              <form onSubmit={remove} data-confirm={t("Den Anmeldedienst entfernen?")}>
                <Confirm needsCode={data().needs_code} />
                <div class="actions"><button class="btn danger" disabled={removing()}>{t("Entfernen")}</button></div>
              </form>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
