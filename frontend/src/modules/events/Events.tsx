import { For, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { lang, t } from "../../i18n";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { formatWhen, splitDateTime, weekday } from "../groups/meetings";
import { eventBody, placesText, SIGNUP_STATUS, type Event } from "./events";

/** The event's fields, for a new event and on the event's page (`groups`: those one may organise for). */
export function EventFields(props: { event?: Event; groups: Model<"EventGroup">[]; managing: boolean }) {
  const e = () => props.event;
  const start = () => splitDateTime(e()?.start), end = () => splitDateTime(e()?.end), until = () => splitDateTime(e()?.signup_until);
  return (
    <>
      <label class="field wide"><span>{t("Titel")}</span>
        <input name="title" required maxlength={200} defaultValue={e()?.title ?? ""} placeholder={t("z.B. Jahreskonzert, Kurs, Sommerfest")} /></label>
      <div class="daterow wide">
        <label><span>{t("Datum")}</span><input type="date" name="day" required defaultValue={start().date} /></label>
        <label><span>{t("Beginn")}</span><input type="time" name="start_time" required defaultValue={start().time} /></label>
        <label><span>{t("Ende")}</span><input type="time" name="end_time" defaultValue={end().time} /></label>
      </div>
      <label class="field wide"><span>{t("Ort")}</span>
        <input name="location" maxlength={200} defaultValue={e()?.location ?? ""} /></label>
      <label class="field wide"><span>{t("Beschreibung")}</span>
        <textarea name="description" rows={4} maxlength={5000} defaultValue={e()?.description ?? ""} /></label>
      <label class="field"><span>{t("Plätze (0 = unbegrenzt)")}</span>
        <input type="number" name="places" min="0" max="100000" defaultValue={String(e()?.places ?? 0)} /></label>
      <label class="field"><span>{t("Organisiert von")}</span>
        <select name="group" required={!props.managing}>
          <Show when={props.managing}><option value="">{t("Verein (Vorstand)")}</option></Show>
          <For each={props.groups}>{(g) => <option value={g.key} defaultSelected={e()?.group?.key === g.key}>{g.name}</option>}</For>
        </select></label>
      <div class="daterow wide">
        <label><span>{t("Anmeldeschluss (leer: bis zum Beginn)")}</span>
          <input type="date" name="signup_day" defaultValue={until().date} /></label>
        <label><span>{t("Zeit")}</span><input type="time" name="signup_time" defaultValue={until().time} /></label>
      </div>
      <label class="check wide"><input type="checkbox" name="waitlist" defaultChecked={e()?.waitlist ?? true} /> {t("Warteliste, wenn alle Plätze vergeben sind")}</label>
      <label class="check wide"><input type="checkbox" name="public" defaultChecked={e()?.public ?? true} /> {t("Öffentlich: auch Nichtmitglieder können sich ohne Login anmelden")}</label>
    </>
  );
}

function EventRow(props: { ev: Event }) {
  const ev = () => props.ev;
  return (
    <tr>
      <td class="num">{weekday(ev().start, lang())} {formatWhen(ev().start, ev().end)}</td>
      <td>
        <a href={`/events/${ev().id}`}>{ev().title}</a>
        <Show when={ev().status === "cancelled"}> <span class="badge m-cancelled">{t("abgesagt")}</span></Show>
        <Show when={!ev().public}> <span class="badge">{t("nur Mitglieder")}</span></Show>
        <Show when={ev().location}><br /><span class="muted small">{ev().location}</span></Show>
      </td>
      <td class="small">{placesText(ev().places, ev().counts)}</td>
      <td><Show when={ev().my_signup} fallback={<span class="muted small">–</span>}>
        {(s) => <span class={["badge", `e-${s().status}`]}>{t(SIGNUP_STATUS[s().status] ?? s().status)}</span>}
      </Show></td>
    </tr>
  );
}

/** /events: upcoming events with my sign-up; the board and group leaders announce new ones. */
export default function Events() {
  useTitle(() => t("Anlässe"));
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/events"));
  const [create, creating] = useSubmit(async (form) => {
    const res = await api.post("/api/events", eventBody(new FormData(form)));
    const target = `/events/${res.event.id}`;
    flash(res.message, "ok", target);
    navigate(target);
  });
  const table = (rows: Event[], empty: string) => (
    <table class="list">
      <thead><tr><th>{t("Wann")}</th><th>{t("Anlass")}</th><th>{t("Plätze")}</th><th>{t("Ich")}</th></tr></thead>
      <tbody>
        <For each={rows} fallback={<tr><td colspan={4} class="muted">{empty}</td></tr>}>{(ev) => <EventRow ev={ev} />}</For>
      </tbody>
    </table>
  );
  return (
    <>
      <div class="pagehead">
        <h1>{t("Anlässe")}</h1>
        <div class="actions"><a class="btn" href="/signup" target="_blank" rel="noopener">{t("Öffentliche Seite")}</a></div>
      </div>
      <div class="grid two">
        <div>
          <section class="card flush">{table(data().upcoming, t("Keine Anlässe geplant."))}</section>
          <Show when={data().past.length}>
            <section class="card flush"><h2 class="pad">{t("Vergangene Anlässe")}</h2>{table(data().past, "")}</section>
          </Show>
        </div>
        <div>
          <Show when={data().can_create}>
            <section class="card">
              <h2>{t("Neuer Anlass")}</h2>
              <form class="form-grid" onSubmit={create}>
                <EventFields groups={data().groups} managing={data().can_manage_all} />
                <div class="actions wide"><button class="btn primary" disabled={creating()}>{t("Ausschreiben")}</button></div>
              </form>
            </section>
          </Show>
          <section class="card">
            <h2>{t("So funktionieren Anlässe")}</h2>
            <p class="small">{t("Mitglieder melden sich hier an. Öffentliche Anlässe haben zusätzlich eine Anmeldeseite ohne Login für Gäste (Name, E-Mail, Anzahl Personen). Sind alle Plätze vergeben, kommen weitere Anmeldungen auf die Warteliste und rücken nach, wenn jemand absagt. Die Angaben von Nichtmitgliedern werden %(days)s Tage nach dem Anlass automatisch gelöscht.", { days: data().retention_days })}</p>
          </section>
        </div>
      </div>
    </>
  );
}
