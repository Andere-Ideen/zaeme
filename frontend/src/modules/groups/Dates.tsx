import { createSignal, For, refresh, Show } from "solid-js";
import { api, type Model } from "../../api";
import { useData } from "../../data";
import { flash, flashError } from "../../flash";
import { lang, t } from "../../i18n";
import { absoluteUrl, webcalUrl, weekday } from "./meetings";
import { user } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { AnswerBadge, MeetingBadge, When } from "./ui";

const meetingHref = (m: Model<"Meeting">) => `/groups/${encodeURIComponent(m.group.key)}/meetings/${encodeURIComponent(m.id)}`;

/** Upcoming meetings and open polls of all my groups, and my personal calendar feed. */
export default function Dates() {
  useTitle(() => t("Termine"));
  const data = useData(() => api.get("/api/meetings"));
  const [url, setUrl] = createSignal(""); // page level, so it survives the refresh
  return (
    <>
      <div class="pagehead">
        <h1>{t("Termine")}</h1>
        <a class="btn" href="/groups">{t("Gruppen")}</a>
      </div>
      <div class="grid two-1">
        <div>
          <Show when={data().polls.length}>
            <section class="card">
              <h2>{t("Offene Terminumfragen")}</h2>
              <ul class="plain">
                <For each={data().polls}>
                  {(p) => (
                    <li><a href={meetingHref(p)}>{p.title}</a> <span class="muted small">{p.group.name}</span>
                      <span class="grow" /><When meeting={p} /></li>
                  )}
                </For>
              </ul>
            </section>
          </Show>
          <section class="card flush">
            <table class="list">
              <thead><tr><th>{t("Wann")}</th><th>{t("Termin")}</th><th>{t("Gruppe")}</th><th>{t("Meine Antwort")}</th></tr></thead>
              <tbody>
                <For each={data().upcoming} fallback={<tr><td colspan={4} class="muted">{t("Keine Termine geplant.")}</td></tr>}>
                  {(m) => (
                    <tr class={{ struck: m.status === "cancelled" }}>
                      <td class="num">{weekday(m.next?.start ?? m.start, lang())} <When meeting={m} /></td>
                      <td><a href={meetingHref(m)}>{m.title}</a> <MeetingBadge status={m.status} />
                        <Show when={m.location}><div class="small muted">{m.location}</div></Show></td>
                      <td><a href={`/groups/${encodeURIComponent(m.group.key)}`}>{m.group.name}</a></td>
                      <td><Show when={m.status === "planned"}><AnswerBadge answer={m.my_reply?.answer} /></Show></td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
          </section>
        </div>
        <div>
          <Show when={user()?.member_id}>
            <Feed active={!!data().feed} url={url()} setUrl={setUrl} onChange={() => refresh(data)} />
          </Show>
        </div>
      </div>
    </>
  );
}

/** The personal iCalendar feed: the token is stored hashed, so the link is visible only once. */
function Feed(props: { active: boolean; url: string; setUrl: (url: string) => void; onChange: () => void }) {
  const url = () => props.url;
  const setUrl = (u: string) => props.setUrl(u);
  const [create, creating] = useSubmit(async () => {
    const res = await api.post("/api/meetings/feed");
    setUrl(absoluteUrl(res.url, location.origin));
    if (res.message) flash(res.message);
    props.onChange();
  });
  const [remove, removing] = useSubmit(async () => {
    const res = await api.del("/api/meetings/feed");
    setUrl("");
    flash(res?.message || t("Kalender-Abo entfernt."));
    props.onChange();
  });
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url());
      flash(t("Link kopiert."));
    } catch (err) {
      flashError(err);
    }
  };
  return (
    <section class="card">
      <h2>{t("Kalender-Abo")}</h2>
      <p class="small muted">{t("Mit diesem persönlichen Link zeigt dein Kalender (Handy, Outlook, Thunderbird …) alle Termine deiner Gruppen an und bleibt von selbst aktuell.")}</p>
      <Show when={url()}>
        <div class="flash ok">{t("Dein Link (nur jetzt sichtbar, wie ein Passwort behandeln):")}<br />
          <input class="copy" readonly value={url()} onFocus={(e) => e.currentTarget.select()} />
          <div class="actions">
            <button class="btn small" type="button" onClick={copy}>{t("Kopieren")}</button>
            <a class="btn small" href={webcalUrl(url())}>{t("Im Kalender abonnieren")}</a>
          </div>
        </div>
      </Show>
      <Show when={props.active} fallback={
        <form onSubmit={create}><button class="btn primary" disabled={creating()}>{t("Kalender-Abo erstellen")}</button></form>
      }>
        <p class="small">{t("Dein Kalender-Abo ist eingerichtet.")}</p>
        <div class="actions">
          <form class="inline" onSubmit={create} data-confirm={t("Neuen Link erstellen? Der bisherige Link funktioniert danach nicht mehr.")}>
            <button class="btn" disabled={creating()}>{t("Neuen Link erstellen")}</button>
          </form>
          <form class="inline" onSubmit={remove} data-confirm={t("Kalender-Abo entfernen? Der Link funktioniert danach nicht mehr.")}>
            <button class="btn danger-outline" disabled={removing()}>{t("Entfernen")}</button>
          </form>
        </div>
      </Show>
    </section>
  );
}
