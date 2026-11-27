import { For, Show } from "solid-js";
import { api, url } from "../../api";
import { useData } from "../../data";
import { date, money } from "../../format";
import { t } from "../../i18n";
import { can, has } from "../../session";
import { StatusBadge } from "../../components/ui";
import { warningClass } from "./employment";

/** Meine Daten: the employee's own payslips and Lohnausweis figures (only when there are some). */
export function MyPayslips() {
  // never breaks the page: no employment, no section
  const data = useData(() => (has("employment") ? api.get("/api/employment/mine") : Promise.reject())
    .catch(() => ({ employments: [], payslips: [] })));
  return (
    <Show when={data().payslips.length || data().employments.length}>
      <section class="card" id="my-payslips">
        <h2>{t("Lohnabrechnungen")}</h2>
        <table>
          <tbody>
            <For each={data().payslips} fallback={<tr><td class="muted">{t("Noch keine Lohnabrechnungen.")}</td></tr>}>
              {(p) => (
                <tr><td>{date(p.date)}</td><td>{p.function}</td><td class="r num">{money(p.payout)}</td>
                  <td><StatusBadge status={p.status} label={p.status_label} /></td>
                  <td class="r"><a class="btn small" href={url("/api/employment/payslips/{number}/pdf", { number: p.number })} target="_blank" rel="noopener">{t("PDF")}</a></td></tr>
              )}
            </For>
          </tbody>
        </table>
        <For each={data().employments.filter((e) => e.certificate_years.length)}>
          {(e) => (
            <p class="small">{t("Lohnausweis (Angaben)")}{" "}
              <For each={e.certificate_years}>
                {(y) => <a class="btn small" href={url("/api/employment/{employment_id}/certificate/{year}/pdf", { employment_id: e.id, year: String(y) })}
                  target="_blank" rel="noopener">{y}</a>}
              </For></p>
          )}
        </For>
        <p class="muted small">{t("Fragen zu deinem Lohn beantwortet der Kassier oder die Kassierin.")}</p>
      </section>
    </Show>
  );
}

/** Dashboard: the warnings and open work for employment.read, the newest payslip for the employee. */
export function EmploymentCard() {
  const data = useData(() => (has("employment") ? api.get("/api/employment/dashboard") : Promise.reject())
    .catch(() => ({ warnings: [], drafts: 0, payable: 0, newest: null })));
  const board = () => can("employment.read") && (data().warnings.length || data().drafts || data().payable);
  return (
    <>
      <Show when={board()}>
        <section class="card" id="employment-card">
          <h2>{t("Löhne")}</h2>
          <For each={data().warnings.filter((w) => w.level !== "info").slice(0, 3)}>{(w) => <div class={`${warningClass(w)} small`}>{w.text}</div>}</For>
          <p><Show when={data().drafts}>{t("%(n)s Entwürfe", { n: data().drafts })} · </Show>{t("%(n)s Löhne nicht ausbezahlt", { n: data().payable })}</p>
          <a class="btn" href="/employment/run">{t("Lohnlauf")}</a>
        </section>
      </Show>
      <Show when={data().newest}>
        {(p) => (
          <section class="card">
            <h2>{t("Mein Lohn")}</h2>
            <p>{t("Lohnabrechnung %(from)s–%(to)s: %(amount)s", { from: date(p().period_from), to: date(p().period_to), amount: money(p().payout) })}</p>
            <a class="btn" href={url("/api/employment/payslips/{number}/pdf", { number: p().number })} target="_blank" rel="noopener">{t("PDF")}</a>
            {" "}<a class="btn" href="/me#my-payslips">{t("Alle")}</a>
          </section>
        )}
      </Show>
    </>
  );
}
