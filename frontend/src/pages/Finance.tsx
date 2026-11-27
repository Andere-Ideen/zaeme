import { For, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, query } from "../api";
import { useData } from "../data";
import { date, money } from "../format";
import { t, tHtml } from "../i18n";
import { can, has } from "../session";
import { useTitle } from "../title";
import { Amount, FyPicker, groupByRoot } from "../components/ui";

export const rootLabel = (root: string) =>
  ({ Assets: t("Aktiven"), Liabilities: t("Fremdkapital"), Equity: t("Eigenkapital"), Income: t("Ertrag"), Expenses: t("Aufwand") })[root] ?? root;

const CREDIT_SIDE = ["Liabilities", "Equity", "Income"];

export default function Finance() {
  useTitle(() => t("Buchhaltung"));
  const [search] = useSearchParams<{ fy: string }>();
  const data = useData(() => api.get("/api/finance", { fy: search.fy }));
  return (
    <>
      <div class="pagehead">
        <h1>{t("Buchhaltung")}</h1>
        <div class="actions">
          <FyPicker fys={data().fys} fy={data().fy} />
          <Show when={has("budget")}><a class="btn" href={`/finance/budget${query({ fy: data().fy })}`}>{t("Budget")}</a></Show>
          <Show when={has("expenses")}><a class="btn" href="/finance/expenses">{t("Spesen")}</a></Show>
          <Show when={has("donations")}><a class="btn" href="/donations">{t("Spenden")}</a></Show>
          <Show when={can("finance.write")}>
            <a class="btn primary" href="/finance/book?kind=income">{t("+ Einnahme")}</a>
            <a class="btn primary" href="/finance/book?kind=expense">{t("+ Ausgabe")}</a>
            <a class="btn" href="/finance/book?kind=transfer">{t("Umbuchung")}</a>
            <Show when={has("bank")}><a class="btn" href="/finance/bank">{t("Bankdatei importieren")}</a></Show>
          </Show>
        </div>
      </div>
      <Show when={data().errors.length}><div class="flash error">beancount: {data().errors.join(" · ")}</div></Show>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Konto")}</th><th class="r">{t("Saldo / Umsatz %(year)s", { year: data().fy })}</th></tr></thead>
            <For each={groupByRoot(data().rows, (r) => r.account.root)}>
              {(g) => (
                <tbody>
                  <tr class="group"><td colspan={2}>{rootLabel(g.root)}</td></tr>
                  <For each={g.rows}>
                    {(r) => (
                      <tr><td><a href={`/finance/journal${query({ account: r.account.name, fy: data().fy })}`}>{r.account.display}</a></td>
                        <td class="r"><Amount value={CREDIT_SIDE.includes(r.account.root) ? -Number(r.balance) : r.balance} /></td></tr>
                    )}
                  </For>
                </tbody>
              )}
            </For>
          </table>
        </section>
        <div>
          <section class="card">
            <h2>{t("Letzte Buchungen")}</h2>
            <table class="tight">
              <tbody>
                <For each={data().recent} fallback={<tr><td class="muted">{t("Noch keine Buchungen in %(year)s.", { year: data().fy })}</td></tr>}>
                  {(tx) => (
                    <tr><td class="mono"><a href={`/finance/txn/${tx.id}`}>{tx.id}</a></td><td>{date(tx.date)}</td>
                      <td>{tx.narration}</td><td class="r num">{money(tx.amount)}</td></tr>
                  )}
                </For>
              </tbody>
            </table>
            <div class="actions">
              <a class="btn" href={`/finance/journal${query({ fy: data().fy })}`}>{t("Journal")}</a>
              <a class="btn" href="/finance/accounts">{t("Kontenplan")}</a>
              <a class="btn" href={`/finance/projects${query({ fy: data().fy })}`}>{t("Projekte")}</a>
              <Show when={can("finance.write")}><a class="btn" href="/finance/close">{t("Jahresabschluss")}</a></Show>
            </div>
          </section>
          <section class="card muted small">
            <h2>{t("So funktioniert's")}</h2>
            <p innerHTML={tHtml("<strong>Einnahme</strong> und <strong>Ausgabe</strong> reichen für die meisten Vereine (einfache Buchhaltung nach Art. 957 Abs. 2 OR). Im Hintergrund wird alles doppelt gebucht (beancount), daher entstehen Bilanz und Erfolgsrechnung automatisch. Buchungen werden nie gelöscht, sondern storniert.")} />
          </section>
        </div>
      </div>
    </>
  );
}
