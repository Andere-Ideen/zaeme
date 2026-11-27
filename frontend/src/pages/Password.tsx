import { createSignal, For, refresh, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, fields, type Model } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { t } from "../i18n";
import { user } from "../session";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";

export default function Password() {
  useTitle(() => t("Passwort ändern"));
  const navigate = useNavigate();
  const [onSubmit, busy] = useSubmit(async (form) => {
    const res = await api.post("/api/me/password", fields(form, "old", "new", "new2"));
    flash(res.message, "ok", "/me");
    navigate("/me");
  });
  return (
    <>
    <div class="card narrow">
      <h1>{t("Passwort ändern")}</h1>
      <form onSubmit={onSubmit}>
        <input type="text" name="username" value={user()?.username ?? ""} autocomplete="username" hidden />
        <label class="field"><span>{t("Bisheriges Passwort")}</span>
          <input type="password" name="old" autocomplete="current-password" required /></label>
        <label class="field"><span>{t("Neues Passwort (mind. 10 Zeichen)")}</span>
          <input type="password" name="new" minlength={10} autocomplete="new-password" required /></label>
        <label class="field"><span>{t("Neues Passwort wiederholen")}</span>
          <input type="password" name="new2" minlength={10} autocomplete="new-password" required /></label>
        <div class="actions">
          <button class="btn primary" disabled={busy()}>{t("Ändern")}</button> <a class="btn" href="/me">{t("Abbrechen")}</a>
        </div>
      </form>
      <p class="muted small">{t("Nach der Änderung werden alle anderen Sitzungen abgemeldet.")}</p>
    </div>
    <TwoFactor />
    </>
  );
}

type Setup = Model<"TotpSetup">;

/** Two-factor login: offered to everybody, recommended for treasurer and administration. */
function TwoFactor() {
  const state = useData(() => api.get("/api/me/totp"));
  const [setup, setSetup] = createSignal<Setup | null>(null);
  const [codes, setCodes] = createSignal<string[]>([]);
  const [start, starting] = useSubmit(async () => setSetup(await api.post("/api/me/totp/start")));
  const [confirm, confirming] = useSubmit(async (form) => {
    const res = await api.post("/api/me/totp/confirm", fields(form, "code"));
    setCodes(res.recovery_codes);
    setSetup(null);
    flash(res.message);
    refresh(state);
  });
  const [disable, disabling] = useSubmit(async (form) => {
    const res = await api.post("/api/me/totp/disable", fields(form, "password", "code"));
    setCodes([]);
    flash(res.message);
    refresh(state);
  });
  return (
    <section class="card narrow">
      <h2>{t("Zwei-Faktor-Anmeldung")}</h2>
      <p class="muted small">{t("Zusätzlich zum Passwort fragt Zäme nach einem Code aus einer Authenticator-App auf deinem Handy (z.B. Aegis, FreeOTP, Google oder Microsoft Authenticator). Empfohlen für alle, die Buchhaltung oder Mitgliederliste sehen.")}</p>
      <Show when={codes().length}>
        <div class="flash warn">
          <p>{t("Deine Ersatzcodes. Jeder funktioniert einmal, falls du dein Handy verlierst. Bewahre sie sicher auf; sie werden nur jetzt angezeigt.")}</p>
          <ul class="plain mono"><For each={codes()}>{(c) => <li>{c}</li>}</For></ul>
        </div>
      </Show>
      <Show when={state().enabled} fallback={
        <Show when={setup()} fallback={
          <form onSubmit={start}><button class="btn primary" disabled={starting()}>{t("Einrichten")}</button></form>
        }>
          {(s) => (
            <form onSubmit={confirm}>
              <p>{t("1. Scanne den QR-Code mit der App, oder gib den Schlüssel von Hand ein.")}</p>
              <img class="totpqr" alt={t("QR-Code für die Authenticator-App")}
                   src={`data:image/svg+xml;base64,${btoa(s().qr_svg)}`} />
              <p class="mono small">{s().secret}</p>
              <label class="field"><span>{t("2. Den Code aus der App eingeben")}</span>
                <input name="code" inputmode="numeric" autocomplete="one-time-code" required /></label>
              <button class="btn primary" disabled={confirming()}>{t("Einschalten")}</button>
            </form>
          )}
        </Show>
      }>
        <p>{t("Eingeschaltet. Noch %(n)s Ersatzcodes übrig.", { n: state().recovery_left })}</p>
        <form class="inline" onSubmit={disable}>
          <input type="password" name="password" autocomplete="current-password" placeholder={t("Passwort")} required />{" "}
          <input name="code" inputmode="numeric" autocomplete="one-time-code" placeholder={t("Code aus der App oder Ersatzcode")}
                 aria-label={t("Code aus der App oder Ersatzcode")} required />{" "}
          <button class="btn danger-outline" disabled={disabling()}>{t("Ausschalten")}</button>
        </form>
      </Show>
    </section>
  );
}
