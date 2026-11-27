import { For, refresh, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, formData, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { lang, t } from "../../i18n";
import { meetingBody, weekday } from "./meetings";
import { getMeta, has } from "../../session";
import { Attached } from "../twint/ui";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { MeetingBadge, MeetingFields, When } from "./ui";

/** One group: messages, meetings and members; forms for its leaders and for managers. */
export default function Group(props: { params: { key?: string } }) {
  const navigate = useNavigate();
  const key = () => encodeURIComponent(props.params.key ?? "");
  const group = () => ({ key: props.params.key ?? "" });
  const data = useData(() => api.get("/api/groups/{key}", group()));
  const meta = useData(() => getMeta(lang()));
  useTitle(() => data().group.name);
  const g = () => data().group;
  const editable = () => !g().auto && (data().can_lead || data().can_manage);

  const [write, writing] = useSubmit(async (form) => {
    const f = formData(form);
    const res = await api.post("/api/groups/{key}/messages", { subject: f.subject ?? "", body: f.body ?? "", email: f.email === "on" }, group());
    flash(res.message);
    form.reset();
    refresh(data);
  });
  const [removeMessage, removingMessage] = useSubmit(async (form) => {
    const res = await api.del("/api/groups/{key}/messages/{msg_id}", { ...group(), msg_id: form.dataset.id ?? "" });
    flash(res.message);
    refresh(data);
  });
  const [plan, planning] = useSubmit(async (form) => {
    const res = await api.post("/api/groups/{key}/meetings", meetingBody(new FormData(form)), group());
    const target = `/groups/${key()}/meetings/${encodeURIComponent(res.meeting.id)}`;
    flash(res.message, "ok", target);
    navigate(target);
  });
  const [saveMembers, savingMembers] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const members = fd.getAll("members").map(String);
    const body: Model<"GroupUpdate"> = { members };
    if (data().can_manage) {
      const leaders = fd.getAll("leaders").map(String);
      body.members = [...new Set([...members, ...leaders])]; // leaders are always members
      body.leaders = leaders;
    }
    const res = await api.put("/api/groups/{key}", body, group());
    flash(res.message);
    refresh(data);
  });
  const [rename, renaming] = useSubmit(async (form) => {
    const f = formData(form);
    const body: Model<"GroupUpdate"> = { name: f.name ?? "", description: f.description ?? "" };
    if (has("addressbooks")) body.list_address = f.list_address ?? "";
    const res = await api.put("/api/groups/{key}", body, group());
    flash(res.message);
    refresh(data);
  });
  const [remove, removing] = useSubmit(async () => {
    const res = await api.del("/api/groups/{key}", group());
    flash(res.message, "ok", "/groups");
    navigate("/groups");
  });

  const isMember = (id: string) => g().members.some((m) => m.id === id);
  const isLeader = (id: string) => g().leaders.some((m) => m.id === id);
  const meetingHref = (m: Model<"Meeting">) => `/groups/${key()}/meetings/${encodeURIComponent(m.id)}`;

  return (
    <>
      <div class="pagehead">
        <h1>{g().name} <Show when={g().auto}><span class="badge">{t("automatisch")}</span></Show></h1>
        <a class="btn" href="/groups">{t("← Gruppen")}</a>
      </div>
      <Show when={g().description}><p class="lead">{g().description}</p></Show>
      <div class="grid two">
        <div>
          <section class="card">
            <h2>{t("Termine")}</h2>
            <Show when={data().meetings.upcoming.length} fallback={<p class="muted">{t("Keine Termine geplant.")}</p>}>
              <ul class="plain meetings">
                <For each={data().meetings.upcoming}>
                  {(m) => (
                    <li class={{ cancelled: m.status === "cancelled" }}>
                      <span class="when"><Show when={m.status !== "poll"}>{weekday(m.next?.start ?? m.start, lang())} </Show><When meeting={m} /></span>
                      <a href={meetingHref(m)}>{m.title}</a>
                      <Show when={m.location}><span class="muted small">{m.location}</span></Show>
                      <MeetingBadge status={m.status} />
                    </li>
                  )}
                </For>
              </ul>
            </Show>
            <Show when={data().meetings.past.length}>
              <details>
                <summary>{t("Vergangene Termine")}</summary>
                <ul class="plain small">
                  <For each={data().meetings.past}>
                    {(m) => <li><span class="when"><When meeting={m} /></span><a href={meetingHref(m)}>{m.title}</a><MeetingBadge status={m.status} /></li>}
                  </For>
                </ul>
              </details>
            </Show>
            <Show when={data().can_lead}>
              <details>
                <summary>{t("Termin planen")}</summary>
                <form onSubmit={plan}>
                  <MeetingFields mail={meta().mail} />
                  <div class="actions"><button class="btn primary" disabled={planning()}>{t("Termin erstellen")}</button></div>
                </form>
              </details>
            </Show>
          </section>

          <section class="card">
            <h2>{t("Nachrichten")}</h2>
            <Show when={data().can_lead}>
              <form class="message-form" onSubmit={write}>
                <label class="field"><span>{t("Betreff")}</span><input name="subject" required /></label>
                <label class="field"><span>{t("Nachricht")}</span><textarea name="body" rows={6} required /></label>
                <Show when={meta().mail}>
                  <label class="check"><input type="checkbox" name="email" checked /> {t("Auch per E-Mail an die Gruppe senden")}</label>
                </Show>
                <div class="actions"><button class="btn primary" disabled={writing()}>{t("An die Gruppe schreiben")}</button></div>
              </form>
            </Show>
            <Show when={data().messages.length} fallback={<p class="muted">{t("Noch keine Nachrichten.")}</p>}>
              <For each={data().messages}>
                {(msg) => (
                  <article class="message">
                    <header>
                      <strong>{msg.subject}</strong>
                      <span class="muted small">{String(msg.date).slice(0, 16).replace("T", " ")} · {msg.author_name}
                        <Show when={msg.mailed}> · {t("an %(n)s per E-Mail", { n: msg.mailed })}</Show></span>
                    </header>
                    <div class="body">{msg.body}</div>
                    <Show when={msg.can_delete}>
                      <form class="inline" data-id={msg.id} onSubmit={removeMessage}
                        data-confirm={t("Nachricht «%(subject)s» löschen?", { subject: msg.subject })}>
                        <button class="linkbtn small" disabled={removingMessage()}>{t("Löschen")}</button>
                      </form>
                    </Show>
                  </article>
                )}
              </For>
            </Show>
          </section>
        </div>

        <div>
          <section class="card">
            <h2>{t("Mitglieder (%(n)s)", { n: g().members.length })}</h2>
            <Show when={editable() && data().candidates} fallback={
              <ul class="plain">
                <For each={g().members} fallback={<li class="muted">{t("Noch keine Mitglieder.")}</li>}>
                  {(m) => <li>{m.name}<Show when={isLeader(m.id)}> <span class="badge">{t("Leitung")}</span></Show></li>}
                </For>
              </ul>
            }>
              {(candidates) => (
                <form onSubmit={saveMembers}>
                  <table class="tight members-pick">
                    <thead><tr><th>{t("Name")}</th><th class="c">{t("Mitglied")}</th><Show when={data().can_manage}><th class="c">{t("Leitung")}</th></Show></tr></thead>
                    <tbody>
                      <For each={candidates()}>
                        {(c) => (
                          <tr>
                            <td>{c.name}<Show when={!data().can_manage && isLeader(c.id)}> <span class="badge">{t("Leitung")}</span></Show></td>
                            <td class="c"><input type="checkbox" name="members" value={c.id} checked={isMember(c.id)}
                              aria-label={t("%(name)s ist Mitglied", { name: c.name })} /></td>
                            <Show when={data().can_manage}>
                              <td class="c"><input type="checkbox" name="leaders" value={c.id} checked={isLeader(c.id)}
                                aria-label={t("%(name)s leitet die Gruppe", { name: c.name })} /></td>
                            </Show>
                          </tr>
                        )}
                      </For>
                    </tbody>
                  </table>
                  <Show when={!data().can_manage}>
                    <p class="small muted">{t("Die Leitung bestimmt der Vorstand.")}</p>
                  </Show>
                  <div class="actions"><button class="btn primary" disabled={savingMembers()}>{t("Mitglieder speichern")}</button></div>
                </form>
              )}
            </Show>
            <Show when={g().auto}>
              <p class="small muted">{t("Diese Gruppe bildet sich automatisch aus der Mitgliederliste.")}</p>
            </Show>
            <Show when={has("addressbooks")}>
              <p class="small">
                <a href={`/api/address-books/groups/${key()}.vcf`} download>{t("Adressbuch der Gruppe herunterladen (.vcf)")}</a>
                <Show when={g().list_address}> · {t("Verteiler: %(address)s", { address: `${g().list_address}@${data().list_domain ?? "…"}` })}</Show>
              </p>
            </Show>
          </section>

          <Show when={has("twint") && !g().auto}><Attached group={key()} /></Show>

          <Show when={data().can_manage && !g().auto}>
            <section class="card">
              <h2>{t("Gruppe bearbeiten")}</h2>
              <form onSubmit={rename}>
                <label class="field"><span>{t("Name")}</span><input name="name" required defaultValue={g().name} /></label>
                <label class="field"><span>{t("Beschreibung")}</span><textarea name="description" rows={3} defaultValue={g().description ?? ""} /></label>
                <Show when={has("addressbooks")}>
                  <label class="field"><span>{t("Verteileradresse (Teil vor dem @, leer: keine)")}</span>
                    <input name="list_address" defaultValue={g().list_address ?? ""} placeholder={t("z.B. festkomitee")} maxlength={64} /></label>
                </Show>
                <button class="btn primary" disabled={renaming()}>{t("Speichern")}</button>
              </form>
              <form onSubmit={remove} data-confirm={t("Gruppe «%(name)s» löschen? Nachrichten und Termine verschwinden aus der App; die Versionsgeschichte behält sie.", { name: g().name })}>
                <div class="actions"><button class="btn danger-outline" disabled={removing()}>{t("Gruppe löschen")}</button></div>
              </form>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
