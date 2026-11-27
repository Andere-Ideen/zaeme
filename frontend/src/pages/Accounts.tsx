import { For, refresh, Show } from "solid-js";
import { api, fields, query } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { t } from "../i18n";
import { can } from "../session";
import { useTitle } from "../title";
import { groupByRoot, useSubmit } from "../components/ui";

export default function Accounts() {
  useTitle(() => t("Kontenplan"));
  const data = useData(() => api.get("/api/finance/accounts"));
  const [onSubmit, busy] = useSubmit(async (form) => {
    const res = await api.post("/api/finance/accounts", fields(form, "root", "number", "label"));
    flash(res.message);
    form.reset();
    refresh(data);
  });
  return (
    <>
      <div class="pagehead"><h1>{t("Kontenplan")}</h1><a class="btn" href="/finance">{t("← Buchhaltung")}</a></div>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Nr.")}</th><th>{t("Bezeichnung")}</th><th>{t("beancount-Konto")}</th></tr></thead>
            <For each={groupByRoot(data().accounts, (a) => a.root)}>
              {(g) => (
                <tbody>
                  <tr class="group"><td colspan={3}>{data().roots[g.root]}</td></tr>
                  <For each={g.rows}>
                    {(a) => (
                      <tr><td class="mono">{a.number}</td><td><a href={`/finance/journal${query({ account: a.name })}`}>{a.label}</a></td>
                        <td class="mono small muted">{a.name}</td></tr>
                    )}
                  </For>
                </tbody>
              )}
            </For>
          </table>
        </section>
        <Show when={can("finance.write")}>
          <section class="card">
            <h2>{t("Neues Konto")}</h2>
            <form onSubmit={onSubmit}>
              <label class="field"><span>{t("Kontoart")}</span>
                <select name="root"><For each={Object.entries(data().roots)}>{([k, l]) => <option value={k}>{l} ({k})</option>}</For></select></label>
              <label class="field"><span>{t("Nummer")}</span><input name="number" inputmode="numeric" pattern="[0-9]{3,6}" required placeholder={t("z.B. 3450")} /></label>
              <label class="field"><span>{t("Bezeichnung")}</span><input name="label" required placeholder={t("z.B. Erträge Vereinsreise")} /></label>
              <button class="btn primary" disabled={busy()}>{t("Konto eröffnen")}</button>
            </form>
            <p class="muted small">{t("Nummern gemäss Kontenrahmen KMU: 1 Aktiven, 2 Passiven, 3 Ertrag, 4–6 Aufwand, 8 Steuern/ausserordentlich.")}</p>
          </section>
        </Show>
      </div>
    </>
  );
}
