import { createSignal, For, refresh, Show } from "solid-js";
import { api } from "../../api";
import { useData } from "../../data";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { CodeCard, CodeForm } from "./ui";

/** /twint: the association's TWINT codes (from TWINT's portal), per group, event or for donations. */
export default function Twint() {
  useTitle(() => t("TWINT"));
  const data = useData(() => api.get("/api/twint"));
  const [editing, setEditing] = createSignal("");
  const [archived, setArchived] = createSignal(false);
  const rows = () => data().rows.filter((c) => archived() || !c.archived);
  const saved = () => { setEditing(""); refresh(data); };
  return (
    <>
      <div class="pagehead">
        <h1>{t("TWINT")}</h1>
        <div class="actions">
          <Show when={can("finance.read")}><a class="btn" href="/finance/twint">{t("TWINT-Auszahlungen")}</a></Show>
        </div>
      </div>
      <div class="grid two">
        <section class="card">
          <h2>{t("TWINT-Codes")}</h2>
          <label class="check small"><input type="checkbox" checked={archived()} onChange={(e) => setArchived(e.currentTarget.checked)} /> {t("auch archivierte zeigen")}</label>
          <For each={rows()} fallback={<p class="muted">{t("Noch keine TWINT-Codes.")}</p>}>
            {(c) => (
              <Show when={editing() === c.id} fallback={
                <CodeCard code={c}>
                  <p class="small muted">
                    <Show when={c.group_name}>{t("Gruppe: %(name)s", { name: c.group_name ?? "" })} · </Show>
                    <Show when={c.event_title}>{t("Anlass: %(name)s", { name: c.event_title ?? "" })} · </Show>
                    <Show when={c.account_label}>{c.account_label}</Show>
                    <Show when={c.project_label}> · {c.project_label}</Show>
                    <Show when={c.archived}> · <span class="badge">{t("archiviert")}</span></Show>
                  </p>
                  <Show when={c.can_edit}><button type="button" class="btn small" onClick={() => setEditing(c.id)}>{t("Bearbeiten")}</button></Show>
                </CodeCard>}>
                <CodeForm code={c} list={data()} onSaved={saved} onCancel={() => setEditing("")} />
              </Show>
            )}
          </For>
        </section>
        <section class="card">
          <h2>{t("TWINT-Code hinzufügen")}</h2>
          <p class="muted small">{t("Zäme erstellt keine TWINT-Codes selbst: Den Code (Sticker) oder Zahlungslink erstellt der Verein kostenlos im TWINT-Portal oder beim TWINT-Angebot für Vereine, am besten einen pro Zweck. Hier eingetragen, erscheint er auf der Seite der Gruppe oder des Anlasses und als Plakat zum Ausdrucken.")}</p>
          <Show when={data().can_add} fallback={<p class="muted">{t("TWINT-Codes erfassen Kassier/in und die Leitung einer Gruppe.")}</p>}>
            <CodeForm list={data()} onSaved={saved} />
          </Show>
        </section>
      </div>
    </>
  );
}
