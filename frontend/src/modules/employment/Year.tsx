import { For, refresh, Show } from "solid-js";
import { useNavigate, useParams } from "@solidjs/router";
import { api, url, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { useAction, useSubmit } from "../../components/ui";
import { EmploymentTabs } from "./Employments";

function Rows(props: { rows: Model<"YearRow">[]; total?: Model<"YearRow"> }) {
  return (
    <table class="list">
      <thead><tr><th>{t("Name")}</th><th>{t("AHV-Nr.")}</th><th>{t("Zeitraum")}</th><th class="r">{t("Brutto")}</th>
        <th class="r">{t("AHV-Lohn")}</th><th class="r">{t("ALV-Lohn")}</th><th class="r">{t("UVG-Lohn")}</th>
        <th class="r">{t("Abzüge")}</th><th class="r">{t("Verein")}</th></tr></thead>
      <tbody>
        <For each={props.rows} fallback={<tr><td colspan={9} class="muted">{t("Keine Löhne in diesem Jahr.")}</td></tr>}>
          {(r) => (
            <tr><td>{r.name}<Show when={r.small}> <span class="badge">{t("geringfügig")}</span></Show></td><td class="mono">{r.ahv_number || "–"}</td>
              <td>{date(r.period_from)}–{date(r.period_to)}</td><td class="r num">{money(r.gross)}</td><td class="r num">{money(r.ahv_wage)}</td>
              <td class="r num">{money(r.alv_wage)}</td><td class="r num">{money(r.uvg_wage)}</td><td class="r num">{money(r.employee)}</td>
              <td class="r num">{money(r.employer)}</td></tr>
          )}
        </For>
        <Show when={props.total}>
          {(tot) => <tr class="total"><th colspan={3}>{t("Total")}</th><th class="r num">{money(tot().gross)}</th><th class="r num">{money(tot().ahv_wage)}</th>
            <th class="r num">{money(tot().alv_wage)}</th><th class="r num">{money(tot().uvg_wage)}</th><th class="r num">{money(tot().employee)}</th>
            <th class="r num">{money(tot().employer)}</th></tr>}
        </Show>
      </tbody>
    </table>
  );
}

/** /employment/year/:year: the year's summary, the AHV wage declaration and the Lohnausweis figures. */
export default function Year() {
  const params = useParams<{ year: string }>();
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/employment/year/{year}", { year: params.year }));
  useTitle(() => t("Löhne %(year)s", { year: data().year }));
  const [submitted, submitting] = useAction(async () => {
    flash((await api.post("/api/employment/year/{year}/declaration", {}, { year: String(data().year) })).message);
    refresh(data);
  }, () => t("Die Lohnmeldung %(year)s als eingereicht vermerken?", { year: data().year }));
  const [pick] = useSubmit(async (form) => navigate(`/employment/year/${new FormData(form).get("year")}`));
  return (
    <>
      <div class="pagehead">
        <h1>{t("Löhne %(year)s", { year: data().year })}</h1>
        <form class="actions" onSubmit={pick}>
          <select name="year" aria-label={t("Jahr")} onChange={(e) => e.currentTarget.form?.requestSubmit()}>
            <For each={data().years}>{(y) => <option value={y} selected={y === data().year}>{y}</option>}</For>
          </select>
        </form>
      </div>
      <EmploymentTabs on="year" />
      <section class="card flush"><Rows rows={data().people} total={data().total} /></section>
      <div class="grid two">
        <section class="card">
          <h2>{t("Lohnmeldung an die Ausgleichskasse")}</h2>
          <p class="small">{t("Fällig bis 30. Januar. Die meisten Kassen wollen die Zahlen in ihrem Portal oder auf ihrem Formular; hier sind sie in dieser Reihenfolge: AHV-Nummer, Name, Geburtsdatum, Zeitraum, AHV-Lohn, ALV-Lohn.")}</p>
          <Show when={data().office}><p class="muted small">{data().office}</p></Show>
          <div class="actions">
            <a class="btn" href={url("/api/employment/year/{year}/declaration/pdf", { year: String(data().year) })} target="_blank" rel="noopener">{t("PDF")}</a>
            <a class="btn" href={url("/api/employment/year/{year}/declaration/csv", { year: String(data().year) })} download>{t("CSV")}</a>
            <Show when={can("employment.write")}>
              <button type="button" class="btn" disabled={submitting()} onClick={() => submitted()}>{t("Als eingereicht vermerken")}</button>
            </Show>
          </div>
          <Show when={data().declaration_submitted}>
            <p class="muted small">{t("Eingereicht vermerkt am %(date)s.", { date: date(data().declaration_submitted?.slice(0, 10)) })}</p>
          </Show>
          <Show when={data().small.length}>
            <h3>{t("Geringfügige Löhne ohne Beiträge")}</h3>
            <ul class="plain"><For each={data().small}>{(r) => <li>{r.name}: {money(r.gross)}</li>}</For></ul>
            <p class="muted small">{t("Nicht in der Lohnmeldung; frag die Ausgleichskasse, ob sie sie trotzdem aufgeführt haben will.")}</p>
          </Show>
        </section>
        <section class="card">
          <h2>{t("Lohnausweise")}</h2>
          <p class="small">{t("Jede angestellte Person bekommt einen Lohnausweis (Formular 11). Zäme gibt die Angaben in der Reihenfolge der Felder; übertrage sie auf das offizielle Formular oder in den ausfüllbaren Lohnausweis der ESTV.")}</p>
          <ul class="plain">
            <For each={data().certificates} fallback={<li class="muted">{t("Keine Löhne in diesem Jahr.")}</li>}>
              {(c) => <li><a href={url("/api/employment/{employment_id}/certificate/{year}/pdf", { employment_id: c.employment, year: String(data().year) })}
                target="_blank" rel="noopener">{c.person_name}</a> <span class="muted small">{c.function}</span></li>}
            </For>
          </ul>
        </section>
      </div>
    </>
  );
}
