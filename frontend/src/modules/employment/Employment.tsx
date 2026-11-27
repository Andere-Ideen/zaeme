import { createSignal, For, refresh, Show } from "solid-js";
import { useNavigate, useParams } from "@solidjs/router";
import { api, url } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { StatusBadge, useAction, useSubmit } from "../../components/ui";
import { employmentBody } from "./employment";
import { EmploymentFields, Warnings } from "./Employments";

/** /employment/:id: the record, the hours and events, the request for contributions, the payslips. */
export default function Employment() {
  const params = useParams<{ id: string }>();
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/employment/{employment_id}", { employment_id: params.id }));
  const e = () => data().employment;
  useTitle(() => `${data().person.name} · ${e().function}`);
  const [pay, setPay] = createSignal<string | null>(null);
  const write = () => can("employment.write");
  const [save, saving] = useSubmit(async (form) => {
    const res = await api.put("/api/employment/{employment_id}", employmentBody(new FormData(form)), { employment_id: e().id });
    flash(res.message);
    if (res.inform) flash(t("Funktion, Lohn, Pensum oder Dauer haben sich geändert: gib der Person die neuen Angaben schriftlich (Art. 330b OR) und trage das Datum ein."), "warn");
    refresh(data);
  });
  const [addEntry, adding] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/employment/{employment_id}/entries",
      { date: String(fd.get("date") ?? ""), units: String(fd.get("units") ?? ""), text: String(fd.get("text") ?? "") }, { employment_id: e().id });
    flash(res.message);
    form.reset();
    refresh(data);
  });
  const [removeEntry, removing] = useAction(async (entry: string) => {
    flash((await api.del("/api/employment/{employment_id}/entries/{year}/{entry_id}",
      { employment_id: e().id, year: String(data().entries_year), entry_id: entry })).message);
    refresh(data);
  }, () => t("Eintrag entfernen?"));
  const [request, requesting] = useSubmit(async (form) => {
    const res = await api.post("/api/employment/{employment_id}/contributions-request",
      { on: String(new FormData(form).get("on") ?? "") }, { employment_id: e().id });
    flash(res.message);
    refresh(data);
  });
  const [runOne, running] = useSubmit(async (form) => {
    const res = await api.post("/api/employment/runs", { period: String(new FormData(form).get("period") ?? ""), date: "", employments: [e().id] });
    const first = res.drafts[0];
    if (first) navigate(`/employment/drafts/${first.id}`);
    else flash(res.skipped[0]?.reason ?? res.message, "warn");
  });
  return (
    <>
      <div class="pagehead">
        <h1>{data().person.name} <span class="muted mono">{e().id}</span></h1>
        <div class="actions"><a class="btn" href="/employment">{t("← Anstellungen")}</a></div>
      </div>
      <Warnings warnings={data().warnings} />
      <div class="grid two">
        <section class="card">
          <h2>{e().function}</h2>
          <form id="employment" class="form-grid" onSubmit={save}>
            <EmploymentFields pay={pay() ?? e().pay_type} onPay={setPay} projects={data().projects} payTypes={data().pay_types}
              value={e() as unknown as Record<string, string | boolean | null>} />
            <Show when={write()}>
              <div class="actions wide"><button class="btn primary" disabled={saving()}>{t("Speichern")}</button></div>
            </Show>
          </form>
          <dl class="kv">
            <dt>{t("Geburtsdatum")}</dt><dd>{date(data().person.birthdate) || t("fehlt")}</dd>
            <Show when={data().reference_age}><dt>{t("Referenzalter (65)")}</dt><dd>{date(data().reference_age)}</dd></Show>
            <Show when={data().expected_yearly}><dt>{t("Erwarteter Jahreslohn")}</dt><dd>{money(data().expected_yearly)}</dd></Show>
            <dt>{t("Adresse")}</dt><dd>{[data().person.street, data().person.house_no].filter(Boolean).join(" ")}, {data().person.postcode} {data().person.city}</dd>
          </dl>
          <p class="muted small">{data().person.member ? t("Name, Adresse und Geburtsdatum stehen in den Mitgliederdaten.") : t("Externe Person ohne Login: Lohnabrechnungen gibt es auf Papier oder als PDF.")}</p>
        </section>
        <div>
          <section class="card">
            <h2>{t("Lohnabrechnungen")}</h2>
            <table class="list">
              <tbody>
                <For each={data().drafts}>
                  {(d) => <tr><td><a href={`/employment/drafts/${d.id}`}>{t("Entwurf")}</a></td><td>{date(d.period_from)}–{date(d.period_to)}</td>
                    <td class="r num">{money(d.payout)}</td><td><StatusBadge status="entwurf" label={t("Entwurf")} /></td></tr>}
                </For>
                <For each={data().payslips} fallback={<Show when={!data().drafts.length}><tr><td class="muted">{t("Noch keine Lohnabrechnungen.")}</td></tr></Show>}>
                  {(p) => <tr><td class="mono"><a href={`/employment/payslips/${p.number}`}>{p.number}</a></td><td>{date(p.period_from)}–{date(p.period_to)}</td>
                    <td class="r num">{money(p.payout)}</td><td><StatusBadge status={p.status} label={p.status_label} /></td></tr>}
                </For>
              </tbody>
            </table>
            <Show when={write()}>
              <form class="form-grid" onSubmit={runOne}>
                <label class="field"><span>{t("Monat")}</span><input type="month" name="period" defaultValue={today().slice(0, 7)} required /></label>
                <div class="actions"><button class="btn" disabled={running()}>{t("Lohnabrechnung erstellen")}</button></div>
              </form>
            </Show>
            <For each={[...new Set(data().payslips.map((p) => p.date.slice(0, 4)))]}>
              {(y) => <a class="btn small" href={url("/api/employment/{employment_id}/certificate/{year}/pdf", { employment_id: e().id, year: y })}
                target="_blank" rel="noopener">{t("Lohnausweis %(year)s (Angaben)", { year: y })}</a>}
            </For>
          </section>
          <Show when={e().pay_type === "hourly" || e().pay_type === "per_event"}>
            <section class="card">
              <h2>{e().pay_type === "hourly" ? t("Stunden %(year)s", { year: data().entries_year }) : t("Einsätze %(year)s", { year: data().entries_year })}</h2>
              <table class="list">
                <tbody>
                  <For each={data().entries} fallback={<tr><td class="muted">{t("Noch nichts erfasst.")}</td></tr>}>
                    {(x) => <tr><td>{date(x.date)}</td><td class="num">{x.units}</td><td>{x.text}</td>
                      <td class="r"><Show when={write()}><button type="button" class="btn small" disabled={removing()} onClick={() => removeEntry(x.id)}>✕</button></Show></td></tr>}
                  </For>
                </tbody>
              </table>
              <Show when={write()}>
                <form id="entry" class="form-grid" onSubmit={addEntry}>
                  <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={today()} required /></label>
                  <label class="field"><span>{e().pay_type === "hourly" ? t("Stunden") : t("Einsätze")}</span><input name="units" inputmode="decimal" defaultValue="1" required /></label>
                  <label class="field wide"><span>{t("Text")}</span><input name="text" maxlength={200} placeholder={t("z.B. Probe")} /></label>
                  <div class="actions wide"><button class="btn" disabled={adding()}>{t("Erfassen")}</button></div>
                </form>
              </Show>
            </section>
          </Show>
          <section class="card">
            <h2>{t("Beiträge auf geringfügigem Lohn")}</h2>
            <Show when={e().contributions_requested_on} fallback={
              <>
                <p class="small">{t("Bis CHF 2'500 im Jahr zahlt ein Verein ausserhalb der Kulturliste keine Beiträge, ausser die Person verlangt sie. Das genügt formlos; ab dem Datum werden Beiträge abgerechnet (nicht rückwirkend).")}</p>
                <Show when={write()}>
                  <form id="request" class="form-grid" onSubmit={request} data-confirm={t("Die Person verlangt Beiträge? Das lässt sich nicht rückgängig machen.")}>
                    <label class="field"><span>{t("Verlangt am")}</span><input type="date" name="on" defaultValue={today()} required /></label>
                    <div class="actions"><button class="btn" disabled={requesting()}>{t("Vermerken")}</button></div>
                  </form>
                </Show>
              </>
            }>
              <p>{t("Die Person hat am %(date)s Beiträge verlangt.", { date: date(e().contributions_requested_on) })}</p>
            </Show>
          </section>
        </div>
      </div>
    </>
  );
}
