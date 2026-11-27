import { For, refresh, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { AccountSelect, useAction, useSubmit } from "../../components/ui";
import { EmploymentTabs } from "./Employments";

/** /employment/settings: the module's settings and the rates of a year with their sources. */
export default function Settings() {
  useTitle(() => t("Einstellungen Löhne"));
  const [search, setSearch] = useSearchParams<{ year: string }>();
  const year = () => search.year || String(new Date().getFullYear());
  const data = useData(() => api.get("/api/employment/settings"));
  const rates = useData(() => api.get("/api/employment/rates/{year}", { year: year() }));
  const s = () => data().settings;
  const write = () => can("employment.write");
  const [save, saving] = useSubmit(async (form) => {
    const f = formData(form);
    const res = await api.put("/api/employment/settings", {
      procedure: f.procedure ?? "ordinary", employer_kind: f.employer_kind ?? "other", compensation_office: f.compensation_office ?? "",
      office_member_number: f.office_member_number ?? "", canton: f.canton ?? "", family_fund: f.family_fund ?? "",
      accident_insurer: f.accident_insurer ?? "", pension_fund: f.pension_fund ?? "", signer: f.signer ?? "",
      expense_regulation: f.expense_regulation ?? "", wage_account: f.wage_account ?? "", nbu_employer: "nbu_employer" in f,
    });
    flash(res.message);
    refresh(data);
  });
  const [saveRates, savingRates] = useSubmit(async (form) => {
    await api.put("/api/employment/rates/{year}", { values: formData(form) }, { year: year() });
    flash(t("Sätze %(year)s gespeichert.", { year: year() }));
    refresh(rates);
  });
  const [restore, restoring] = useAction(async () => {
    await api.post("/api/employment/rates/{year}/defaults", {}, { year: year() });
    flash(t("Standardwerte wiederhergestellt; die Sätze der Kasse und des Versicherers bleiben."));
    refresh(rates);
  }, () => t("Die mitgelieferten Standardwerte wiederherstellen?"));
  return (
    <>
      <h1>{t("Einstellungen Löhne")}</h1>
      <EmploymentTabs on="settings" />
      <div class="grid two">
        <section class="card">
          <h2>{t("Verein als Arbeitgeber")}</h2>
          <form id="emp-settings" class="form-grid" onSubmit={save}>
            <label class="field wide"><span>{t("Art des Vereins")}</span>
              <select name="employer_kind">
                <For each={Object.entries(data().employer_kinds)}>{([k, l]) => <option value={k} defaultSelected={s().employer_kind === k}>{l}</option>}</For>
              </select></label>
            <p class="muted small wide">{t("Kultur: Chöre, Orchester, Theater, Tanz, Museen und weitere nach Art. 34d Abs. 2 AHVV zahlen Beiträge ab dem ersten Franken. Sport: Sportler/innen und Trainer/innen bis zur Grenze können ausserhalb der UVG sein.")}</p>
            <label class="field wide"><span>{t("Abrechnungsverfahren")}</span>
              <select name="procedure">
                <For each={Object.entries(data().procedures)}>{([k, l]) => <option value={k} defaultSelected={s().procedure === k}>{l}</option>}</For>
              </select></label>
            <label class="field"><span>{t("Ausgleichskasse")}</span><input name="compensation_office" maxlength={200} defaultValue={s().compensation_office} /></label>
            <label class="field"><span>{t("Abrechnungsnummer bei der Kasse")}</span><input name="office_member_number" maxlength={60} defaultValue={s().office_member_number} /></label>
            <label class="field"><span>{t("Kanton (z.B. BE)")}</span><input name="canton" maxlength={2} defaultValue={s().canton} /></label>
            <label class="field"><span>{t("Familienausgleichskasse")}</span><input name="family_fund" maxlength={200} defaultValue={s().family_fund} /></label>
            <label class="field"><span>{t("Unfallversicherer und Police")}</span><input name="accident_insurer" maxlength={200} defaultValue={s().accident_insurer} /></label>
            <label class="field"><span>{t("Pensionskasse (leer: niemand im BVG)")}</span><input name="pension_fund" maxlength={200} defaultValue={s().pension_fund} /></label>
            <label class="field"><span>{t("Unterschrift Lohnausweis (Feld I)")}</span><input name="signer" maxlength={200} defaultValue={s().signer} /></label>
            <label class="field"><span>{t("Spesenreglement (Feld 15)")}</span><input name="expense_regulation" maxlength={200} defaultValue={s().expense_regulation} /></label>
            <label class="field wide"><span>{t("Lohnkonto")}</span>
              <AccountSelect name="wage_account" accounts={data().expense_accounts} selected={s().wage_account || data().wage_account} required={false} /></label>
            <p class="muted small wide">{t("Damit das Lohnkonto zur Lohnmeldung passt, gehören Entschädigungen, die kein Lohn sind (Spesenanteil von Sitzungsgeldern, Ehrenamtspauschalen bis CHF 500), auf ein anderes Konto.")}</p>
            <label class="check wide"><input type="checkbox" name="nbu_employer" defaultChecked={s().nbu_employer} /> {t("Der Verein bezahlt die NBU-Prämie")}</label>
            <Show when={write()}><div class="actions wide"><button class="btn primary" disabled={saving()}>{t("Speichern")}</button></div></Show>
          </form>
          <p class="muted small">{t("Wer «Daten & Backup» darf (Administrator/in, Kassier/in), lädt das ganze Datenverzeichnis herunter, Lohndaten inklusive.")}</p>
        </section>
        <section class="card">
          <div class="pagehead">
            <h2>{t("Sätze und Grenzen %(year)s", { year: rates().year })}</h2>
            <span class="actions">
              <select aria-label={t("Jahr")} onChange={(e) => setSearch({ year: e.currentTarget.value })}>
                <For each={[0, 1, 2].map((d) => new Date().getFullYear() + 1 - d)}>{(y) => <option value={y} selected={String(y) === year()}>{y}</option>}</For>
              </select>
            </span>
          </div>
          <Show when={rates().copied}><div class="flash warn">{t("Für dieses Jahr gibt es keine mitgelieferten Sätze: es gelten die des Vorjahres. Prüfe die Werte mit den neuen Merkblättern.")}</div></Show>
          <Show when={!rates().stored}><p class="muted small">{t("Noch nicht gespeichert: das geschieht mit der ersten gebuchten Lohnabrechnung des Jahres oder hier.")}</p></Show>
          <form id="rates" onSubmit={saveRates}>
            <table class="list">
              <tbody>
                <For each={rates().values}>
                  {(r) => (
                    <tr class={{ own: r.own }}>
                      <td>{r.label}<div class="muted small">{r.source}</div></td>
                      <td class="r"><input name={r.key} inputmode="decimal" size={8} defaultValue={r.value} readonly={!write()} aria-label={r.label} />
                        {" "}{r.unit === "pct" ? "%" : "CHF"}</td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
            <Show when={write()}>
              <div class="actions">
                <button class="btn primary" disabled={savingRates()}>{t("Sätze speichern")}</button>
                <button type="button" class="btn" disabled={restoring()} onClick={() => restore()}>{t("Standard wiederherstellen")}</button>
              </div>
            </Show>
          </form>
          <p class="muted small">{t("FAK, Verwaltungskosten, BU und NBU setzen die Kasse und der Versicherer fest; sie stehen auf deren Rechnung oder Police. Eine gebuchte Abrechnung behält die Sätze, mit denen sie gerechnet wurde.")}</p>
        </section>
      </div>
    </>
  );
}
