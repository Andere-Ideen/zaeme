// The board's page: write the greeting and until when it is shown.
import { refresh } from "solid-js";
import { fields, flash, useData, useSubmit, useTitle } from "zaeme";
import { api } from "./api";
import { t } from "./i18n";

export default function Hello() {
  useTitle(() => t("Gruss"));
  const data = useData(() => api.get("/api/hello"));
  const [onSubmit, busy] = useSubmit(async (form) => {
    flash((await api.put("/api/hello", fields(form, "greeting", "until"))).message);
    refresh(data);
  });
  return (
    <>
      <h1>{t("Gruss des Vorstands")}</h1>
      <form class="card" onSubmit={onSubmit}>
        <label class="field"><span>{t("Gruss")}</span>
          <textarea name="greeting" rows={3} maxlength={2000} defaultValue={data().greeting} /></label>
        <label class="field"><span>{t("Anzeigen bis")}</span>
          <input type="date" name="until" defaultValue={data().until} /></label>
        <div class="actions"><button class="btn primary" disabled={busy()}>{t("Speichern")}</button></div>
      </form>
    </>
  );
}
