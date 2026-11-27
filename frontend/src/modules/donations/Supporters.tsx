import { createSignal, For, refresh, Show } from "solid-js";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money } from "../../format";
import { lang, t } from "../../i18n";
import { can, getMeta } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { levelsFrom } from "./donations";

/** /donations/supporters: the supporter levels and who has which one now (from the donations of
 * the last months). Other systems of the association read the same list with a read-only API token. */
export default function Supporters() {
  useTitle(() => t("Unterstützer/innen"));
  const data = useData(() => api.get("/api/donations/supporters"));
  const meta = useData(() => getMeta(lang()));
  const [extra, setExtra] = createSignal(0);
  const [save, busy] = useSubmit(async (form) => {
    const res = await api.put("/api/donations/supporters/levels", { levels: levelsFrom(new FormData(form)) });
    flash(t("Stufen gespeichert."));
    setExtra(0);
    refresh(data);
    return res;
  });
  const rows = () => [...data().levels.map((l) => ({ ...l, project: l.project ?? "" })),
    ...Array.from({ length: extra() }, () => ({ key: "", label: "", amount: "", months: 12, project: "" }))];
  return (
    <>
      <div class="pagehead">
        <h1>{t("Unterstützer/innen")} <span class="muted">({data().rows.length})</span></h1>
        <div class="actions"><a class="btn" href="/donations">{t("← Spenden")}</a></div>
      </div>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Spender/in")}</th><th>{t("Stufe")}</th><th class="r">{t("Gezählt")}</th><th>{t("bis")}</th></tr></thead>
            <tbody>
              <For each={data().rows} fallback={<tr><td colspan={4} class="muted">{data().levels.length ? t("Noch niemand hat eine Stufe erreicht.") : t("Zuerst Stufen festlegen.")}</td></tr>}>
                {(r) => (
                  <tr>
                    <td><a href={`/donations/donors/${r.donor}`}>{r.name}</a><Show when={r.member}> <span class="muted small">({t("Mitglied")})</span></Show></td>
                    <td><span class="badge supporter">{r.status.label}</span></td>
                    <td class="r num">{money(r.status.total)}</td>
                    <td>{date(r.status.until)}</td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <section class="card">
          <h2>{t("Stufen")}</h2>
          <p class="muted small">{t("Eine Stufe hat, wer in den letzten Monaten mindestens den Betrag gespendet hat (nur Spenden auf das Projekt, wenn eines gewählt ist, z.B. für eine Arbeitsgruppe). Zäme rechnet sie aus den Spendenbuchungen; eine stornierte Spende zählt nicht. Andere Systeme des Vereins können die Liste mit einem API-Token (Buchhaltung lesen) abrufen, z.B. um Unterstützer/innen freizuschalten.")}</p>
          <form id="levels" onSubmit={save}>
            <div class="scroll-x"><table class="list levels">
              <thead><tr><th>{t("Schlüssel")}</th><th>{t("Bezeichnung")}</th><th class="r">{t("Mindestens (%(currency)s)", { currency: meta().currency })}</th><th class="r">{t("Monate")}</th><th>{t("Projekt")}</th></tr></thead>
              <tbody>
                <For each={rows()}>{(l, i) => (
                  <tr>
                    <td><input name={`key_${i()}`} defaultValue={l.key} maxlength={40} pattern="[a-z0-9][a-z0-9-]*" readonly={!can("finance.write")} aria-label={t("Schlüssel")} /></td>
                    <td><input name={`label_${i()}`} defaultValue={l.label} maxlength={80} readonly={!can("finance.write")} aria-label={t("Bezeichnung")} /></td>
                    <td class="r"><input name={`amount_${i()}`} defaultValue={l.amount} inputmode="decimal" readonly={!can("finance.write")} aria-label={t("Mindestbetrag")} /></td>
                    <td class="r"><input name={`months_${i()}`} type="number" min="1" max="120" defaultValue={String(l.months)} readonly={!can("finance.write")} aria-label={t("Monate")} /></td>
                    <td><select name={`project_${i()}`} disabled={!can("finance.write")} aria-label={t("Projekt")}>
                      <option value="">{t("alle Spenden")}</option>
                      <For each={data().projects}>{(p) => <option value={p.key} defaultSelected={l.project === p.key}>{p.label}</option>}</For>
                    </select></td>
                  </tr>
                )}</For>
              </tbody>
            </table></div>
            <Show when={can("finance.write")}>
              <p class="muted small">{t("Eine Zeile ohne Schlüssel wird gelöscht.")}</p>
              <div class="actions">
                <button type="button" class="btn" onClick={() => setExtra(extra() + 1)}>{t("Stufe hinzufügen")}</button>
                <button class="btn primary" disabled={busy()}>{t("Stufen speichern")}</button>
              </div>
            </Show>
          </form>
        </section>
      </div>
    </>
  );
}
