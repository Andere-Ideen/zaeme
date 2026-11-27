import { For, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, query, type Model } from "../api";
import { useData } from "../data";
import { date, money } from "../format";
import { t } from "../i18n";
import { can, has } from "../session";
import { useBodyClass, useTitle } from "../title";
import { FyPicker } from "../components/ui";
import { ProjectResults } from "../components/ProjectResults";
import { diffClass, lineShown, showBudget } from "../modules/budget/report";

type Line = Model<"AccountAmount">;
const byName = (lines: Line[] = []) => Object.fromEntries(lines.map((l) => [l.account.name, l.amount]));
const add = (a: string, b: string) => Number(a) + Number(b);

export default function Reports() {
  useBodyClass("report");
  const [search] = useSearchParams<{ fy: string }>();
  const d = useData(() => api.get("/api/finance/reports", { fy: search.fy }));
  useTitle(() => t("Jahresrechnung"));
  const prevInc = () => ({ ...byName(d().income_prev.income), ...byName(d().income_prev.expenses) });
  const prevBs = () => Object.assign({}, ...Object.values(d().balance_prev.sections).map(byName));
  const incomeRows = (lines: Line[]) => lines.filter((l) => lineShown(l.account.name, l.amount, prevInc(), d().budget));
  const row = (l: Line, prev: Record<string, string>) => (
    <tr><td>{l.account.display}</td><td class="r num">{money(l.amount)}</td><td class="r num muted">{money(prev[l.account.name] ?? 0, true)}</td></tr>
  );
  // budget module: budget and difference (actual - budget) between this year and last year
  const budget = () => (showBudget(d().budget) ? d().budget : null);
  const cols = () => (budget() ? 5 : 3);
  const budgetCells = (cell: { budget: string; diff: string } | undefined, root: "Income" | "Expenses" | "result") => (
    <Show when={budget()}>
      <td class="r num">{money(cell?.budget ?? 0, true)}</td>
      <td class={`r num ${diffClass(cell?.diff ?? "0", root)}`}>{money(cell?.diff ?? 0, true)}</td>
    </Show>
  );
  const incomeRow = (l: Line, root: "Income" | "Expenses") => (
    <tr><td>{l.account.display}</td><td class="r num">{money(l.amount)}</td>
      {budgetCells(budget()?.accounts[l.account.name], root)}
      <td class="r num muted">{money(prevInc()[l.account.name] ?? 0, true)}</td></tr>
  );
  return (
    <>
      <div class="pagehead noprint">
        <h1>{t("Jahresrechnung")}</h1>
        <div class="actions"><FyPicker fys={d().fys} fy={d().fy} />
          <Show when={has("budget")}><a class="btn" href={`/finance/budget${query({ fy: d().fy })}`}>{t("Budget")}</a></Show>
          <button class="btn" type="button" onClick={() => window.print()}>{t("Drucken / PDF")}</button></div>
      </div>
      <article class="card sheet">
        <header class="sheet-head">
          <div>
            <h1>{d().association}</h1>
            <p>{t("Jahresrechnung %(year)s", { year: d().fy })}
              <Show when={!d().final}> – <strong>{t("provisorisch, Stand %(date)s", { date: date(d().upto) })}</strong></Show></p>
          </div>
          <div class="muted small r">{d().address.street} {d().address.house_no}<br />{d().address.postcode} {d().address.city}</div>
        </header>

        <h2>{t("Erfolgsrechnung %(start)s – %(end)s", { start: date(d().income.start), end: date(d().income.end) })}</h2>
        <table class="report-table">
          <thead><tr><th /><th class="r">{d().fy}</th>
            <Show when={budget()}><th class="r">{t("Budget")}</th><th class="r">{t("Abweichung")}</th></Show>
            <th class="r muted">{t("Vorjahr %(year)s", { year: d().prev_label })}</th></tr></thead>
          <tbody>
            <tr class="group"><td colspan={cols()}>{t("Ertrag")}</td></tr>
            <For each={incomeRows(d().income.income)}>{(l) => incomeRow(l, "Income")}</For>
            <tr class="sum"><td>{t("Total Ertrag")}</td><td class="r num">{money(d().income.sum_income)}</td>
              {budgetCells(budget()?.sum_income, "Income")}<td class="r num muted">{money(d().income_prev.sum_income)}</td></tr>
            <tr class="group"><td colspan={cols()}>{t("Aufwand")}</td></tr>
            <For each={incomeRows(d().income.expenses)}>{(l) => incomeRow(l, "Expenses")}</For>
            <tr class="sum"><td>{t("Total Aufwand")}</td><td class="r num">{money(d().income.sum_expenses)}</td>
              {budgetCells(budget()?.sum_expenses, "Expenses")}<td class="r num muted">{money(d().income_prev.sum_expenses)}</td></tr>
            <tr class="total">
              <td>{Number(d().income.result) >= 0 ? t("Gewinn (Ertrags-/Aufwandüberschuss)") : t("Verlust (Ertrags-/Aufwandüberschuss)")}</td>
              <td class="r num">{money(d().income.result)}</td>
              {budgetCells(budget()?.result, "result")}<td class="r num muted">{money(d().income_prev.result)}</td>
            </tr>
          </tbody>
        </table>
        <Show when={budget() && !d().final}>
          <p class="small muted">{t("Abweichung = Ist minus Budget. Das Geschäftsjahr läuft noch: das Budget gilt für das ganze Jahr.")}</p>
        </Show>
        <Show when={d().budget?.empty && can("finance.write")}>
          <p class="noprint small"><a href={`/finance/budget${query({ fy: d().fy })}`}>{t("Budget für %(year)s erfassen", { year: d().fy })}</a></p>
        </Show>

        <Show when={d().projects}>
          {(p) => (
            <>
              <h2>{t("Ergebnis nach Projekt %(start)s – %(end)s", { start: date(p().start), end: date(p().end) })}</h2>
              <ProjectResults report={p()} fy={d().fy} />
              <p class="noprint small"><a href={`/finance/projects${query({ fy: d().fy })}`}>{t("Projekte")}</a>{" · "}
                <a href={`/api/finance/projects/results.csv${query({ fy: d().fy })}`} download>{t("CSV-Export")}</a></p>
            </>
          )}
        </Show>

        <h2>{t("Bilanz (Vermögensrechnung) per %(date)s", { date: date(d().balance.date) })}</h2>
        <div class="grid two tight-grid">
          <table class="report-table">
            <thead><tr><th>{t("Aktiven")}</th><th class="r">{d().fy}</th><th class="r muted">{t("Vorjahr")}</th></tr></thead>
            <tbody>
              <For each={d().balance.sections.Assets ?? []}>{(l: Line) => row(l, prevBs())}</For>
              <tr class="total"><td>{t("Total Aktiven")}</td><td class="r num">{money(d().balance.sum_assets)}</td><td class="r num muted">{money(d().balance_prev.sum_assets)}</td></tr>
            </tbody>
          </table>
          <table class="report-table">
            <thead><tr><th>{t("Passiven")}</th><th class="r">{d().fy}</th><th class="r muted">{t("Vorjahr")}</th></tr></thead>
            <tbody>
              <For each={d().balance.sections.Liabilities ?? []}>{(l: Line) => row(l, prevBs())}</For>
              <tr class="sum"><td>{t("Total Fremdkapital")}</td><td class="r num">{money(d().balance.sum_liabilities)}</td><td class="r num muted">{money(d().balance_prev.sum_liabilities)}</td></tr>
              <For each={d().balance.sections.Equity ?? []}>{(l: Line) => row(l, prevBs())}</For>
              <tr><td>{t("Ergebnisse Vorjahre")}</td><td class="r num">{money(d().balance.prior_results)}</td><td class="r num muted">{money(d().balance_prev.prior_results)}</td></tr>
              <tr><td>{t("Ergebnis %(year)s", { year: d().fy })}</td><td class="r num">{money(d().balance.current_result)}</td><td class="r num muted">{money(d().balance_prev.current_result)}</td></tr>
              <tr class="sum"><td>{t("Total Vereinsvermögen")}</td><td class="r num">{money(d().balance.sum_equity)}</td><td class="r num muted">{money(d().balance_prev.sum_equity)}</td></tr>
              <tr class="total"><td>{t("Total Passiven")}</td>
                <td class="r num">{money(add(d().balance.sum_liabilities, d().balance.sum_equity))}</td>
                <td class="r num muted">{money(add(d().balance_prev.sum_liabilities, d().balance_prev.sum_equity))}</td></tr>
            </tbody>
          </table>
        </div>
        <Show when={!d().balance.balanced}><div class="flash error">{t("Bilanz ist nicht ausgeglichen – bitte Buchhaltung prüfen.")}</div></Show>

        <footer class="signatures">
          <div><span>{t("Ort, Datum")}</span></div>
          <div><span>{t("Kassier/in")}</span></div>
          <div><span>{t("Revisor/in")}</span></div>
        </footer>
        <p class="muted small">{t("Erstellt mit Zäme aus der beancount-Buchhaltung. Die Jahresrechnung wird der Vereinsversammlung zur Genehmigung vorgelegt (Art. 65 ZGB / Statuten). Bücher und Belege werden 10 Jahre aufbewahrt (Art. 958f OR).")}</p>
      </article>
    </>
  );
}
