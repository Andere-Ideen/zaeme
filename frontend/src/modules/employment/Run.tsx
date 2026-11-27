import { For, refresh, Show } from "solid-js";
import { api, url } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { t } from "../../i18n";
import { can, has } from "../../session";
import { useTitle } from "../../title";
import { AccountSelect, StatusBadge, useSubmit } from "../../components/ui";
import { download, moneyFor } from "../expenses/claims";
import { thisMonth, warningClass } from "./employment";
import { EmploymentTabs } from "./Employments";

/** /employment/run: drafts for a month, book them, the payment file and the payouts. */
export default function Run() {
  useTitle(() => t("Lohnlauf und Auszahlung"));
  const drafts = useData(() => api.get("/api/employment/drafts"));
  const slips = useData(() => api.get("/api/employment/payslips"));
  const write = () => can("employment.write");
  const payable = () => slips().payslips.filter((p) => p.status === "gebucht" && Number(p.payout) > 0);
  const debtorIban = () => slips().debtor_accounts[0]?.iban ?? "";
  const [run, running] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/employment/runs", { period: String(fd.get("period") ?? ""), date: String(fd.get("date") ?? "") });
    flash(res.message);
    for (const s of res.skipped) flash(`${s.name}: ${s.reason}`, "warn");
    refresh(drafts);
  });
  const [book, booking] = useSubmit(async (form) => {
    const ids = new FormData(form).getAll("ids").map(String);
    flash((await api.post("/api/employment/drafts/book", { ids })).message);
    refresh(drafts);
    refresh(slips);
  });
  const [makeFile, making] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const day = String(fd.get("date") ?? "");
    await download(url("/api/employment/payouts", { iban: String(fd.get("iban") ?? ""), date: day }), `loehne-${day || today()}.xml`);
    flash(t("Zahlungsdatei erstellt. Lade sie im E-Banking hoch; die Auszahlungen bucht der Bankimport oder du hier."));
  });
  const [pay, paying] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/employment/payslips/pay",
      { numbers: fd.getAll("numbers").map(String), money: String(fd.get("money") ?? ""), date: String(fd.get("date") ?? "") });
    flash(res.message);
    refresh(slips);
  });
  const [social, paidSocial] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/employment/social-payments", { target: String(fd.get("target") ?? ""), amount: String(fd.get("amount") ?? ""),
      date: String(fd.get("date") ?? ""), money: String(fd.get("money") ?? ""), text: String(fd.get("text") ?? "") });
    flash(res.message);
    form.reset();
  });
  return (
    <>
      <h1>{t("Lohnlauf und Auszahlung")}</h1>
      <EmploymentTabs on="run" />
      <div class="grid two">
        <div>
          <Show when={write()}>
            <section class="card">
              <h2>{t("1. Lohnabrechnungen für einen Monat")}</h2>
              <form id="run" class="form-grid" onSubmit={run}>
                <label class="field"><span>{t("Monat")}</span><input type="month" name="period" defaultValue={thisMonth()} required /></label>
                <label class="field"><span>{t("Auszahlung am (leer: Monatsende)")}</span><input type="date" name="date" /></label>
                <div class="actions wide"><button class="btn primary" disabled={running()}>{t("Entwürfe erstellen")}</button></div>
              </form>
              <p class="muted small">{t("Für jede laufende Anstellung: der Monatslohn, die erfassten Stunden oder Einsätze, eine Jahrespauschale im Dezember. Entwürfe lassen sich vor dem Buchen ändern.")}</p>
            </section>
          </Show>
          <section class="card">
            <h2>{t("2. Entwürfe prüfen und buchen")}</h2>
            <form id="book" onSubmit={book} data-confirm={t("Die gewählten Lohnabrechnungen buchen? Danach lassen sie sich nur noch mit einer Korrektur ändern.")}>
              <table class="list">
                <thead><tr><th /><th>{t("Person")}</th><th>{t("Zeitraum")}</th><th class="r">{t("Brutto")}</th><th class="r">{t("Auszahlung")}</th></tr></thead>
                <tbody>
                  <For each={drafts().drafts} fallback={<tr><td colspan={5} class="muted">{t("Keine Entwürfe.")}</td></tr>}>
                    {(d) => (
                      <>
                        <tr>
                          <td><Show when={write()}><input type="checkbox" name="ids" value={d.id} defaultChecked={!d.blocked} disabled={d.blocked}
                            aria-label={t("buchen")} /></Show></td>
                          <td><a href={`/employment/drafts/${d.id}`}>{d.person_name}</a></td>
                          <td>{date(d.period_from)}–{date(d.period_to)}</td>
                          <td class="r num">{money(d.gross)}</td><td class="r num">{money(d.payout)}</td>
                        </tr>
                        <Show when={d.warnings.some((w) => w.level !== "info")}>
                          <tr><td /><td colspan={4}><For each={d.warnings.filter((w) => w.level !== "info")}>
                            {(w) => <div class={`${warningClass(w)} small`}>{w.text}</div>}</For></td></tr>
                        </Show>
                      </>
                    )}
                  </For>
                </tbody>
              </table>
              <Show when={write() && drafts().drafts.length}>
                <div class="actions"><button class="btn primary" disabled={booking()}>{t("Gewählte buchen")}</button></div>
              </Show>
            </form>
          </section>
        </div>
        <div>
          <section class="card">
            <h2>{t("3. Auszahlen")}</h2>
            <Show when={payable().length} fallback={<p class="muted">{t("Keine gebuchten Löhne offen.")}</p>}>
              <p>{t("%(n)s Löhne über %(total)s warten auf die Auszahlung.", { n: slips().payable_count, total: money(slips().payable_sum) })}</p>
              <Show when={slips().payable_without_iban.length}>
                <div class="flash warn">{t("Ohne IBAN, nicht in der Zahlungsdatei: %(ids)s.", { ids: slips().payable_without_iban.join(", ") })}</div>
              </Show>
              <Show when={write()}>
                <Show when={slips().pain001_problem}><div class="flash warn">{slips().pain001_problem}</div></Show>
                <form id="payouts" class="form-grid" onSubmit={makeFile}>
                  <label class="field"><span>{t("Belastung von IBAN")}</span>
                    <input name="iban" list="debtor-ibans" required defaultValue={debtorIban()} />
                    <datalist id="debtor-ibans"><For each={slips().debtor_accounts}>{(d) => <option value={d.iban} />}</For></datalist></label>
                  <label class="field"><span>{t("Ausführungsdatum")}</span><input type="date" name="date" min={today()} defaultValue={today()} required /></label>
                  <div class="actions wide"><button class="btn primary" disabled={making() || !!slips().pain001_problem}>{t("Zahlungsdatei (pain.001) herunterladen")}</button></div>
                </form>
                <form id="pay" class="form-grid" onSubmit={pay} data-confirm={t("Auszahlungen jetzt buchen?")}>
                  <fieldset class="wide roles"><legend>{t("Ausbezahlte Löhne")}</legend>
                    <For each={payable()}>{(p) => <label class="check"><input type="checkbox" name="numbers" value={p.number} defaultChecked /> {p.number} · {p.person_name} · {money(p.payout)}</label>}</For>
                  </fieldset>
                  <label class="field"><span>{t("Bezahlt von")}</span>
                    <AccountSelect name="money" accounts={slips().money_accounts} selected={moneyFor(debtorIban(), slips().debtor_accounts, slips().money_accounts)} /></label>
                  <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={today()} required /></label>
                  <div class="actions wide"><button class="btn" disabled={paying()}>{t("Als bezahlt buchen")}</button></div>
                </form>
                <Show when={has("bank")}>
                  <p class="muted small">{t("Oder importiere den Kontoauszug: Zäme erkennt die Auszahlungen an der Nummer der Lohnabrechnung oder an Betrag und IBAN.")}</p>
                </Show>
              </Show>
            </Show>
          </section>
          <Show when={write()}>
            <section class="card">
              <h2>{t("Rechnung der Ausgleichskasse oder Versicherung bezahlt")}</h2>
              <form id="social" class="form-grid" onSubmit={social}>
                <label class="field"><span>{t("Wofür")}</span>
                  <select name="target">
                    <option value="ahv">{t("Ausgleichskasse (AHV/IV/EO, ALV, FAK)")}</option>
                    <option value="uvg">{t("Unfallversicherung")}</option>
                    <option value="bvg">{t("Pensionskasse")}</option>
                    <option value="withholding">{t("Quellensteuer")}</option>
                  </select></label>
                <label class="field"><span>{t("Betrag")}</span><input name="amount" inputmode="decimal" required /></label>
                <label class="field"><span>{t("Bezahlt von")}</span><AccountSelect name="money" accounts={slips().money_accounts} /></label>
                <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={today()} required /></label>
                <label class="field wide"><span>{t("Text")}</span><input name="text" maxlength={200} placeholder={t("z.B. Akontorechnung 1. Quartal")} /></label>
                <div class="actions wide"><button class="btn" disabled={paidSocial()}>{t("Zahlung buchen")}</button></div>
              </form>
            </section>
          </Show>
          <section class="card flush">
            <table class="list">
              <thead><tr><th>{t("Nr.")}</th><th>{t("Person")}</th><th>{t("Datum")}</th><th class="r">{t("Auszahlung")}</th><th>{t("Status")}</th></tr></thead>
              <tbody>
                <For each={slips().payslips.slice(0, 30)} fallback={<tr><td colspan={5} class="muted">{t("Noch keine Lohnabrechnungen.")}</td></tr>}>
                  {(p) => <tr><td class="mono"><a href={`/employment/payslips/${p.number}`}>{p.number}</a></td><td>{p.person_name}</td>
                    <td>{date(p.date)}</td><td class="r num">{money(p.payout)}</td><td><StatusBadge status={p.status} label={p.status_label} /></td></tr>}
                </For>
              </tbody>
            </table>
          </section>
        </div>
      </div>
    </>
  );
}
