import { For, refresh, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, url } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { t } from "../../i18n";
import { can, has } from "../../session";
import { useTitle } from "../../title";
import { AccountSelect, StatusBadge, useSubmit } from "../../components/ui";
import { byStatus, download, moneyFor, STATUS_ORDER } from "./claims";

/** All expense claims (board, auditors); the treasurer pays the approved ones with a pain.001 file. */
export default function Claims() {
  useTitle(() => t("Alle Spesen"));
  const [search] = useSearchParams<{ status: string }>();
  const data = useData(() => api.get("/api/expenses"));
  const status = () => search.status ?? "eingereicht";
  const shown = () => byStatus(data().claims, status() === "all" ? "" : status());
  const payable = () => data().claims.filter((c) => c.status === "genehmigt");
  const debtorIban = () => data().debtor_accounts[0]?.iban ?? "";

  const [makeFile, making] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const day = String(fd.get("date") ?? "");
    await download(url("/api/expenses/pain001", { iban: String(fd.get("iban") ?? ""), date: day }), `spesen-${day || today()}.xml`);
    flash(t("Zahlungsdatei erstellt. Lade sie im E-Banking hoch und buche die Auszahlungen, sobald die Bank sie ausgeführt hat."));
  });
  const [pay, paying] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const ids = fd.getAll("ids").map(String);
    const res = await api.post("/api/expenses/pay", { ids, money: String(fd.get("money") ?? ""), date: String(fd.get("date") ?? "") });
    flash(res.message);
    refresh(data);
  });
  const count = (s: string) => data().claims.filter((c) => c.status === s).length;
  return (
    <>
      <div class="pagehead">
        <h1>{t("Alle Spesen")}</h1>
        <nav class="tabs inline">
          <For each={STATUS_ORDER}>
            {(s) => <a href={`/finance/expenses?status=${encodeURIComponent(s)}`} class={{ on: status() === s }}>
              {data().statuses[s] ?? s} <span class="muted">({count(s)})</span></a>}
          </For>
          <a href="/finance/expenses?status=all" class={{ on: status() === "all" }}>{t("Alle")}</a>
        </nav>
        <div class="actions"><a class="btn" href="/expenses">{t("Spesen einreichen")}</a></div>
      </div>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Nr.")}</th><th>{t("Datum")}</th><th>{t("Mitglied")}</th><th>{t("Text")}</th><th class="r">{t("Betrag")}</th><th>{t("Status")}</th></tr></thead>
            <tbody>
              <For each={shown()} fallback={<tr><td colspan={6} class="muted">{t("Keine Spesen.")}</td></tr>}>
                {(c) => (
                  <tr>
                    <td class="mono"><a href={`/finance/expenses/${c.id}`}>{c.id}</a></td>
                    <td>{date(c.date)}</td>
                    <td>{c.member_name}<Show when={c.external}> <span class="muted small">({t("extern")})</span></Show></td>
                    <td><Show when={c.kind === "work"}><span class="badge">{c.kind_label}</span> </Show>{c.text}</td>
                    <td class="r num">{money(c.amount)}</td>
                    <td><StatusBadge status={c.status} label={c.status_label} />
                      <Show when={c.self_approved}> <span class="badge self-approved" title={t("Genehmigt vom Mitglied, dem die Spesen zustehen")}>{t("selbst genehmigt")}</span></Show>
                      <Show when={c.self_paid}> <span class="badge self-paid" title={t("Ausbezahlt vom Mitglied, dem die Spesen zustehen")}>{t("selbst ausbezahlt")}</span></Show></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <Show when={can("finance.write")}>
          <section class="card">
            <h2>{t("Auszahlen")}</h2>
            <Show when={payable().length} fallback={<p class="muted">{t("Keine genehmigten Spesen offen.")}</p>}>
              <p>{t("%(n)s genehmigte Spesen über %(total)s warten auf die Auszahlung.", { n: data().payable_count, total: money(data().payable_sum) })}</p>
              <Show when={data().payable_without_iban.length}>
                <div class="flash warn">{t("Ohne IBAN, nicht in der Zahlungsdatei: %(ids)s. Die IBAN steht beim Mitglied.", { ids: data().payable_without_iban.join(", ") })}</div>
              </Show>
              <h3>{t("1. Zahlungsdatei fürs E-Banking")}</h3>
              <Show when={data().pain001_problem}><div class="flash warn">{data().pain001_problem}</div></Show>
              <form id="pain001" class="form-grid" onSubmit={makeFile}>
                <label class="field"><span>{t("Belastung von IBAN")}</span>
                  <input name="iban" list="debtor-ibans" required defaultValue={debtorIban()} />
                  <datalist id="debtor-ibans"><For each={data().debtor_accounts}>{(d) => <option value={d.iban} />}</For></datalist></label>
                <label class="field"><span>{t("Ausführungsdatum")}</span><input type="date" name="date" min={today()} defaultValue={today()} required /></label>
                <div class="actions wide"><button class="btn primary" disabled={making() || !!data().pain001_problem}>{t("Zahlungsdatei (pain.001) herunterladen")}</button></div>
              </form>
              <p class="muted small">{t("Die Datei enthält alle genehmigten, nicht bezahlten Spesen mit IBAN. Zäme zahlt nichts selbst: du gibst die Zahlungen im E-Banking frei.")}</p>
              <h3>{t("2. Auszahlungen buchen")}</h3>
              <form id="pay" class="form-grid" onSubmit={pay} data-confirm={t("Auszahlungen jetzt buchen?")}>
                <fieldset class="wide roles"><legend>{t("Bezahlte Spesen")}</legend>
                  <For each={payable()}>
                    {(c) => <label class="check"><input type="checkbox" name="ids" value={c.id} defaultChecked /> {c.id} · {c.member_name} · {money(c.amount)}</label>}
                  </For>
                </fieldset>
                <label class="field"><span>{t("Bezahlt von")}</span>
                  <AccountSelect name="money" accounts={data().money_accounts} selected={moneyFor(debtorIban(), data().debtor_accounts, data().money_accounts)} /></label>
                <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={today()} required /></label>
                <div class="actions wide"><button class="btn primary" disabled={paying()}>{t("Als bezahlt buchen")}</button></div>
              </form>
              <Show when={has("bank")}>
                <p class="muted small">{t("Oder importiere den Kontoauszug unter «Bankdatei importieren»: Zäme erkennt die Auszahlungen an der Spesennummer oder an Betrag und IBAN und bucht sie.")}</p>
              </Show>
            </Show>
          </section>
        </Show>
      </div>
    </>
  );
}
