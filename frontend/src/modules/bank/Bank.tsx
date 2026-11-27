import { For, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, query, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { Amount, StatusBadge, useAction, useSubmit } from "../../components/ui";

/** /finance/bank: upload a camt file. */
export function BankUpload() {
  useTitle(() => t("Bankdatei importieren"));
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/bank/imports"));
  const [upload, uploading] = useSubmit(async (form) => {
    const res = await api.post("/api/bank/imports", new FormData(form));
    navigate(`/finance/bank/${res.token}`);
  });
  return (
    <>
      <BankHead />
      <div class="grid two">
        <section class="card">
          <h2>{t("Datei hochladen")}</h2>
          <p class="muted small">{t("Lade im E-Banking den Kontoauszug (camt.053) oder die Gutschriftsanzeige (camt.054) als XML-Datei herunter und lade sie hier hoch. Zahlungen von Rechnungen werden an der QR- oder RF-Referenz erkannt. Vor dem Buchen siehst du jede Zeile.")}</p>
          <form onSubmit={upload}>
            <label class="field"><span>{t("camt-Datei (.xml)")}</span><input type="file" name="file" accept=".xml,application/xml,text/xml" required /></label>
            <button class="btn primary" disabled={uploading()}>{t("Datei prüfen")}</button>
          </form>
        </section>
        <section class="card">
          <h2>{t("Zuletzt importiert")}</h2>
          <ul class="plain small">
            <For each={data().imported} fallback={<li class="muted">{t("Noch keine Bankimporte.")}</li>}>
              {(tx) => (
                <li><a href={`/finance/txn/${tx.id}`} class="mono">{tx.id}</a> {date(tx.date)} · {tx.narration} · <span class="num">{money(tx.amount)}</span></li>
              )}
            </For>
          </ul>
        </section>
      </div>
    </>
  );
}

function BankHead() {
  return (
    <div class="pagehead">
      <h1>{t("Bankdatei importieren")}</h1>
      <div class="actions"><a class="btn" href="/finance">{t("Zurück zur Buchhaltung")}</a></div>
    </div>
  );
}

/** /finance/bank/:token: check the proposals, then book the chosen lines. */
export function BankPreview(props: { params: { token?: string } }) {
  useTitle(() => t("Bankdatei importieren"));
  const navigate = useNavigate();
  const token = () => props.params.token ?? "";
  const d = useData(() => api.get("/api/bank/imports/{token}", { token: token() }));
  const bookable = (l: Model<"PreviewLine">) => l.action === "payment" || l.action === "claim" || l.action === "booking";
  const [cancel, cancelling] = useAction(async () => {
    await api.del("/api/bank/imports/{token}", { token: token() });
    navigate("/finance/bank");
  });
  const [book, booking] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const lines = d().lines.filter(bookable).map((l) => ({
      index: l.index, take: fd.get(`take_${l.index}`) === "on",
      account: String(fd.get(`acc_${l.index}`) ?? ""), text: String(fd.get(`text_${l.index}`) ?? ""),
      project: String(fd.get(`proj_${l.index}`) ?? ""),
    }));
    const res = await api.post("/api/bank/imports/{token}", {
      money: String(fd.get("money") ?? ""), remember: fd.get("remember") === "on", lines,
    }, { token: token() });
    const target = "/finance/journal";
    flash(res.message, "ok", target);
    navigate(target + query({ account: res.account, fy: res.fy }));
  });
  return (
    <>
      <BankHead />
      <form class="bank-import" onSubmit={book} data-confirm={t("Ausgewählte Zeilen jetzt buchen?")}>
        <section class="card">
          <dl class="kv">
            <dt>{t("Datei")}</dt><dd>{d().meta.filename || "–"} <span class="muted">({d().kind})</span></dd>
            <dt>{t("Konto (IBAN)")}</dt><dd class="mono">{d().iban || "–"}</dd>
            <Show when={d().period[0]}><dt>{t("Zeitraum")}</dt><dd>{date(d().period[0])} – {date(d().period[1])}</dd></Show>
            <dt>{t("Zeilen")}</dt>
            <dd>{t("%(p)s Rechnungszahlungen · %(c)s Spesenauszahlungen · %(b)s andere Buchungen · %(d)s bereits importiert · %(x)s nicht buchbar",
              { p: d().counts.payment, c: d().counts.claim ?? 0, b: d().counts.booking, d: d().counts.duplicate, x: d().counts.blocked })}</dd>
          </dl>
          <div class="form-grid">
            <label class="field"><span>{t("Bankkonto in der Buchhaltung")}</span>
              <select name="money" required>
                {/* always in the markup: added later (in a <Show>), it would not become the default choice; defaultSelected, so a
                    re-render (busy state after a failed booking) keeps the treasurer's choice */}
                <option value="" defaultSelected={!d().money_selected} hidden={!!d().money_selected}>{t("– bitte wählen –")}</option>
                <For each={d().money}>{(a) => <option value={a.name} defaultSelected={a.name === d().money_selected}>{a.display}</option>}</For>
              </select>
            </label>
            <Show when={d().iban && !d().remembered}>
              <label class="check"><input type="checkbox" name="remember" defaultChecked /> {t("Zuordnung für %(iban)s merken", { iban: d().iban })}</label>
            </Show>
          </div>
          <Show when={!d().money_selected}><div class="flash warn">{t("Diese IBAN ist noch keinem Konto zugeordnet. Bitte das Bankkonto wählen.")}</div></Show>
        </section>

        <section class="card flush">
          <table class="list bank-lines">
            <thead><tr><th /><th>{t("Datum")}</th><th>{t("Von / an")}</th><th>{t("Text / Referenz")}</th><th class="r">{t("Betrag")}</th><th>{t("Vorschlag")}</th></tr></thead>
            <tbody>
              <For each={d().lines}>
                {(l) => {
                  const credit = Number(l.amount) > 0;
                  return (
                    <tr class={[`b-${l.action}`, { "b-review": l.needs_review }]}>
                      <td>
                        <Show when={bookable(l)}>
                          <input type="checkbox" name={`take_${l.index}`} aria-label={t("Zeile %(n)s buchen", { n: l.index + 1 })} defaultChecked={l.checked} />
                        </Show>
                      </td>
                      <td>{date(l.booked)}</td>
                      <td>{l.counterparty || "–"}</td>
                      <td class="small">{l.text}<Show when={l.reference}><br /><span class="mono muted">{l.reference}</span></Show></td>
                      <td class="r"><Amount value={l.amount} /></td>
                      <td class="small">
                        <Show when={l.action === "payment" && l.invoice}>
                          {(inv) => <>
                            {t("Zahlung")} <a class="mono" href={`/invoices/${inv().number}`}>{inv().number}</a>{" "}
                            {inv().member_name || inv().member_id} <StatusBadge status={inv().status} label={inv().status_label} />
                            <br /><span class="muted">{t("erkannt an: %(how)s", { how: l.how })}</span>
                          </>}
                        </Show>
                        <Show when={l.action === "claim" && l.claim}>
                          {(cl) => <>
                            <Show when={cl().module === "employment"} fallback={<>{t("Auszahlung Spesen")} <a class="mono" href={`/finance/expenses/${cl().id}`}>{cl().id}</a></>}>
                              {t("Auszahlung Lohn")}{" "}
                              <Show when={can("employment.read")} fallback={<span class="mono">{cl().id}</span>}>
                                <a class="mono" href={`/employment/payslips/${cl().id}`}>{cl().id}</a>
                              </Show>
                            </Show>{" "}{cl().member_name}
                            <br /><span class="muted">{t("erkannt an: %(how)s", { how: l.how })}</span>
                          </>}
                        </Show>
                        <Show when={l.action === "booking"}>
                          <select name={`acc_${l.index}`} aria-label={t("Gegenkonto")}>
                            <option value="">{t("– Gegenkonto wählen –")}</option>
                            <optgroup label={credit ? t("Ertrag") : t("Aufwand")}>
                              <For each={credit ? d().accounts.income : d().accounts.expenses}>{(a) => <option value={a.name}>{a.display}</option>}</For>
                            </optgroup>
                            <optgroup label={credit ? t("Aufwand") : t("Ertrag")}>
                              <For each={credit ? d().accounts.expenses : d().accounts.income}>{(a) => <option value={a.name}>{a.display}</option>}</For>
                            </optgroup>
                            <optgroup label={t("Bilanz")}>
                              <For each={d().accounts.others}>{(a) => <option value={a.name} defaultSelected={a.name === l.account}>{a.display}</option>}</For>
                            </optgroup>
                          </select>
                          <input name={`text_${l.index}`} defaultValue={l.text || l.counterparty} aria-label={t("Buchungstext")} maxlength={200} />
                          <Show when={d().projects.length}>
                            <select name={`proj_${l.index}`} aria-label={t("Projekt")}>
                              <option value="">{t("kein Projekt")}</option>
                              <For each={d().projects}>{(p) => <option value={p.key}>{p.label}</option>}</For>
                            </select>
                          </Show>
                        </Show>
                        <Show when={l.action === "duplicate"}><span class="muted">{t("übersprungen")}</span></Show>
                        <For each={l.notes}>{(n) => <div class="note">{n}</div>}</For>
                      </td>
                    </tr>
                  );
                }}
              </For>
            </tbody>
          </table>
        </section>
        <div class="actions">
          <button class="btn primary" disabled={booking() || cancelling()}>{t("Ausgewählte Zeilen buchen")}</button>
          <button class="btn" type="button" disabled={booking() || cancelling()} onClick={cancel}>{t("Abbrechen")}</button>
        </div>
      </form>
    </>
  );
}
