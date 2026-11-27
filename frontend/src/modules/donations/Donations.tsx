import { createSignal, For, refresh, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, formData, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { AccountSelect, useAction, useSubmit } from "../../components/ui";
import { type ReceiptRow, batchUrl, donorGroups, donorHref, minimumValue, needsReceipt, openReceipts, receiptLabel, receiptState, receiptUrl } from "./donations";

/** /donations: donations of a year per donor and one by one; booking a donation, issuing and printing the receipts. */
export default function Donations() {
  useTitle(() => t("Spenden"));
  const [search, setSearch] = useSearchParams<{ year: string; donor: string }>();
  const data = useData(() => api.get("/api/donations", { year: search.year }));
  const groups = () => donorGroups(data().choices);
  const people = () => can("members.read");
  const [book, booking] = useSubmit(async (form) => {
    const f = formData(form);
    const res = await api.post("/api/donations", { donor: f.donor, date: f.date, amount: f.amount, money: f.money,
      account: f.account, text: f.text, project: f.project ?? "" });
    flash(res.message);
    form.querySelectorAll<HTMLInputElement>("input[name=amount], input[name=text]").forEach((el) => (el.value = ""));
    refresh(data);
  });
  // the receipts just issued: a link, not window.open() after the request (browsers block that popup)
  const [issued, setIssued] = createSignal("");
  const issue = async (body: Model<"ReceiptsIn">) => {
    const res = await api.post("/api/donations/receipts", body);
    flash(res.message);
    setIssued(res.batch ? batchUrl(body.year, res.batch) : "");
    refresh(data);
  };
  const [issueAll, issuingAll] = useSubmit(async (form) => {
    const f = formData(form);
    await issue({ year: data().year, minimum: minimumValue(f.minimum), date: f.date });
  });
  const [issueOne, issuingOne] = useAction((donor: string) => issue({ year: data().year, donors: [donor] }));
  const open = () => openReceipts(data().rows, data().receipts);
  const write = () => can("finance.write");
  return (
    <>
      <div class="pagehead">
        <h1>{t("Spenden %(year)s", { year: data().year })}</h1>
        <div class="actions">
          <span class="fy-picker">
            <label>{t("Jahr")}
              <select onChange={(e) => setSearch({ year: e.currentTarget.value })}>
                <For each={data().years}>{(y) => <option value={y} selected={y === data().year}>{y}</option>}</For>
              </select></label>
          </span>
          <Show when={people()}><a class="btn" href="/donations/donors">{t("Spender/innen")}</a></Show>
          <a class="btn" href="/donations/supporters">{t("Unterstützer/innen")}</a>
          <a class="btn" href="/finance">{t("← Buchhaltung")}</a>
        </div>
      </div>
      <div class="grid two">
        <div>
          <section class="card flush">
            <table class="list">
              <thead><tr><th>{t("Spender/in")}</th><th class="r">{t("Spenden")}</th><th class="r">{t("Total")}</th><th /></tr></thead>
              <tbody>
                <For each={data().rows} fallback={<tr><td colspan={4} class="muted">{t("Keine Spenden in diesem Jahr.")}</td></tr>}>
                  {(r) => (
                    <tr>
                      <td><Show when={people()} fallback={r.name}><a href={donorHref(r.donor)}>{r.name}</a></Show>
                        <Show when={r.member}> <span class="badge">{t("Mitglied")}</span></Show></td>
                      <td class="r num">{r.count}</td>
                      <td class="r num">{money(r.total)}</td>
                      <td class="r">
                        <Show when={r.outdated}><span class="badge warn">{t("veraltet")}</span> </Show>
                        <a class="btn small" href={receiptUrl(r.donor, data().year)} target="_blank" rel="noopener">{receiptLabel(r.receipt)}</a>
                        <Show when={write() && needsReceipt(r)}>
                          {" "}<button type="button" class="btn small" disabled={issuingOne()} onClick={() => issueOne(r.donor)}>
                            {r.receipt ? t("Neu ausstellen") : t("Ausstellen")}</button>
                        </Show></td>
                    </tr>
                  )}
                </For>
              </tbody>
              <Show when={data().rows.length}>
                <tfoot><tr><th>{t("Total")}</th><th class="r num">{data().donations.length}</th><th class="r num">{money(data().total)}</th><th /></tr></tfoot>
              </Show>
            </table>
          </section>
          <section class="card flush">
            <h2 class="pad">{t("Alle Spenden %(year)s", { year: data().year })}</h2>
            <table class="list">
              <thead><tr><th>{t("Datum")}</th><th>{t("Spender/in")}</th><th>{t("Text")}</th><th class="r">{t("Betrag")}</th><th>{t("Beleg")}</th></tr></thead>
              <tbody>
                <For each={data().donations} fallback={<tr><td colspan={5} class="muted">{t("Keine Spenden in diesem Jahr.")}</td></tr>}>
                  {(x) => (
                    <tr>
                      <td>{date(x.date)}</td>
                      <td>{x.name}</td>
                      <td>{x.text}<Show when={x.project_label}> <span class="badge">{x.project_label}</span></Show></td>
                      <td class="r num">{money(x.amount)}</td>
                      <td class="mono"><a href={`/finance/txn/${x.id}`}>{x.id}</a></td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
            <p class="muted small pad">{t("Eine falsche Spende stornierst du beim Beleg; sie zählt dann nicht mehr.")}</p>
          </section>
          <Show when={data().receipts.length}>
            <section class="card flush">
              <h2 class="pad">{t("Ausgestellte Bestätigungen %(year)s", { year: data().year })}</h2>
              <ReceiptTable rows={data().receipts} names />
            </section>
          </Show>
        </div>
        <div>
          <Show when={can("finance.write")}>
            <section class="card">
              <h2>{t("Spende buchen")}</h2>
              <form class="form-grid" onSubmit={book}>
                <label class="field wide"><span>{t("Spender/in")}</span>
                  <select name="donor" required>
                    <option value="">{t("– bitte wählen –")}</option>
                    <optgroup label={t("Externe Spender/innen")}>
                      <For each={groups().external}>{(p) => <option value={p.id} defaultSelected={p.id === search.donor}>{p.name}</option>}</For>
                    </optgroup>
                    <optgroup label={t("Mitglieder")}>
                      <For each={groups().members}>{(p) => <option value={p.id} defaultSelected={p.id === search.donor}>{p.name} ({p.id})</option>}</For>
                    </optgroup>
                  </select></label>
                <p class="muted small wide"><a href="/donations/donors">{t("Neue externe Spenderin oder neuen Spender erfassen")}</a></p>
                <label class="field"><span>{t("Datum")}</span><input type="date" name="date" max={today()} defaultValue={today()} required /></label>
                <label class="field"><span>{t("Betrag")}</span><input name="amount" inputmode="decimal" required placeholder="0.00" /></label>
                <label class="field"><span>{t("Eingang auf")}</span><AccountSelect name="money" accounts={data().money_accounts} /></label>
                <label class="field"><span>{t("Ertragskonto")}</span>
                  <AccountSelect name="account" accounts={data().income_accounts} selected={data().income_account} /></label>
                <label class="field wide"><span>{t("Text")}</span><input name="text" maxlength={200} placeholder={t("Spende")} /></label>
                <Show when={data().projects.length}>
                  <label class="field wide"><span>{t("Projekt")}</span>
                    <select name="project"><option value="">{t("kein Projekt")}</option>
                      <For each={data().projects}>{(p) => <option value={p.key}>{p.label}</option>}</For></select></label>
                </Show>
                <div class="actions wide"><button class="btn primary" disabled={booking()}>{t("Spende buchen")}</button></div>
              </form>
            </section>
          </Show>
          <section class="card">
            <h2>{t("Spendenbestätigungen %(year)s", { year: data().year })}</h2>
            <Show when={!data().exemption}>
              <div class="flash warn">{t("In den Einstellungen fehlt der Text zur Steuerbefreiung. Ohne ihn sind die Bestätigungen nur ein Dank, keine Grundlage für den Steuerabzug.")}
                <Show when={can("settings.manage")}> <a href="/admin/settings">{t("Zu den Einstellungen")}</a></Show></div>
            </Show>
            <Show when={issued()}>
              <div class="flash" role="status">
                <a class="btn primary" href={issued()} target="_blank" rel="noopener">{t("Neu ausgestellte Bestätigungen öffnen (PDF)")}</a>
              </div>
            </Show>
            <Show when={write()}>
              <form class="form-grid" onSubmit={issueAll}>
                <label class="field"><span>{t("Mindestbetrag pro Jahr")}</span><input name="minimum" inputmode="decimal" placeholder="0.00" /></label>
                <label class="field"><span>{t("Datum der Bestätigung")}</span><input type="date" name="date" max={today()} defaultValue={today()} /></label>
                <div class="actions wide"><button class="btn primary" disabled={issuingAll() || !open()}>
                  {t("Bestätigungen ausstellen (%(n)s)", { n: open() })}</button></div>
              </form>
            </Show>
            <Show when={data().receipts.some((r) => !r.replaced_by && !r.voided)}>
              <p><a class="btn" href={batchUrl(data().year)} target="_blank" rel="noopener">{t("Alle ausgestellten Bestätigungen drucken (PDF)")}</a></p>
            </Show>
            <p class="muted small">{t("Ausgestellt wird eine Bestätigung für jede Spenderin und jeden Spender ohne Bestätigung oder mit einer veralteten. Sie wird als Beleg archiviert und bleibt, wie sie ist. Nach einem Storno oder einer weiteren Spende ist sie veraltet: neu ausgestellt bekommt sie eine neue Nummer und ersetzt die alte.")} {t("Sind alle Spenden eines Jahres storniert, wird die Bestätigung widerrufen, sobald die Bestätigungen wieder ausgestellt werden; das archivierte PDF bleibt.")}</p>
            <p class="muted small">{t("Eine Seite pro Spender/in mit allen Spenden des Jahres, sortiert nach Postleitzahl. Mitglieder finden ihre Bestätigung auch unter «Meine Daten».")}</p>
          </section>
        </div>
      </div>
    </>
  );
}

/** Issued receipts with their state and a link to each PDF (also the replaced ones). */
export function ReceiptTable(props: { rows: ReceiptRow[]; names?: boolean }) {
  return (
    <table class="list">
      <thead><tr><th>{t("Nr.")}</th><Show when={props.names}><th>{t("Spender/in")}</th></Show><th>{t("Datum")}</th>
        <th class="r">{t("Total")}</th><th>{t("Status")}</th></tr></thead>
      <tbody>
        <For each={props.rows}>
          {(r) => (
            <tr class={{ muted: !!r.replaced_by || r.voided }}>
              <td class="mono"><a href={receiptUrl(r.donor, r.year, r.number)} target="_blank" rel="noopener">{r.number}</a></td>
              <Show when={props.names}><td>{r.name}</td></Show>
              <td>{date(r.date)}</td>
              <td class="r num">{money(r.total)}</td>
              <td><span class={{ badge: true, warn: r.outdated }}>{receiptState(r)}</span></td>
            </tr>
          )}
        </For>
      </tbody>
    </table>
  );
}
