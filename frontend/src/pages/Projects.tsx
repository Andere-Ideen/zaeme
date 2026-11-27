import { For, refresh, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, query } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { t } from "../i18n";
import { can } from "../session";
import { useTitle } from "../title";
import { FyPicker, useSubmit } from "../components/ui";
import { ProjectResults } from "../components/ProjectResults";
import { readProjectRows } from "../projects";

const NEW_ROWS = 2;

/** Cost centres / projects: result per project of a fiscal year, and the list (treasurer). */
export default function Projects() {
  useTitle(() => t("Projekte"));
  const [search] = useSearchParams<{ fy: string }>();
  const results = useData(() => api.get("/api/finance/projects/results", { fy: search.fy }));
  const list = useData(() => api.get("/api/finance/projects"));
  const [save, saving] = useSubmit(async (form) => {
    const res = await api.put("/api/finance/projects", { projects: readProjectRows(new FormData(form)) });
    flash(t("Projekte gespeichert (%(n)s).", { n: res.projects.length }));
    form.querySelectorAll<HTMLInputElement>("input[data-new]").forEach((el) => (el.value = ""));
    refresh(list);
    refresh(results);
  });
  // the defined projects, then empty rows for new ones (a key is made from the label)
  const rows = () => [...list().projects.map((p) => ({ ...p, fresh: false })),
    ...Array.from({ length: NEW_ROWS }, () => ({ key: "", label: "", active: true, in_use: false, fresh: true }))];
  return (
    <>
      <div class="pagehead">
        <h1>{t("Projekte")} <span class="muted">{results().fy}</span></h1>
        <div class="actions">
          <FyPicker fys={results().fys} fy={results().fy} />
          <a class="btn" href={`/api/finance/projects/results.csv${query({ fy: results().fy })}`} download>CSV</a>
          <a class="btn" href="/finance">{t("← Buchhaltung")}</a>
        </div>
      </div>
      <div class="grid two">
        <section class="card">
          <h2>{t("Ergebnis nach Projekt")}</h2>
          <Show when={results().projects.length} fallback={<p class="muted">{t("Noch keine Projekte.")}</p>}>
            <ProjectResults report={results()} fy={results().fy} links />
          </Show>
          <p class="muted small">{t("Ertrag und Aufwand der Buchungen mit diesem Projekt. Zusammen mit «Ohne Projekt» ergibt das die Erfolgsrechnung.")}</p>
        </section>
        <section class="card">
          <h2>{t("Projekte und Kostenstellen")}</h2>
          <Show when={can("finance.write")} fallback={
            <ul><For each={list().projects}>{(p) => <li>{p.label} <span class="mono small muted">#projekt-{p.key}</span></li>}</For></ul>
          }>
            <form id="projects" onSubmit={save}>
              <table class="tight">
                <thead><tr><th>{t("Bezeichnung")}</th><th>{t("Schlüssel")}</th><th>{t("aktiv")}</th></tr></thead>
                <tbody>
                  <For each={rows()}>
                    {(p, i) => (
                      <tr>
                        <td><input name="pr_label" defaultValue={p.label} aria-label={t("Bezeichnung")} maxlength={80}
                          placeholder={p.fresh ? t("z.B. Sommerfest 2026") : ""} data-new={p.fresh ? "" : undefined} /></td>
                        <td class="mono small muted"><input type="hidden" name="pr_key" value={p.key} />{p.fresh ? t("(neu)") : p.key}</td>
                        <td><input type="checkbox" name="pr_active" value={String(i())} defaultChecked={p.active}
                          aria-label={t("aktiv")} /></td>
                      </tr>
                    )}
                  </For>
                </tbody>
              </table>
              <button class="btn primary" disabled={saving()}>{t("Speichern")}</button>
            </form>
            <p class="muted small">{t("Ein Projekt ohne Haken ist abgeschlossen: es bleibt in den Berichten, wird beim Buchen aber nicht mehr angeboten. Ein Projekt ohne Buchungen entfernst du, indem du die Bezeichnung leerst.")}</p>
          </Show>
          <p class="muted small">{t("Das Projekt steht in der Buchhaltung als beancount-Tag #projekt-<Schlüssel> an der Buchung. Buchungen werden nicht geändert: ein falsches Projekt korrigierst du auf dem Beleg (Storno und neue Buchung).")}</p>
        </section>
      </div>
    </>
  );
}
