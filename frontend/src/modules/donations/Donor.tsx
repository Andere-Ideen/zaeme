import { For, refresh, Show } from "solid-js";
import { useNavigate, useParams } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money } from "../../format";
import { t } from "../../i18n";
import { can, session } from "../../session";
import { useTitle } from "../../title";
import { useAction, useSubmit } from "../../components/ui";
import { donorBody, needsReceipt, receiptLabel, receiptUrl, yearRows, type Donor as DonorRecord } from "./donations";
import { ReceiptTable } from "./Donations";

/** The name and address fields of an external donor (new or existing). */
export function DonorFields(props: { donor?: DonorRecord; readonly?: boolean }) {
  const d = () => props.donor;
  const ro = () => !!props.readonly;
  return (
    <>
      <label class="field wide"><span>{t("Organisation (Firma, Stiftung …)")}</span>
        <input name="organisation" maxlength={200} defaultValue={d()?.organisation ?? ""} readonly={ro()} /></label>
      <label class="field"><span>{t("Vorname")}</span><input name="first_name" maxlength={200} defaultValue={d()?.first_name ?? ""} readonly={ro()} /></label>
      <label class="field"><span>{t("Nachname")}</span><input name="last_name" maxlength={200} defaultValue={d()?.last_name ?? ""} readonly={ro()} /></label>
      <label class="field"><span>{t("Strasse")}</span><input name="street" maxlength={200} defaultValue={d()?.street ?? ""} readonly={ro()} /></label>
      <label class="field"><span>{t("Nr.")}</span><input name="house_no" maxlength={200} defaultValue={d()?.house_no ?? ""} readonly={ro()} /></label>
      <label class="field"><span>{t("PLZ")}</span><input name="postcode" maxlength={200} defaultValue={d()?.postcode ?? ""} readonly={ro()} /></label>
      <label class="field"><span>{t("Ort")}</span><input name="city" maxlength={200} defaultValue={d()?.city ?? ""} readonly={ro()} /></label>
      <label class="field"><span>{t("Land")}</span><input name="country" maxlength={2} defaultValue={d()?.country || "CH"} readonly={ro()} /></label>
      <label class="field"><span>{t("E-Mail")}</span><input type="email" name="email" maxlength={200} defaultValue={d()?.email ?? ""} readonly={ro()} /></label>
      <label class="field"><span>{t("Sprache für Briefe und E-Mails")}</span>
        <select name="language" disabled={ro()}>
          <option value="">{t("wie der Verein")}</option>
          <For each={Object.entries(session()?.languages ?? {})}>
            {([code, name]) => <option value={code} defaultSelected={d()?.language === code}>{name}</option>}
          </For>
        </select></label>
      <label class="field wide"><span>{t("Notiz")}</span><textarea name="note" rows={2} maxlength={2000} defaultValue={d()?.note ?? ""} readonly={ro()} /></label>
      <p class="muted small wide">{t("Für eine Organisation genügt ihr Name; für eine Person braucht es den Nachnamen.")}</p>
    </>
  );
}

