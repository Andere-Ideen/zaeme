// Pages of optional modules: when the module is switched off, the page explains that instead of
// failing on the API's 404. Admins get a link to switch it on.
import { Show } from "solid-js";
import type { Component } from "solid-js";
import { t } from "../i18n";
import { can, has } from "../session";

export function ModuleOff() {
  return (
    <div class="card narrow">
      <h1>{t("Modul ausgeschaltet")}</h1>
      <p>{t("Diese Funktion ist in eurem Verein ausgeschaltet. Die Daten bleiben gespeichert und sind wieder da, sobald das Modul eingeschaltet wird.")}</p>
      <div class="actions">
        <Show when={can("settings.manage")}><a class="btn primary" href="/admin/modules">{t("Module verwalten")}</a></Show>
        <a class="btn" href="/">{t("Zur Übersicht")}</a>
      </div>
    </div>
  );
}

/** The page component, shown only while `module` is on. */
export function gate<P extends object>(module: string, Page: Component<P>): Component<P> {
  return (props: P) => <Show when={has(module)} fallback={<ModuleOff />}><Page {...props} /></Show>;
}
