import { For, refresh, Show } from "solid-js";
import { api, query } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { payoutLines } from "./twint";

/** /finance/twint: book a TWINT payout from TWINT's statement, per code gross amount and fee. */
export default function Payouts() {
  useTitle(() => t("TWINT-Auszahlungen"));
  const data = useData(() => api.get("/api/twint/payouts"));
  const [book, busy] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const lines = payoutLines(fd, data().codes.map((c) => c.key));
    const body = new FormData();
    body.set("date", String(fd.get("date") ?? ""));
    body.set("reference", String(fd.get("reference") ?? ""));
    body.set("lines", JSON.stringify(lines));
    const file = fd.get("statement");
    if (file instanceof File && file.name) body.set("statement", file);
    const res = await api.post("/api/twint/payouts", body);
    flash(res.message);
    form.reset();
    refresh(data);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{t("TWINT-Auszahlungen")}</h1>
        <div class="actions"><a class="btn" href="/twint">{t("TWINT-Codes")}</a></div>
      </div>
      <div class="grid two">
        <section class="card">
          <h2>{t("Auszahlung buchen")}</h2>
          <p class="muted small">{t("TWINT zahlt wöchentlich (oder täglich) einen Betrag aus, die Gebühren schon abgezogen. Trage aus der Abrechnung im TWINT-Portal pro Code den Bruttobetrag und die Gebühr ein: Zäme bucht den Ertrag auf das Konto und Projekt des Codes, die Gebühr als Aufwand und den Rest auf das Durchlaufkonto TWINT. Den Betrag auf dem Bankkonto bucht danach der Bankimport auf dasselbe Durchlaufkonto.")}</p>
          <Show when={can("finance.write")} fallback={<p class="muted">{t("Buchen kann Kassier/in.")}</p>}>
            <Show when={data().codes.length} fallback={<p class="muted">{t("Zuerst einen TWINT-Code erfassen.")}</p>}>
              <form id="payout" class="form-grid" onSubmit={book}>
                <label class="field"><span>{t("Datum der Abrechnung")}</span><input type="date" name="date" max={today()} defaultValue={today()} required /></label>
                <label class="field"><span>{t("Referenz (optional)")}</span><input name="reference" maxlength={100} placeholder={t("z.B. Abrechnung KW 47")} /></label>
                <table class="list wide">
                  <thead><tr><th>{t("Code")}</th><th class="r">{t("Brutto")}</th><th class="r">{t("Gebühr")}</th></tr></thead>
                  <tbody>
                    <For each={data().codes}>{(c) => (
                      <tr><td>{c.label}</td>
                        <td class="r"><input name={`gross_${c.key}`} inputmode="decimal" placeholder="0.00" aria-label={t("Brutto %(name)s", { name: c.label })} /></td>
                        <td class="r"><input name={`fee_${c.key}`} inputmode="decimal" placeholder="0.00" aria-label={t("Gebühr %(name)s", { name: c.label })} /></td></tr>
                    )}</For>
                  </tbody>
                </table>
                <label class="field wide"><span>{t("Abrechnung von TWINT als Beleg (PDF, CSV, XLSX)")}</span>
                  <input type="file" name="statement" accept=".pdf,.csv,.xlsx,.xml,.png,.jpg,.jpeg" /></label>
                <div class="actions wide"><button class="btn primary" disabled={busy()}>{t("Buchen")}</button></div>
              </form>
            </Show>
          </Show>
        </section>
        <section class="card">
          <h2>{t("Gebucht")}</h2>
          <dl class="kv">
            <dt>{t("Brutto")}</dt><dd class="num">{money(data().total_gross)}</dd>
            <dt>{t("Gebühren")}</dt><dd class="num">{money(data().total_fee)}</dd>
            <dt>{t("Noch nicht auf der Bank")}</dt><dd class="num">{money(data().clearing_balance)}
              <Show when={data().clearing_account}> <a class="small" href={`/finance/journal${query({ account: data().clearing_account ?? "" })}`}>{t("Konto")}</a></Show></dd>
          </dl>
          <div class="scroll-x"><table class="list">
            <thead><tr><th>{t("Datum")}</th><th>{t("Code")}</th><th class="r">{t("Brutto")}</th><th class="r">{t("Gebühr")}</th><th>{t("Buchung")}</th></tr></thead>
            <tbody>
              <For each={data().rows} fallback={<tr><td colspan={5} class="muted">{t("Noch keine Auszahlungen gebucht.")}</td></tr>}>
                {(r) => (
                  <tr class={{ reversed: !!r.reversed_by }}>
                    <td>{date(r.date)}</td>
                    <td>{r.name}<Show when={r.reference}><div class="small muted">{r.reference}</div></Show></td>
                    <td class="r num">{money(r.gross)}</td>
                    <td class="r num">{money(r.fee)}</td>
                    <td><a class="mono" href={`/finance/txn/${r.txn_id}`}>{r.txn_id}</a><Show when={r.reversed_by}> <span class="badge">{t("storniert")}</span></Show></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table></div>
        </section>
      </div>
    </>
  );
}
