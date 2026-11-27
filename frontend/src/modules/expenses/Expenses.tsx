import { createSignal, For, refresh, Show } from "solid-js";
import { api, url } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { lang, t, tHtml } from "../../i18n";
import { can, getMeta } from "../../session";
import { useTitle } from "../../title";
import { StatusBadge, useAction, useSubmit } from "../../components/ui";

/** Every member and external person: submit an expense claim with its receipt or a bill for work
 * (hours × rate or an amount), see the own claims with their status and withdraw one that is not
 * decided yet. */
export default function Expenses() {
  useTitle(() => t("Spesen"));
  const data = useData(() => api.get("/api/expenses/mine"));
  const meta = useData(() => getMeta(lang()));
  const [kind, setKind] = createSignal<"expense" | "work">("expense");
  const work = () => kind() === "work";
  const [submit, busy] = useSubmit(async (form) => {
    const res = await api.post("/api/expenses", new FormData(form));
    flash(res.message);
    form.reset();
    setKind("expense");
    refresh(data);
  });
  const [withdraw, withdrawing] = useAction(async (id: string) => {
    flash((await api.post("/api/expenses/{claim_id}/withdraw", {}, { claim_id: id })).message);
    refresh(data);
  }, (id) => t("Spesen %(id)s zurückziehen? Sie werden dann nicht ausbezahlt.", { id }));
  return (
    <>
      <div class="pagehead">
        <h1>{t("Spesen")}</h1>
        <Show when={can("finance.read")}>
          <div class="actions"><a class="btn" href="/finance/expenses">{t("Alle Spesen")}</a></div>
        </Show>
      </div>
      <div class="grid two">
        <section class="card">
          <h2>{t("Spesen einreichen")}</h2>
          <Show when={data().member} fallback={<p class="muted">{t("Zu diesem Login gibt es keinen Mitgliederdatensatz.")}</p>}>
            <Show when={!data().iban}>
              <div class="flash warn" innerHTML={tHtml("Damit wir dir das Geld überweisen können, trage bitte deine IBAN unter <a href=\"%(url)s\">Meine Daten</a> ein.", { url: "/me" })} />
            </Show>
            <form id="claim" class="form-grid" onSubmit={submit}>
              <fieldset class="wide choices">
                <legend>{t("Was rechnest du ab?")}</legend>
                <label class="check"><input type="radio" name="kind" value="expense" defaultChecked onChange={() => setKind("expense")} /> {t("Spesen (Geld ausgelegt)")}</label>
                <label class="check"><input type="radio" name="kind" value="work" onChange={() => setKind("work")} /> {t("Arbeit (Stunden oder Betrag)")}</label>
              </fieldset>
              <label class="field"><span>{work() ? t("Datum der Arbeit") : t("Datum der Ausgabe")}</span><input type="date" name="date" defaultValue={today()} max={today()} required /></label>
              <Show when={work()}>
                <label class="field"><span>{t("Stunden")}</span><input name="hours" inputmode="decimal" placeholder="0" /></label>
                <label class="field"><span>{t("Stundenansatz (%(currency)s, optional)", { currency: meta().currency })}</span>
                  <input name="rate" inputmode="decimal" placeholder="0.00" /></label>
              </Show>
              <label class="field"><span>{work() ? t("Betrag (%(currency)s, leer: Stunden × Ansatz)", { currency: meta().currency }) : t("Betrag (%(currency)s)", { currency: meta().currency })}</span>
                <input name="amount" inputmode="decimal" placeholder="0.00" required={!work()} /></label>
              <label class="field wide"><span>{work() ? t("Welche Arbeit?") : t("Wofür?")}</span>
                <input name="text" required maxlength={200} placeholder={work() ? t("z.B. Website gepflegt, Oktober") : t("z.B. Zugbillett an die Delegiertenversammlung")} /></label>
              <Show when={work()} fallback={
                <label class="field wide"><span>{t("Quittung (PDF oder Foto)")}</span>
                  <input type="file" name="receipt" accept=".pdf,.png,.jpg,.jpeg,.webp,image/*,application/pdf" required /></label>}>
                <label class="field wide"><span>{t("Eigene Rechnung (optional, PDF oder Foto)")}</span>
                  <input type="file" name="receipt" accept=".pdf,.png,.jpg,.jpeg,.webp,image/*,application/pdf" /></label>
                <label class="check wide"><input type="checkbox" name="self_employed" value="true" /> {t("Ich bin selbständig erwerbend (bei der AHV angemeldet) und stelle diese Arbeit in Rechnung.")}</label>
              </Show>
              <div class="actions wide"><button class="btn primary" disabled={busy()}>{t("Einreichen")}</button></div>
            </form>
            <Show when={work()} fallback={<p class="muted small">{t("Kassier/in prüft die Spesen. Nach der Genehmigung wird der Betrag auf deine IBAN überwiesen. Die Quittung wird als Beleg 10 Jahre aufbewahrt (Art. 958f OR).")}</p>}>
              <p class="muted small">{t("Ohne eigene Rechnung macht Zäme aus deinen Angaben einen Arbeitsrapport als Beleg. Bist du nicht selbständig erwerbend, ist die Bezahlung Lohn: Kassier/in klärt dann die AHV-Beiträge.")}</p>
            </Show>
          </Show>
        </section>
        <section class="card">
          <h2>{t("Meine Spesen")}</h2>
          <table class="list">
            <thead><tr><th>{t("Nr.")}</th><th>{t("Datum")}</th><th>{t("Text")}</th><th class="r">{t("Betrag")}</th><th>{t("Status")}</th><th /></tr></thead>
            <tbody>
              <For each={data().claims} fallback={<tr><td colspan={6} class="muted">{t("Noch keine Spesen eingereicht.")}</td></tr>}>
                {(c) => (
                  <tr>
                    <td class="mono"><a href={url("/api/expenses/{claim_id}/receipt", { claim_id: c.id })} target="_blank" rel="noopener"
                      title={t("Quittung ansehen")}>{c.id}</a></td>
                    <td>{date(c.date)}</td>
                    <td><Show when={c.kind === "work"}><span class="badge">{c.kind_label}</span> </Show>{c.text}<Show when={c.reason}><div class="small muted">{t("Grund: %(reason)s", { reason: c.reason })}</div></Show></td>
                    <td class="r num">{money(c.amount)}</td>
                    <td><StatusBadge status={c.status} label={c.status_label} /></td>
                    <td class="r"><Show when={c.status === "eingereicht"}>
                      <button type="button" class="btn small" disabled={withdrawing()} onClick={() => withdraw(c.id)}>{t("Zurückziehen")}</button>
                    </Show></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
      </div>
    </>
  );
}
