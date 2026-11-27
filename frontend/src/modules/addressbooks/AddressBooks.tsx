import { For, refresh, Show } from "solid-js";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { countLabel, describe, settingBody, stamp } from "./addressBooks";

/** /address-books: who sees my contact data, the address books to download (.vcf), the provider's sync. */
export default function AddressBooks() {
  useTitle(() => t("Adressbücher"));
  const data = useData(() => api.get("/api/address-books"));
  const [save, saving] = useSubmit(async (form) => {
    flash((await api.put("/api/address-books/me", settingBody(form))).message);
    refresh(data);
  });
  const [sync, syncing] = useSubmit(async () => {
    flash((await api.post("/api/address-books/sync", {})).message);
    refresh(data);
  });
  return (
    <>
      <h1>{t("Adressbücher")}</h1>
      <p class="muted">{t("Ein Adressbuch pro Gruppe zum Herunterladen (vCard, .vcf): für das Telefon, Thunderbird oder Outlook. Die Adressbücher kommen aus der Mitgliederliste; Korrekturen machst du hier in Zäme, nicht im Telefon.")}</p>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Adressbuch")}</th><th>{t("Inhalt")}</th><th /></tr></thead>
            <tbody>
              <For each={data().books} fallback={<tr><td colspan={3} class="muted">{t("Du bist in keiner Gruppe.")}</td></tr>}>
                {(b) => (
                  <tr>
                    <td>{b.name}<Show when={b.auto}> <span class="badge">{t("automatisch")}</span></Show></td>
                    <td>{countLabel(b.count)}<Show when={!b.full}><br /><span class="muted small">{t("nur wer teilt")}</span></Show></td>
                    <td><a class="btn small" href={b.url} download>{t("Herunterladen (.vcf)")}</a></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
          <Show when={can("members.read")}>
            <p class="small muted pad">{t("Als Vorstand siehst du in jedem Adressbuch alle Mitglieder der Gruppe mit Name, E-Mail, Telefon und Adresse. Behandle die Dateien vertraulich und lösche sie, wenn du sie nicht mehr brauchst.")}</p>
          </Show>
        </section>
        <div>
          <Show when={data().setting}>
            {(s) => (
              <section class="card">
                <h2>{t("Wer sieht meine Kontaktdaten?")}</h2>
                <p class="small">{t("Der Vorstand sieht sie immer, weil er den Verein führt. Andere Mitglieder sehen sie nur, wenn du es hier erlaubst, und nur die gewählten Angaben.")}</p>
                <p class="small"><strong>{t("Jetzt:")}</strong> {describe(s(), data().visibilities, data().fields)}</p>
                <form onSubmit={save}>
                  <fieldset class="field"><legend>{t("Sichtbar für")}</legend>
                    <For each={data().visibilities}>
                      {(v) => <label class="check"><input type="radio" name="visibility" value={v.key} defaultChecked={s().visibility === v.key} /> {v.label}</label>}
                    </For>
                  </fieldset>
                  <p class="small muted">{t("«Meine Gruppen»: die Arbeitsgruppen, in denen du bist, und der Vorstand. «Alle Mitglieder»: auch die automatischen Gruppen (alle Mitglieder, Kategorien).")}</p>
                  <fieldset class="field"><legend>{t("Welche Angaben")}</legend>
                    <For each={data().fields}>
                      {(f) => <label class="check"><input type="checkbox" name="fields" value={f.key} defaultChecked={s().fields.includes(f.key)} /> {f.label}</label>}
                    </For>
                  </fieldset>
                  <div class="actions"><button class="btn primary" disabled={saving()}>{t("Speichern")}</button></div>
                </form>
              </section>
            )}
          </Show>
          <Show when={data().provider}>
            {(p) => (
              <section class="card">
                <h2>{t("Abgleich mit dem Server")}</h2>
                <Show when={p().kind !== "none"} fallback={
                  <p class="small muted">{t("Es ist noch kein Kalender- und Adressbuch-Server verbunden. Die Adressbücher gibt es hier zum Herunterladen.")}</p>
                }>
                  <dl class="kv">
                    <dt>{t("Ziel")}</dt><dd>{p().kind === "dav" ? t("CalDAV/CardDAV-Server") : t("Ordner")}<Show when={p().where}> <span class="muted mono">{p().where}</span></Show></dd>
                    <dt>{t("Letzter Abgleich")}</dt><dd>{p().at ? stamp(p().at) : t("noch nie")}<Show when={p().result}><br /><span class="muted">{p().result}</span></Show></dd>
                    <Show when={p().error}><dt>{t("Fehler")}</dt><dd>{p().error}</dd></Show>
                  </dl>
                  <Show when={p().pending}><p class="small muted">{t("Ein Abgleich wartet auf den Hintergrunddienst.")}</p></Show>
                  <form onSubmit={sync}><button class="btn small" disabled={syncing()}>{t("Jetzt abgleichen")}</button></form>
                </Show>
                <p class="small"><a href="/admin/dav">{t("Server einrichten (CalDAV und CardDAV)")}</a></p>
              </section>
            )}
          </Show>
        </div>
      </div>
    </>
  );
}
