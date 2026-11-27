import { createSignal, For, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, checked, fields } from "../../api";
import { useData } from "../../data";
import { lang, t, tHtml } from "../../i18n";
import { has, user } from "../../session";
import { CodeCard } from "../twint/ui";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { Wordmark } from "../../components/Logo";
import { formatWhen, weekday } from "../groups/meetings";
import { freeText } from "./events";

/** /signup: the public events of the association, without login. */
export function PublicEvents() {
  useTitle(() => t("Anlässe"));
  const data = useData(() => api.get("/api/public/events"));
  return (
    <div class="card authcard applycard">
      <Wordmark />
      <h1>{t("Anlässe")}</h1>
      <p class="muted">{data().name}</p>
      <ul class="plain">
        <For each={data().events} fallback={<li class="muted">{t("Zurzeit sind keine Anlässe ausgeschrieben.")}</li>}>
          {(ev) => (
            <li>
              <a href={`/signup/${ev.id}`}><strong>{ev.title}</strong></a><br />
              <span class="small">{weekday(ev.start, lang())} {formatWhen(ev.start, ev.end)}<Show when={ev.location}> · {ev.location}</Show></span>
              <Show when={freeText(ev.places, ev.free, ev.waitlist)}>{(text) => <><br /><span class="muted small">{text()}</span></>}</Show>
            </li>
          )}
        </For>
      </ul>
      <p class="muted small"><a href="/">{t("Zur Anmeldung")}</a></p>
    </div>
  );
}

/** /signup/:id: sign up for a public event without login (and sign off with ?cancel=<token> from the mail). */
export default function PublicEvent(props: { params: { id?: string } }) {
  const at = () => ({ event_id: props.params.id ?? "" });
  const [search] = useSearchParams<{ cancel: string }>();
  const form = useData(() => api.get("/api/public/events/{event_id}", at()));
  useTitle(() => form().event.title);
  const ev = () => form().event;
  const [done, setDone] = createSignal("");
  const [onSubmit, busy] = useSubmit(async (el) => {
    const f = fields(el, "token", "website", "name", "email", "note", "people");
    const res = await api.post("/api/public/events/{event_id}", {
      ...f, people: Number(f.people || 1), consent_privacy: checked(el, "consent_privacy"),
    }, at());
    setDone(res.message);
  });
  const [onCancel, cancelling] = useSubmit(async () => {
    const res = await api.post("/api/public/events/{event_id}/cancel", { token: search.cancel ?? "" }, at());
    setDone(res.message);
  });
  return (
    <div class="card authcard applycard">
      <Wordmark />
      <h1>{ev().title}</h1>
      <p class="muted">{form().name}</p>
      <dl class="kv">
        <dt>{t("Wann")}</dt><dd class={{ struck: ev().status === "cancelled" }}>{weekday(ev().start, lang())} {formatWhen(ev().start, ev().end)}</dd>
        <Show when={ev().location}><dt>{t("Ort")}</dt><dd>{ev().location}</dd></Show>
        <Show when={freeText(ev().places, ev().free, ev().waitlist)}>{(text) => <><dt>{t("Plätze")}</dt><dd>{text()}</dd></>}</Show>
        <Show when={ev().signup_until}><dt>{t("Anmeldeschluss")}</dt><dd>{formatWhen(ev().signup_until)}</dd></Show>
      </dl>
      <Show when={ev().description}><div class="body">{ev().description}</div></Show>
      <Show when={has("twint")}><PublicCodes event={ev().id} /></Show>
      <Show when={!done()} fallback={<p class="flash">{done()}</p>}>
        <Show when={search.cancel} fallback={
          <Show when={ev().open} fallback={<p>{ev().status === "cancelled" ? t("Dieser Anlass ist abgesagt.") : t("Die Anmeldung ist geschlossen.")}</p>}>
            <Show when={user()}>
              <p class="small"><a href={`/events/${ev().id}`}>{t("Als Mitglied mit deinem Login anmelden")}</a></p>
            </Show>
            <form class="form-grid" onSubmit={onSubmit}>
              <input type="hidden" name="token" value={form().token} />
              <label class="hp" aria-hidden="true">Website <input name="website" tabindex="-1" autocomplete="off" /></label>
              <label class="field wide"><span>{t("Name")} *</span><input name="name" required maxlength={120} autocomplete="name" /></label>
              <label class="field"><span>{t("E-Mail")} *</span><input type="email" name="email" required maxlength={200} autocomplete="email" /></label>
              <label class="field"><span>{t("Anzahl Personen")} *</span>
                <input type="number" name="people" min="1" max={form().max_people} required defaultValue="1" /></label>
              <label class="field wide"><span>{t("Bemerkung (optional)")}</span><input name="note" maxlength={500} placeholder={t("z.B. vegetarisch")} /></label>
              <label class="check wide"><input type="checkbox" name="consent_privacy" required />{" "}
                <Show when={form().privacy_url} fallback={t("Ich bin einverstanden, dass der Verein meine Angaben für diesen Anlass bearbeitet. Sie werden %(days)s Tage nach dem Anlass gelöscht.", { days: form().retention_days })}>
                  <span innerHTML={tHtml("Ich bin einverstanden, dass der Verein meine Angaben für diesen Anlass gemäss <a href=\"%(url)s\" target=\"_blank\" rel=\"noopener\">Datenschutzerklärung</a> bearbeitet. Sie werden %(days)s Tage nach dem Anlass gelöscht.", { url: form().privacy_url, days: form().retention_days })} />
                </Show></label>
              <div class="actions wide"><button class="btn primary" disabled={busy()}>{t("Teilnehmen")}</button></div>
            </form>
          </Show>
        }>
          <form onSubmit={onCancel}>
            <p>{t("Möchtest du dich von diesem Anlass abmelden?")}</p>
            <div class="actions"><button class="btn danger-outline" disabled={cancelling()}>{t("Abmelden")}</button></div>
          </form>
        </Show>
      </Show>
      <p class="muted small"><a href="/signup">{t("Alle Anlässe")}</a> · <a href="/">{t("Zur Anmeldung")}</a></p>
    </div>
  );
}

/** The TWINT codes of a public event: scan, or tap "pay with TWINT" on the phone. */
function PublicCodes(props: { event: string }) {
  const data = useData(() => api.get("/api/public/twint", { event: props.event }));
  return (
    <Show when={data().codes.length}>
      <h2>{t("Mit TWINT bezahlen")}</h2>
      <For each={data().codes}>{(c) => <CodeCard code={c} publicPage />}</For>
    </Show>
  );
}
