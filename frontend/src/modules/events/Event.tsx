import { For, refresh, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, url } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { lang, t } from "../../i18n";
import { getMeta, has, user } from "../../session";
import { Attached } from "../twint/ui";
import { useTitle } from "../../title";
import { useAction, useSubmit } from "../../components/ui";
import { formatWhen, weekday } from "../groups/meetings";
import { EventFields } from "./Events";
import { eventBody, placesText, SIGNUP_STATUS } from "./events";

/** /events/:id: the event, my sign-up; for the board and the group's leaders the sign-up list. */
export default function EventPage(props: { params: { id?: string } }) {
  const navigate = useNavigate();
  const at = () => ({ event_id: props.params.id ?? "" });
  const data = useData(() => api.get("/api/events/{event_id}", at()));
  const meta = useData(() => getMeta(lang()));
  useTitle(() => data().event.title);
  const ev = () => data().event;
  const mine = () => ev().my_signup;
  const cancelled = () => ev().status === "cancelled";

  const [signup, signing] = useSubmit(async (form) => {
    const f = new FormData(form);
    const res = await api.post("/api/events/{event_id}/signup", { people: Number(f.get("people") || 1), note: String(f.get("note") ?? "") }, at());
    flash(res.message);
    refresh(data);
  });
  const [signoff, signingOff] = useAction(async () => {
    const res = await api.del("/api/events/{event_id}/signup", at());
    flash(res.message);
    refresh(data);
  }, () => t("Von «%(title)s» abmelden?", { title: ev().title }));
  const [edit, editing] = useSubmit(async (form) => {
    const res = await api.put("/api/events/{event_id}", eventBody(new FormData(form)), at());
    flash(res.message);
    refresh(data);
  });
  const [cancel, cancelling] = useSubmit(async (form) => {
    const res = await api.post("/api/events/{event_id}/cancel", { email: new FormData(form).get("email") === "on" }, at());
    flash(res.message);
    refresh(data);
  });
  const [remove, removing] = useAction(async (id: string) => {
    const res = await api.del("/api/events/{event_id}/signups/{signup_id}", { ...at(), signup_id: id });
    flash(res.message);
    refresh(data);
  }, () => t("Diese Anmeldung entfernen? Wer auf der Warteliste steht, rückt nach."));
  const [drop, dropping] = useAction(async () => {
    const res = await api.del("/api/events/{event_id}", at());
    flash(res.message, "ok", "/events");
    navigate("/events");
  }, () => t("Anlass «%(title)s» mit allen Anmeldungen löschen?", { title: ev().title }));

  return (
    <>
      <div class="pagehead">
        <h1>{ev().title} <Show when={cancelled()}><span class="badge m-cancelled">{t("abgesagt")}</span></Show></h1>
        <div class="actions"><a class="btn" href="/events">{t("← Anlässe")}</a></div>
      </div>
      <div class="grid two">
        <div>
          <section class="card">
            <dl class="kv">
              <dt>{t("Wann")}</dt><dd class={{ struck: cancelled() }}>{weekday(ev().start, lang())} {formatWhen(ev().start, ev().end)}</dd>
              <Show when={ev().location}><dt>{t("Ort")}</dt><dd>{ev().location}</dd></Show>
              <Show when={ev().group}>{(g) => <><dt>{t("Organisiert von")}</dt><dd><a href={`/groups/${g().key}`}>{g().name}</a></dd></>}</Show>
              <dt>{t("Plätze")}</dt><dd>{placesText(ev().places, ev().counts)}
                <Show when={ev().counts.waiting}> · {t("%(n)s auf der Warteliste", { n: ev().counts.waiting })}</Show></dd>
              <Show when={ev().signup_until}><dt>{t("Anmeldeschluss")}</dt><dd>{formatWhen(ev().signup_until)}</dd></Show>
            </dl>
            <Show when={ev().description}><div class="body">{ev().description}</div></Show>
          </section>

          <Show when={data().signups}>
            {(rows) => (
              <section class="card flush">
                <div class="pagehead pad">
                  <h2>{t("Anmeldungen")} <span class="muted">({rows().length})</span></h2>
                  <a class="btn small" href={url("/api/events/{event_id}/signups.csv", at())} download>{t("CSV exportieren")}</a>
                </div>
                <table class="list">
                  <thead><tr><th>{t("Name")}</th><th>{t("E-Mail")}</th><th class="r">{t("Personen")}</th><th>{t("Status")}</th><th /></tr></thead>
                  <tbody>
                    <For each={rows()} fallback={<tr><td colspan={5} class="muted">{t("Noch keine Anmeldungen.")}</td></tr>}>
                      {(s) => (
                        <tr>
                          <td><Show when={s.member} fallback={s.name}>{(m) => <a href={`/members/${m()}`}>{s.name}</a>}</Show>
                            <Show when={s.note}><br /><span class="muted small">{s.note}</span></Show></td>
                          <td class="small">{s.email}</td>
                          <td class="r num">{s.people}</td>
                          <td><span class={["badge", `e-${s.status}`]}>{t(SIGNUP_STATUS[s.status] ?? s.status)}</span></td>
                          <td class="r"><button class="btn small" type="button" disabled={removing()} onClick={() => remove(s.id)}>{t("Entfernen")}</button></td>
                        </tr>
                      )}
                    </For>
                  </tbody>
                </table>
                <p class="muted small pad">
                  <Show when={ev().purged}>{(n) => <>{t("%(n)s Anmeldungen von Nichtmitgliedern wurden nach dem Anlass gelöscht (Datenschutz).", { n: n() })} </>}</Show>
                  {t("Die Angaben von Nichtmitgliedern werden %(days)s Tage nach dem Anlass gelöscht.", { days: data().retention_days })}
                </p>
              </section>
            )}
          </Show>
          <Show when={has("twint")}><Attached event={ev().id} /></Show>
        </div>

        <div>
          <Show when={!cancelled()}>
            <section class="card">
              <h2>{t("Meine Anmeldung")}</h2>
              <Show when={mine()}>
                {(s) => <p><span class={["badge", `e-${s().status}`]}>{t(SIGNUP_STATUS[s().status] ?? s().status)}</span> {t("%(n)s Personen", { n: s().people })}</p>}
              </Show>
              <Show when={user()?.member_id} fallback={<p class="muted small">{t("Dafür braucht dein Login einen Mitgliederdatensatz.")}</p>}>
                <Show when={ev().open} fallback={<p class="muted small">{t("Die Anmeldung ist geschlossen.")}</p>}>
                  <form class="form-grid" onSubmit={signup}>
                    <label class="field"><span>{t("Anzahl Personen")}</span>
                      <input type="number" name="people" min="1" max="10" required defaultValue={String(mine()?.people ?? 1)} /></label>
                    <label class="field wide"><span>{t("Bemerkung (optional)")}</span>
                      <input name="note" maxlength={500} defaultValue={mine()?.note ?? ""} placeholder={t("z.B. vegetarisch")} /></label>
                    <div class="actions wide">
                      <button class="btn primary" disabled={signing()}>{mine() ? t("Ändern") : t("Teilnehmen")}</button>
                      <Show when={mine()}><button class="btn danger-outline" type="button" disabled={signingOff()} onClick={() => signoff()}>{t("Abmelden")}</button></Show>
                    </div>
                  </form>
                </Show>
              </Show>
            </section>
          </Show>

          <Show when={ev().public && data().public_url}>
            {(link) => (
              <section class="card">
                <h2>{t("Öffentliche Anmeldung")}</h2>
                <p class="small">{t("Diesen Link kannst du auf der Website, im Flyer oder per E-Mail weitergeben; Gäste melden sich dort ohne Login an.")}</p>
                <p><a href={link()} target="_blank" rel="noopener" class="mono small">{link()}</a></p>
              </section>
            )}
          </Show>

          <Show when={ev().can_manage}>
            <section class="card">
              <h2>{t("Anlass bearbeiten")}</h2>
              <Show when={!cancelled()}>
                <details>
                  <summary>{t("Angaben ändern")}</summary>
                  <form class="form-grid" onSubmit={edit}>
                    <EventFields event={ev()} groups={data().groups ?? []} managing={data().can_manage_all} />
                    <div class="actions wide"><button class="btn primary" disabled={editing()}>{t("Speichern")}</button></div>
                  </form>
                </details>
                <form onSubmit={cancel} data-confirm={t("Anlass «%(title)s» absagen?", { title: ev().title })}>
                  <Show when={meta().mail}>
                    <label class="check"><input type="checkbox" name="email" checked /> {t("Absage per E-Mail an alle Angemeldeten senden")}</label>
                  </Show>
                  <div class="actions"><button class="btn danger-outline" disabled={cancelling()}>{t("Anlass absagen")}</button></div>
                </form>
              </Show>
              <div class="actions"><button class="btn danger-outline" type="button" disabled={dropping()} onClick={() => drop()}>{t("Anlass löschen")}</button></div>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
