import { Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { date } from "../format";
import { t, tHtml } from "../i18n";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";

export default function Resign() {
  useTitle(() => t("Austritt erklären"));
  const navigate = useNavigate();
  const info = useData(() => api.get("/api/me/resign"));
  const [onSubmit, busy] = useSubmit(async (form) => {
    const confirm = (form.elements.namedItem("confirm") as HTMLInputElement).checked;
    const res = await api.post("/api/me/resign", { confirm });
    flash(res.message, "ok", "/me");
    navigate("/me");
  });
  return (
    <div class="card narrow">
      <h1>{t("Austritt aus dem Verein")}</h1>
      <p innerHTML={tHtml("Wenn du heute den Austritt erklärst, endet deine Mitgliedschaft per <strong>%(date)s</strong>.", { date: date(info().effective) })} />
      <p class="muted small">
        <Show when={info().notice_months > 0} fallback={t("Gemäss Statuten ist der Austritt jederzeit möglich.")}>
          {info().fiscal_year_start_month === 1
            ? t("Gemäss Art. 70 Abs. 2 ZGB ist der Austritt mit einer Frist von %(n)s Monaten auf das Ende des Kalenderjahres möglich.", { n: info().notice_months })
            : t("Gemäss Art. 70 Abs. 2 ZGB ist der Austritt mit einer Frist von %(n)s Monaten auf das Ende des Vereinsjahres möglich.", { n: info().notice_months })}{" "}
          {t("Bis dahin bleiben die Rechte und Pflichten (z.B. Mitgliederbeitrag) bestehen. Ein Austritt aus wichtigem Grund mit sofortiger Wirkung ist mit dem Vorstand zu klären.")}
        </Show>
      </p>
      <form onSubmit={onSubmit}>
        <label class="check"><input type="checkbox" name="confirm" value="yes" required /> {t("Ich erkläre meinen Austritt aus dem Verein.")}</label>
        <div class="actions">
          <button class="btn danger" disabled={busy()}>{t("Austritt verbindlich erklären")}</button> <a class="btn" href="/me">{t("Abbrechen")}</a>
        </div>
      </form>
    </div>
  );
}
