import { For, refresh, Show } from "solid-js";
import { api } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { t } from "../i18n";
import { type ModuleInfo, selectionProblem } from "../modules";
import { invalidateMeta, loadSession } from "../session";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";

/** Settings → Modules: the board decides which parts of Zäme the association uses. */
export default function AdminModules() {
  useTitle(() => t("Module"));
  const data = useData(() => api.get("/api/admin/modules"));
  const [onSubmit, busy] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const on = new Set(fd.getAll("on").map(String));
    // a module that can't run here keeps the board's choice (the checkbox is disabled)
    for (const m of data().modules) if (!m.available && m.chosen) on.add(m.key);
    const problem = selectionProblem(on, data().modules);
    if (problem) throw new Error(problem);
    const res = await api.put("/api/admin/modules",
      { modules: Object.fromEntries(data().modules.map((m) => [m.key, on.has(m.key)])) });
    invalidateMeta();
    await loadSession();
    flash(res.message);
    refresh(data);
  });
  return (
    <>
      <h1>{t("Module")}</h1>
      <p class="muted">{t("Mitglieder und Buchhaltung sind immer dabei. Alles andere schaltet ihr hier ein, wenn euer Verein es braucht. Ausschalten löscht nichts: die Daten bleiben gespeichert und sind wieder da, sobald das Modul eingeschaltet wird.")}</p>
      <Show when={data().missing.length}>
        <p class="flash warn">{t("Eingeschaltet, aber nicht mehr installiert: %(list)s. Die Daten bleiben im Datenverzeichnis; die Person, die Zäme betreibt, kann das Modul wieder installieren.", { list: data().missing.join(", ") })}</p>
      </Show>
      <Show when={data().modules.some((m) => m.external)}>
        <p class="muted small">{t("Erweiterungen sind Module, die nicht zu Zäme gehören. Sie sehen alle Daten des Vereins: Schaltet sie nur ein, wenn ihr der Herkunft vertraut.")}</p>
      </Show>
      <form onSubmit={onSubmit}>
        <div class="grid two">
          <For each={data().modules}>
            {(m) => (
              <section class="card module">
                <label class="check">
                  <input type="checkbox" name="on" value={m.key} defaultChecked={m.chosen} disabled={!m.available} />
                  <strong>{m.label}</strong>
                  <Show when={m.enabled}><span class="badge s-bezahlt">{t("eingeschaltet")}</span></Show>
                  <Show when={m.external}><span class="badge">{t("Erweiterung")}</span></Show>
                </label>
                <p class="small">{m.description}</p>
                <Show when={m.external}>
                  <p class="muted small">
                    {t("Nicht Teil von Zäme: %(package)s %(version)s.", { package: m.package || m.key, version: m.version })}{" "}
                    <Show when={m.source_url}><a href={m.source_url} rel="noopener">{t("Quellcode")}</a></Show>
                  </p>
                  <Show when={m.permissions.length}>
                    <p class="muted small">{t("Neue Berechtigungen: %(list)s", { list: m.permissions.join(", ") })}</p>
                  </Show>
                </Show>
                <Show when={m.requires.length}>
                  <p class="muted small">{t("Braucht: %(list)s", { list: m.requires.map((r) => r.label).join(", ") })}</p>
                </Show>
                <Show when={m.required_by.length}>
                  <p class="muted small">{t("Gebraucht von: %(list)s", { list: m.required_by.map((r) => r.label).join(", ") })}</p>
                </Show>
                <Show when={!m.available}><p class="flash warn small">{m.unavailable_reason}</p></Show>
              </section>
            )}
          </For>
        </div>
        <div class="actions"><button class="btn primary" disabled={busy()}>{t("Module speichern")}</button></div>
      </form>
    </>
  );
}
