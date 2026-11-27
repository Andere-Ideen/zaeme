import { For } from "solid-js";
import { query, type Model } from "../api";
import { money } from "../format";
import { t } from "../i18n";
import { resultClass, type ProjectLine } from "../projects";

/** Income, expenses and result per project, then what has no project and the total (= income statement). */
export function ProjectResults(props: { report: Model<"ProjectReport">; fy: string; links?: boolean }) {
  const row = (l: ProjectLine, cls = "") => (
    <tr class={cls}>
      <td>
        {l.key && props.links ? <a href={`/finance/journal${query({ project: l.key, fy: props.fy })}`}>{l.label}</a> : l.label}
        {l.key && !l.active ? <span class="muted small"> · {t("abgeschlossen")}</span> : ""}
      </td>
      <td class="r num">{money(l.income, true)}</td>
      <td class="r num">{money(l.expenses, true)}</td>
      <td class={`r num ${resultClass(l)}`}>{money(l.result)}</td>
    </tr>
  );
  return (
    <table class="report-table projects">
      <thead><tr><th>{t("Projekt")}</th><th class="r">{t("Ertrag")}</th><th class="r">{t("Aufwand")}</th><th class="r">{t("Ergebnis")}</th></tr></thead>
      <tbody>
        <For each={props.report.projects}>{(l) => row(l)}</For>
        {row({ ...props.report.none, label: t("Ohne Projekt") }, "muted")}
        {row({ ...props.report.total, label: t("Total (wie Erfolgsrechnung)") }, "total")}
      </tbody>
    </table>
  );
}
