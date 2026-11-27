import { createSignal, Show } from "solid-js";
import { api, fields } from "../api";
import { t } from "../i18n";
import { session } from "../session";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";
import { Wordmark } from "../components/Logo";

/** "Forgot password": a short-lived link by e-mail. Without e-mail or without the instance's public
 * address (ZAEME_BASE_URL) the board creates the link (`password_reset` of /api/session). */
export default function Forgot() {
  useTitle(() => t("Passwort vergessen"));
  const [sent, setSent] = createSignal("");
  const [onSubmit, busy] = useSubmit(async (form) => {
    const res = await api.post("/api/auth/forgot", fields(form, "login"));
    setSent(res.message);
  });
  return (
    <div class="card authcard">
      <Wordmark />
      <h1>{t("Passwort vergessen")}</h1>
      <Show when={session()?.password_reset} fallback={
        <p>{t("Bitte wende dich an den Vorstand: er kann dir einen Link für ein neues Passwort erstellen.")}</p>
      }>
        <Show when={sent()} fallback={
          <form onSubmit={onSubmit}>
            <p class="muted small">{t("Gib deinen Benutzernamen oder deine E-Mail-Adresse ein. Du bekommst einen Link, mit dem du ein neues Passwort festlegst (2 Stunden gültig).")}</p>
            <label class="field"><span>{t("Benutzername oder E-Mail")}</span>
              <input name="login" autocomplete="username" required autofocus /></label>
            <button class="btn primary block" disabled={busy()}>{t("Link anfordern")}</button>
          </form>
        }>
          <p>{sent()}</p>
        </Show>
      </Show>
      <a class="btn" href="/">{t("Zur Anmeldung")}</a>
    </div>
  );
}
