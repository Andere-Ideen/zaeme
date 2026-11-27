import { createSignal, Match, onSettled, Switch } from "solid-js";
import { useLocation, useNavigate } from "@solidjs/router";
import { api } from "../../api";
import { flash } from "../../flash";
import { t } from "../../i18n";
import { setSession } from "../../session";
import { useTitle } from "../../title";
import { Wordmark } from "../../components/Logo";
import { TotpStep } from "../../pages/Login";
import { callbackParams } from "./oidc";

/** /login/oidc: the provider sends the browser back here with `code` and `state`. The session
 *  cookie is SameSite=Strict, so that cross-site redirect can't carry it; this page's own request
 *  to the API (same origin) does. The state works once, so the page posts it exactly once. */
export default function Callback() {
  useTitle(() => t("Anmelden"));
  const loc = useLocation();
  const navigate = useNavigate();
  const [step, setStep] = createSignal<"busy" | "code" | "failed">("busy");
  const [message, setMessage] = createSignal("");
  let next = "/";
  let sent = false;
  const finish = async () => {
    if (sent) return;
    sent = true;
    const params = callbackParams(loc.search);
    if (!params.state) {
      setMessage(t("Diese Seite öffnet der Anmeldedienst nach der Anmeldung. Bitte melde dich von vorne an."));
      setStep("failed");
      return;
    }
    try {
      const res = await api.post("/api/auth/oidc/callback", params);
      next = res.return_to || "/";
      setSession(res);
      if (res.totp_required) {
        setStep("code");
        return;
      }
      if (res.message) flash(res.message, "ok", next.split("?")[0]);
      navigate(next, { replace: true });   // the code leaves the address and the history
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err));
      setStep("failed");
    }
  };
  onSettled(() => { void finish(); });
  return (
    <div class="card authcard">
      <Wordmark />
      <Switch>
        <Match when={step() === "busy"}><p class="loading">{t("Anmeldung wird abgeschlossen…")}</p></Match>
        <Match when={step() === "code"}>
          <TotpStep onBack={() => navigate("/", { replace: true })} onDone={() => navigate(next, { replace: true })} />
        </Match>
        <Match when={step() === "failed"}>
          <h1>{t("Anmeldung nicht möglich")}</h1>
          <p>{message()}</p>
          <a class="btn" href="/">{t("Zur Anmeldung")}</a>
        </Match>
      </Switch>
    </div>
  );
}
