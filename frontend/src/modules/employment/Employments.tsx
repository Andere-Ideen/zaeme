import { createSignal, For, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { t, tHtml } from "../../i18n";
import { can, session } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { employmentBody, jobCheck, personBody, warningClass, type Warning } from "./employment";

/** The menu of the module's pages. */
export function EmploymentTabs(props: { on: string }) {
  const year = new Date().getFullYear();
  return (
    <nav class="tabs">
      <a href="/employment" class={{ on: props.on === "list" }}>{t("Anstellungen")}</a>
      <a href="/employment/run" class={{ on: props.on === "run" }}>{t("Lohnlauf und Auszahlung")}</a>
      <a href={`/employment/year/${year}`} class={{ on: props.on === "year" }}>{t("Jahr, Lohnmeldung, Lohnausweise")}</a>
      <a href="/employment/settings" class={{ on: props.on === "settings" }}>{t("Einstellungen und Sätze")}</a>
    </nav>
  );
}

export function Warnings(props: { warnings: Warning[] }) {
  return <For each={props.warnings}>{(w) => <div class={warningClass(w)} data-warning={w.key}>{w.text}</div>}</For>;
}

/** /employment: the employments, this year's warnings and the next deadlines. */
export default function Employments() {
  useTitle(() => t("Anstellungen & Löhne"));
  const data = useData(() => api.get("/api/employment"));
  return (
    <>
      <div class="pagehead">
        <h1>{t("Anstellungen & Löhne")}</h1>
        <Show when={can("employment.write")}>
          <div class="actions"><a class="btn primary" href="/employment/new">{t("Anstellung erfassen")}</a></div>
        </Show>
      </div>
      <EmploymentTabs on="list" />
      <Warnings warnings={data().warnings} />
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Nr.")}</th><th>{t("Person")}</th><th>{t("Funktion")}</th><th>{t("Lohn")}</th><th>{t("Zeitraum")}</th></tr></thead>
            <tbody>
              <For each={data().employments} fallback={<tr><td colspan={5} class="muted">{t("Noch keine Anstellungen.")}</td></tr>}>
                {(e) => (
                  <tr class={{ muted: !e.running }}>
                    <td class="mono"><a href={`/employment/${e.id}`}>{e.id}</a></td>
                    <td>{e.person_name}<Show when={!e.member}> <span class="badge">{t("extern")}</span></Show></td>
                    <td>{e.function}</td>
                    <td class="num">{money(e.rate)} {e.pay_type_label}</td>
                    <td>{date(e.start)} – {e.end ? date(e.end) : t("offen")}</td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <div>
          <section class="card">
            <h2>{t("Offen")}</h2>
            <dl class="kv">
              <dt>{t("Entwürfe")}</dt><dd><a href="/employment/run">{data().drafts}</a></dd>
              <dt>{t("Gebucht, nicht ausbezahlt")}</dt><dd>{data().payable_count} · {money(data().payable_sum)}</dd>
            </dl>
          </section>
          <section class="card">
            <h2>{t("Fristen")}</h2>
            <ul class="plain">
              <For each={data().deadlines}>{(d) => <li>{date(d.date)}: {d.text}</li>}</For>
              <li class="muted small">{t("Neue Arbeitgeber melden sich innert 30 Tagen nach der ersten Anstellung bei einer Ausgleichskasse an.")}</li>
            </ul>
          </section>
          <section class="card prose">
            <h2>{t("Was das Modul kann und was nicht")}</h2>
            <p class="small" innerHTML={tHtml("Für wenige Angestellte: AHV/IV/EO, ALV, Unfallversicherung, FAK und Verwaltungskosten nach den Sätzen des Jahres, die Regeln für geringfügige Löhne und das Referenzalter, BVG als feste Beträge der Pensionskasse und die Quellensteuer des vereinfachten Verfahrens. <strong>Nicht</strong>: ELM/Swissdec, Quellensteuer nach kantonalen Tarifen, BVG-Berechnung, Krankentaggeld. Für mehr Angestellte ist ein Lohnprogramm oder eine Treuhand besser.")} />
          </section>
        </div>
      </div>
    </>
  );
}

/** /employment/new: the check "Is this a job?" first, then the employment (member or external person). */
export function NewEmployment() {
  useTitle(() => t("Anstellung erfassen"));
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/employment"));
  const [costs, setCosts] = createSignal("");
  const [selfEmployed, setSelfEmployed] = createSignal("");
  const [who, setWho] = createSignal("member");
  const [pay, setPay] = createSignal("monthly");
  const answer = () => jobCheck(costs(), selfEmployed());
  const [submit, busy] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const body = employmentBody(fd);
    if (who() === "new") {
      body.person = "";
      body.new_person = personBody(fd);
    }
    const res = await api.post("/api/employment", body);
    flash(res.message, "ok", `/employment/${res.id}`);
    navigate(`/employment/${res.id}`);
  });
  return (
    <>
      <h1>{t("Anstellung erfassen")}</h1>
      <section class="card" id="job-check">
        <h2>{t("Ist das eine Anstellung?")}</h2>
        <fieldset class="roles">
          <legend>{t("1. Zahlt der Verein nur echte Kosten zurück, oder Pauschalspesen in den üblichen Grenzen?")}</legend>
          <label class="check"><input type="radio" name="costs" value="yes" onChange={() => setCosts("yes")} /> {t("Ja")}</label>
          <label class="check"><input type="radio" name="costs" value="no" onChange={() => setCosts("no")} /> {t("Nein, es gibt einen Lohn oder ein Honorar")}</label>
        </fieldset>
        <Show when={costs() === "no"}>
          <fieldset class="roles">
            <legend>{t("2. Ist die Person nur für einzelne Anlässe gebucht und selbständig (z.B. Solistin für ein Konzert)?")}</legend>
            <label class="check"><input type="radio" name="self" value="yes" onChange={() => setSelfEmployed("yes")} /> {t("Ja")}</label>
            <label class="check"><input type="radio" name="self" value="no" onChange={() => setSelfEmployed("no")} /> {t("Nein, sie leitet regelmässig Proben, Trainings oder arbeitet für den Verein")}</label>
          </fieldset>
        </Show>
        <Show when={answer() === "expenses"}>
          <div class="flash" data-answer="expenses">{t("Das ist keine Anstellung: echte Kosten und Pauschalspesen in den Grenzen (z.B. Sitzungsgeld bis CHF 120 pro halben Tag, eine Ehrenamtspauschale bis CHF 500 im Jahr) sind Spesen. Erfasse sie als Spesen oder als gewöhnliche Buchung; keine AHV, kein Lohnausweis.")}</div>
        </Show>
        <Show when={answer() === "invoice"}>
          <div class="flash" data-answer="invoice">{t("Selbständige Musiker/innen oder Trainer/innen für einzelne Anlässe stellen eine Rechnung, die als Aufwand gebucht wird (nicht als Lohn). Im Zweifel entscheidet die Ausgleichskasse.")}</div>
        </Show>
        <Show when={answer() === "job"}>
          <p data-answer="job">{t("Alles andere, was für die Arbeit bezahlt wird, ist AHV-pflichtiger Lohn, auch wenn es «Entschädigung» oder «Honorar» heisst.")}</p>
        </Show>
      </section>
      <Show when={answer() === "job"}>
        <section class="card">
          <form id="employment" class="form-grid" onSubmit={submit}>
            <fieldset class="wide roles">
              <legend>{t("Person")}</legend>
              <label class="check"><input type="radio" name="who" value="member" defaultChecked onChange={() => setWho("member")} /> {t("Mitglied")}</label>
              <label class="check"><input type="radio" name="who" value="person" onChange={() => setWho("person")} /> {t("Externe Person, schon erfasst")}</label>
              <label class="check"><input type="radio" name="who" value="new" onChange={() => setWho("new")} /> {t("Neue externe Person")}</label>
            </fieldset>
            <Show when={who() === "member"}>
              <label class="field wide"><span>{t("Mitglied")}</span>
                <select name="person" required>
                  <option value="">{t("Bitte wählen…")}</option>
                  <For each={data().members}>{(m) => <option value={m.id}>{m.name} ({m.id})</option>}</For>
                </select></label>
              <p class="muted small wide">{t("Name, Adresse, Geburtsdatum und Sprache kommen aus den Mitgliederdaten; das Geburtsdatum braucht es für die Altersregeln.")}</p>
            </Show>
            <Show when={who() === "person"}>
              <label class="field wide"><span>{t("Person")}</span>
                <select name="person" required>
                  <option value="">{t("Bitte wählen…")}</option>
                  <For each={data().people}>{(p) => <option value={p.id}>{p.name} ({p.id})</option>}</For>
                </select></label>
            </Show>
            <Show when={who() === "new"}>
              <PersonFields />
            </Show>
            <EmploymentFields pay={pay()} onPay={setPay} projects={data().projects} payTypes={data().pay_types} />
            <div class="actions wide"><button class="btn primary" disabled={busy()}>{t("Anstellung erfassen")}</button></div>
          </form>
        </section>
      </Show>
    </>
  );
}

/** The fields of a new external person (name, address, birthdate, IBAN). */
export function PersonFields() {
  return (
    <>
      <label class="field"><span>{t("Vorname")}</span><input name="p_first_name" maxlength={200} /></label>
      <label class="field"><span>{t("Nachname")}</span><input name="p_last_name" maxlength={200} required /></label>
      <label class="field"><span>{t("Strasse")}</span><input name="p_street" maxlength={200} /></label>
      <label class="field"><span>{t("Nr.")}</span><input name="p_house_no" maxlength={200} /></label>
      <label class="field"><span>{t("PLZ")}</span><input name="p_postcode" maxlength={200} /></label>
      <label class="field"><span>{t("Ort")}</span><input name="p_city" maxlength={200} /></label>
      <label class="field"><span>{t("Land")}</span><input name="p_country" maxlength={2} defaultValue="CH" /></label>
      <label class="field"><span>{t("Geburtsdatum")}</span><input type="date" name="p_birthdate" required /></label>
      <label class="field"><span>{t("E-Mail")}</span><input type="email" name="p_email" maxlength={200} /></label>
      <label class="field"><span>{t("Sprache für Briefe und E-Mails")}</span>
        <select name="p_language">
          <option value="">{t("wie der Verein")}</option>
          <For each={Object.entries(session()?.languages ?? {})}>{([code, name]) => <option value={code}>{name}</option>}</For>
        </select></label>
      <label class="field"><span>{t("IBAN für den Lohn")}</span><input name="p_iban" maxlength={40} /></label>
    </>
  );
}

/** The fields of an employment (new or existing). */
export function EmploymentFields(props: {
  pay: string; onPay: (v: string) => void; projects: { key: string; label: string }[]; payTypes: Record<string, string>;
  value?: Partial<Record<string, string | boolean | null>>;
}) {
  const v = (k: string) => String(props.value?.[k] ?? "");
  const b = (k: string) => !!props.value?.[k];
  return (
    <>
      <label class="field wide"><span>{t("Funktion")}</span>
        <input name="function" required maxlength={200} defaultValue={v("function")} placeholder={t("z.B. Dirigent/in, Trainer/in, Reinigung")} /></label>
      <label class="field"><span>{t("Beginn")}</span><input type="date" name="start" required defaultValue={v("start") || today()} /></label>
      <label class="field"><span>{t("Ende (leer: unbefristet)")}</span><input type="date" name="end" defaultValue={v("end")} /></label>
      <label class="field"><span>{t("Lohnart")}</span>
        <select name="pay_type" onChange={(e) => props.onPay(e.currentTarget.value)}>
          <For each={Object.entries(props.payTypes)}>{([k, l]) => <option value={k} defaultSelected={(v("pay_type") || "monthly") === k}>{l}</option>}</For>
        </select></label>
      <label class="field"><span>{t("Ansatz (CHF)")}</span><input name="rate" inputmode="decimal" required defaultValue={v("rate")} /></label>
      <Show when={props.pay === "hourly"}>
        <label class="field"><span>{t("Ferienentschädigung in % (8.33 für 4 Wochen, 10.64 für 5)")}</span>
          <input name="holiday_pct" inputmode="decimal" defaultValue={v("holiday_pct")} /></label>
      </Show>
      <label class="field"><span>{t("Stunden pro Woche (ab 8: NBU)")}</span><input name="hours_per_week" inputmode="decimal" defaultValue={v("hours_per_week")} /></label>
      <label class="field"><span>{t("Erwartete Stunden oder Einsätze pro Jahr")}</span><input name="expected_units" inputmode="decimal" defaultValue={v("expected_units")} /></label>
      <label class="field"><span>{t("AHV-Nummer")}</span><input name="ahv_number" placeholder="756.xxxx.xxxx.xx" defaultValue={v("ahv_number")} /></label>
      <label class="field"><span>{t("IBAN für den Lohn")}</span><input name="iban" maxlength={40} defaultValue={v("iban")} /></label>
      <label class="field"><span>{t("Referenzalter erreicht am (wenn nicht 65)")}</span><input type="date" name="reference_age_from" defaultValue={v("reference_age_from")} /></label>
      <label class="field"><span>{t("Schriftlich informiert am (Art. 330b OR)")}</span><input type="date" name="informed_on" defaultValue={v("informed_on")} /></label>
      <label class="field"><span>{t("BVG pro Monat: Anteil Person")}</span><input name="bvg_employee" inputmode="decimal" defaultValue={v("bvg_employee") === "0.00" ? "" : v("bvg_employee")} /></label>
      <label class="field"><span>{t("BVG pro Monat: Anteil Verein")}</span><input name="bvg_employer" inputmode="decimal" defaultValue={v("bvg_employer") === "0.00" ? "" : v("bvg_employer")} /></label>
      <Show when={props.projects.length}>
        <label class="field"><span>{t("Projekt (optional)")}</span>
          <select name="project"><option value="">{t("kein Projekt")}</option>
            <For each={props.projects}>{(p) => <option value={p.key} defaultSelected={v("project") === p.key}>{p.label}</option>}</For></select></label>
      </Show>
      <fieldset class="wide roles">
        <label class="check"><input type="checkbox" name="waives_allowance" defaultChecked={b("waives_allowance")} /> {t("Verzichtet ab Referenzalter auf den Freibetrag")}</label>
        <label class="check"><input type="checkbox" name="withholding" defaultChecked={b("withholding")} /> {t("Quellensteuerpflichtig (ordentliches Verfahren)")}</label>
        <label class="check"><input type="checkbox" name="transport_free" defaultChecked={b("transport_free")} /> {t("Lohnausweis F: unentgeltliche Beförderung")}</label>
        <label class="check"><input type="checkbox" name="canteen" defaultChecked={b("canteen")} /> {t("Lohnausweis G: Kantinenverpflegung")}</label>
      </fieldset>
      <label class="field wide"><span>{t("Interne Notiz")}</span><textarea name="notes" rows={2} maxlength={2000} defaultValue={v("notes")} /></label>
    </>
  );
}
