import { For, refresh, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, formData, query, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { money } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { FyPicker, useAction, useSubmit } from "../../components/ui";

type Line = Model<"BudgetLine">;
type Sums = Model<"BudgetSums">;

/** The budget of one fiscal year per income and expense account, next to last year's budget and actual figures. */
export default function Budget() {
  const [search] = useSearchParams<{ fy: string }>();
  const data = useData(() => api.get("/api/budget", { fy: search.fy }));
  useTitle(() => t("Budget %(year)s", { year: data().fy }));
  const editable = () => can("finance.write") && !data().closed;
  const [save, saving] = useSubmit(async (form) => {
    const res = await api.put("/api/budget", { fy: data().fy, amounts: formData(form) });
    flash(res.message);
    refresh(data);
  });
  const [copy, copying] = useAction(async () => {
    const res = await api.post("/api/budget/copy", { fy: data().fy });
    flash(res.message);
    refresh(data);
  });
  const row = (l: Line) => (
    <tr>
      <td>{l.account.display}</td>
      <td class="r num">
        <Show when={editable()} fallback={money(l.amount, true)}>
          <input name={l.account.name} defaultValue={l.amount ?? ""} inputmode="decimal" class="amount" aria-label={l.account.display} />
        </Show>
      </td>
      <td class="r num muted">{money(l.prev_budget, true)}</td>
      <td class="r num muted">{money(l.prev_actual, true)}</td>
    </tr>
  );
  const sum = (label: string, key: keyof Sums, cls = "sum") => (
    <tr class={cls}>
      <td>{label}</td>
      <td class="r num">{money(data().sums[key])}</td>
      <td class="r num muted">{money(data().prev_sums[key])}</td>
      <td class="r num muted">{money(data().prev_actual_sums[key])}</td>
    </tr>
  );
  return (
    <>
      <div class="pagehead">
        <h1>{t("Budget %(year)s", { year: data().fy })}</h1>
        <div class="actions">
          <FyPicker fys={data().fys} fy={data().fy} />
          <a class="btn" href={`/reports${query({ fy: data().fy })}`}>{t("Jahresrechnung")}</a>
        </div>
      </div>
      <Show when={data().closed}>
        <div class="flash warn">{t("Das Geschäftsjahr %(year)s ist abgeschlossen; sein Budget bleibt, wie es war.", { year: data().fy })}</div>
      </Show>
      <Show when={editable() && data().empty && !data().prev_empty}>
        <div class="card">
          <p>{t("Für %(year)s ist noch kein Budget erfasst. Du kannst das Budget %(prev)s als Ausgangspunkt übernehmen.", { year: data().fy, prev: data().prev_label })}</p>
          <button class="btn primary" type="button" disabled={copying()} onClick={copy}>{t("Budget %(prev)s übernehmen", { prev: data().prev_label })}</button>
        </div>
      </Show>
      <section class="card">
        <form id="budget" onSubmit={save}>
          <table class="report-table budget-table">
            <thead>
              <tr><th>{t("Konto")}</th><th class="r">{t("Budget %(year)s", { year: data().fy })}</th>
                <th class="r muted">{t("Budget %(year)s", { year: data().prev_label })}</th>
                <th class="r muted">{t("Ist %(year)s", { year: data().prev_label })}</th></tr>
            </thead>
            <tbody>
              <tr class="group"><td colspan={4}>{t("Ertrag")}</td></tr>
              <For each={data().income}>{row}</For>
              {sum(t("Total Ertrag"), "sum_income")}
              <tr class="group"><td colspan={4}>{t("Aufwand")}</td></tr>
              <For each={data().expenses}>{row}</For>
              {sum(t("Total Aufwand"), "sum_expenses")}
              {sum(t("Ergebnis (Ertrag − Aufwand)"), "result", "total")}
            </tbody>
          </table>
          <Show when={editable()}>
            <p class="small muted">{t("Beträge positiv eingeben, auch beim Aufwand. Leere Felder zählen als 0. Die Summen werden beim Speichern neu berechnet.")}</p>
            <button class="btn primary" disabled={saving()}>{t("Budget speichern")}</button>
          </Show>
        </form>
      </section>
      <p class="small muted">{t("Das Budget ist ein Plan, keine Buchung: es steht in budget/%(file)s im Datenverzeichnis, die Buchhaltung bleibt unverändert. Üblich ist, dass die Vereinsversammlung das Budget für das kommende Jahr zusammen mit der Jahresrechnung genehmigt.", { file: `${data().fy.replace("/", "-")}.yaml` })}</p>
    </>
  );
}
