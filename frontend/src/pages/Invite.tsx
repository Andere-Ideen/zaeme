import { Errored } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, fields } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { t, tHtml } from "../i18n";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";
import { Wordmark } from "../components/Logo";

export default function Invite(props: { params: { token?: string } }) {
  useTitle(() => t("Passwort festlegen"));
  const navigate = useNavigate();
  const info = useData(() => api.get("/api/auth/invite/{token}", { token: props.params.token ?? "" }));
  const [onSubmit, busy] = useSubmit(async (form) => {
    const res = await api.post("/api/auth/invite/{token}", fields(form, "password", "password2"), { token: props.params.token ?? "" });
    flash(res.message, "ok", "/");
    navigate("/");
  });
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
        <p innerHTML={tHtml("Lege ein Passwort für dein Login <strong>%(name)s</strong> fest (mind. 10 Zeichen).", { name: info().username })} />
        <form onSubmit={onSubmit}>
          <input type="text" name="username" value={info().username} autocomplete="username" hidden />
          <label class="field"><span>{t("Neues Passwort")}</span>
            <input type="password" name="password" minlength={10} autocomplete="new-password" required autofocus /></label>
          <label class="field"><span>{t("Passwort wiederholen")}</span>
            <input type="password" name="password2" minlength={10} autocomplete="new-password" required /></label>
          <button class="btn primary block" disabled={busy()}>{t("Passwort speichern")}</button>
        </form>
      </Errored>
    </div>
  );
}