/** /donations/donors/:id: a donor (member or external) with donations per year and the receipts. */
export default function Donor() {
  const params = useParams<{ id: string }>();
  const navigate = useNavigate();
  const id = () => params.id;
  const data = useData(() => api.get("/api/donations/donors/{donor_id}", { donor_id: id() }));
  const d = () => data().donor;
  useTitle(() => d().name);
  const editable = () => !data().member && can("finance.write");
  const [save, saving] = useSubmit(async (form) => {
    const res = await api.put("/api/donations/donors/{donor_id}", donorBody(formData(form)), { donor_id: id() });
    flash(res.message);
    refresh(data);
  });
  const [remove, removing] = useSubmit(async () => {
    const res = await api.del("/api/donations/donors/{donor_id}", { donor_id: id() });
    flash(res.message, "ok", "/donations/donors");   // shown on the page we go to
    navigate("/donations/donors");
  });
  const [issue, issuing] = useAction(async (year: number) => {
    const res = await api.post("/api/donations/receipts", { year, donors: [id()] });
    flash(res.message);
    refresh(data);
  });
  // a year whose donations were all reversed: issuing it again withdraws the receipt
  const [withdraw, withdrawing] = useAction(async (year: number) => {
    const res = await api.post("/api/donations/receipts", { year, donors: [id()] });
    flash(res.message);
    refresh(data);
  }, (year: number) => t("Die Bestätigung %(year)s widerrufen? Das ausgestellte PDF bleibt archiviert.", { year }));
  return (
    <>
      <div class="pagehead">
        <h1>{d().name} <span class="muted mono">{d().id}</span>
          <Show when={data().supporter}>{(s) => <> <span class="badge supporter" title={t("bis %(date)s", { date: date(s().until) })}>{s().label}</span></>}</Show></h1>
        <div class="actions">
          <Show when={can("finance.write")}><a class="btn primary" href={`/donations?donor=${encodeURIComponent(d().id)}`}>{t("Spende buchen")}</a></Show>
          <a class="btn" href={data().member ? "/donations" : "/donations/donors"}>{data().member ? t("← Spenden") : t("← Spender/innen")}</a>
        </div>
      </div>
      <div class="grid two">
        <div>
          <section class="card flush">
            <table class="list">
              <thead><tr><th>{t("Jahr")}</th><th class="r">{t("Spenden")}</th><th class="r">{t("Total")}</th><th /></tr></thead>
              <tbody>
                <For each={yearRows(data().years, data().receipts)} fallback={<tr><td colspan={4} class="muted">{t("Noch keine Spenden.")}</td></tr>}>
                  {(row) => (
                    <Show when={row.totals} fallback={
                      <Show when={row.voidable}>
                        {(r) => (
                          <tr class="voidable">
                            <td>{r().year}</td>
                            <td class="r num">0</td>
                            <td class="r num">{money("0.00")}</td>
                            <td class="r">
                              <span class="badge warn">{t("alle storniert")}</span>{" "}
                              <a class="btn small" href={receiptUrl(d().id, r().year, r().number)} target="_blank" rel="noopener">{receiptLabel(r().number)}</a>
                              <Show when={can("finance.write")}>
                                {" "}<button type="button" class="btn small" disabled={withdrawing()} onClick={() => withdraw(r().year)}>
                                  {t("Widerrufen")}</button>
                              </Show></td>
                          </tr>
                        )}
                      </Show>
                    }>
                      {(y) => (
                        <tr>
                          <td>{y().year}</td>
                          <td class="r num">{y().count}</td>
                          <td class="r num">{money(y().total)}</td>
                          <td class="r">
                            <Show when={y().outdated}><span class="badge warn">{t("veraltet")}</span> </Show>
                            <a class="btn small" href={receiptUrl(d().id, y().year)} target="_blank" rel="noopener">{receiptLabel(y().receipt)}</a>
                            <Show when={can("finance.write") && needsReceipt(y())}>
                              {" "}<button type="button" class="btn small" disabled={issuing()} onClick={() => issue(y().year)}>
                                {y().receipt ? t("Neu ausstellen") : t("Ausstellen")}</button>
                            </Show></td>
                        </tr>
                      )}
                    </Show>
                  )}
                </For>
              </tbody>
            </table>
          </section>
          <Show when={data().receipts.length}>
            <section class="card flush">
              <h2 class="pad">{t("Ausgestellte Bestätigungen")}</h2>
              <ReceiptTable rows={data().receipts} />
            </section>
          </Show>
          <section class="card flush">
            <h2 class="pad">{t("Alle Spenden")}</h2>
            <table class="list">
              <thead><tr><th>{t("Datum")}</th><th>{t("Text")}</th><th class="r">{t("Betrag")}</th><th>{t("Beleg")}</th></tr></thead>
              <tbody>
                <For each={data().donations} fallback={<tr><td colspan={4} class="muted">{t("Noch keine Spenden.")}</td></tr>}>
                  {(x) => (
                    <tr class={{ muted: !!x.reversed_by }}>
                      <td>{date(x.date)}</td>
                      <td>{x.text}<Show when={x.reversed_by}> <span class="badge">{t("storniert")}</span></Show></td>
                      <td class="r num">{money(x.amount)}</td>
                      <td class="mono"><a href={`/finance/txn/${x.id}`}>{x.id}</a></td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
          </section>
        </div>
        <div>
          <section class="card">
            <h2>{data().member ? t("Mitglied") : t("Spender/in")}</h2>
            <Show when={!data().member} fallback={
              <>
                <p>{[d().street, d().house_no].filter(Boolean).join(" ")}<br />{[d().postcode, d().city].filter(Boolean).join(" ")}</p>
                <p><a href={`/members/${encodeURIComponent(d().id)}`}>{t("Adresse auf der Seite des Mitglieds ändern")}</a></p>
              </>
            }>
              <form class="form-grid" onSubmit={save}>
                <DonorFields donor={d()} readonly={!editable()} />
                <Show when={editable()}><div class="actions wide"><button class="btn primary" disabled={saving()}>{t("Speichern")}</button></div></Show>
              </form>
            </Show>
          </section>
          <Show when={!data().member}>
            <section class="card">
              <h2>{t("Daten löschen")}</h2>
              <Show when={data().deletable} fallback={
                <p class="small">{t("Die Angaben bleiben bis zum Ende der Aufbewahrungsfrist nach der letzten Spende (%(date)s); die Buchungen bleiben 10 Jahre.", { date: date(data().delete_after) })}</p>}>
                <p class="small">{t("Keine Spende innerhalb der Aufbewahrungsfrist: Name und Adresse können gelöscht werden. Die Buchungen bleiben mit dem Namen in der Buchhaltung.")}</p>
                <Show when={can("finance.write")}>
                  <form onSubmit={remove} data-confirm={t("Angaben zu %(name)s endgültig löschen?", { name: d().name })}>
                    <button class="btn danger-outline" disabled={removing()}>{t("Angaben löschen")}</button>
                  </form>
                </Show>
              </Show>
            </section>
            <section class="card">
              <h2>{t("Änderungsprotokoll")}</h2>
              <ul class="plain small history">
                <For each={data().history}>
                  {(c) => <li><span class="mono">{String(c.date).slice(0, 16).replace("T", " ")}</span> {c.subject} <span class="muted">– {c.author}</span></li>}
                </For>
              </ul>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
