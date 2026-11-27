import { For, refresh, Show } from "solid-js";
import { api, formData, url } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { lang, t } from "../../i18n";
import { ANSWERS, bestOptions, formatWhen, meetingBody, tally, weekday } from "./meetings";
import { getMeta, user } from "../../session";
import { useBodyClass, useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { AnswerBadge, MeetingBadge, MeetingFields, When } from "./ui";

/** One meeting or date poll: details, my answer, everybody's answers, poll table, attendance list. */
export default function Meeting(props: { params: { key?: string; id?: string } }) {
  useBodyClass("meeting-page");
  const key = () => encodeURIComponent(props.params.key ?? "");
  const id = () => encodeURIComponent(props.params.id ?? "");
  const at = () => ({ key: props.params.key ?? "", meeting_id: props.params.id ?? "" });
  const data = useData(() => api.get("/api/groups/{key}/meetings/{meeting_id}", at()));
  const meta = useData(() => getMeta(lang()));
  useTitle(() => data().meeting.title);
  const m = () => data().meeting;
  const isPoll = () => m().status === "poll";
  const isCancelled = () => m().status === "cancelled";
  const canAnswer = () => !!data().can_answer && !isCancelled();
  const me = () => user()?.member_id ?? "";
  const myAnswer = () => data().my_reply?.answer ?? "";
  const counts = () => tally(m().options ?? [], data().votes ?? []);
  const best = () => bestOptions(m().options ?? [], data().votes ?? []);
  // my row in the poll table: from the votes, or an empty one when I have not voted yet
  const pollRows = () => {
    const votes = data().votes ?? [];
    if (!canAnswer() || votes.some((v) => v.member_id === me())) return votes;
    return [...votes, { member_id: me(), name: user()?.name ?? "", options: data().my_votes ?? [] }];
  };

  const [reply, replying] = useSubmit(async (form) => {
    const f = formData(form);
    const res = await api.post("/api/groups/{key}/meetings/{meeting_id}/reply", { answer: f.answer ?? "", note: f.note ?? "" }, at());
    flash(res.message);
    refresh(data);
  });
  const [vote, voting] = useSubmit(async (form) => {
    const res = await api.post("/api/groups/{key}/meetings/{meeting_id}/vote", { options: new FormData(form).getAll("options").map(String) }, at());
    flash(res.message);
    refresh(data);
  });
  const [decide, deciding] = useSubmit(async (form, submitter) => {
    const f = formData(form);
    const option = (submitter as HTMLButtonElement | null)?.value ?? "";
    const res = await api.post("/api/groups/{key}/meetings/{meeting_id}/decide", { option, email: f.email === "on" }, at());
    flash(res.message);
    refresh(data);
  });
  const [edit, editing] = useSubmit(async (form) => {
    const res = await api.put("/api/groups/{key}/meetings/{meeting_id}", meetingBody(new FormData(form)), at());
    flash(res.message);
    refresh(data);
  });
  const [cancel, cancelling] = useSubmit(async (form) => {
    const res = await api.post("/api/groups/{key}/meetings/{meeting_id}/cancel", { email: formData(form).email === "on" }, at());
    flash(res.message);
    refresh(data);
  });

  return (
    <>
      <div class="pagehead noprint">
        <h1>{m().title} <MeetingBadge status={m().status} /></h1>
        <div class="actions">
          <Show when={!isPoll()}>
            <a class="btn" href={url("/api/groups/{key}/meetings/{meeting_id}.ics", at())} download={`${props.params.id}.ics`}>{t("In den Kalender")}</a>
          </Show>
          <Show when={!isPoll() && !isCancelled()}>
            <button class="btn" type="button" onClick={() => window.print()}>{t("Präsenzliste drucken")}</button>
          </Show>
          <a class="btn" href={`/groups/${key()}`}>{t("← %(group)s", { group: data().group.name })}</a>
        </div>
      </div>
      <div class="grid two noprint">
        <div>
          <section class="card">
            <dl class="kv">
              <dt>{t("Gruppe")}</dt><dd><a href={`/groups/${key()}`}>{data().group.name}</a></dd>
              <dt>{t("Wann")}</dt>
              <dd class={{ struck: isCancelled() }}><Show when={!isPoll()}>{weekday(m().next?.start ?? m().start, lang())} </Show><When meeting={m()} /></dd>
              <Show when={m().location}><dt>{t("Treffpunkt")}</dt><dd>{m().location}</dd></Show>
              <Show when={isCancelled()}><dt>{t("Status")}</dt><dd>{t("Dieser Termin ist abgesagt.")}</dd></Show>
            </dl>
            <Show when={m().agenda}>
              <h3>{t("Traktanden / Programm")}</h3>
              <div class="body">{m().agenda}</div>
            </Show>
          </section>

          <Show when={isPoll()}>
            <section class="card flush">
              <form id="vote" onSubmit={vote} />
              <form id="decide" onSubmit={decide} data-confirm={t("Diesen Termin festlegen? Die Gruppe wird eingeladen.")} />
              <table class="list poll">
                <thead>
                  <tr><th>{t("Terminumfrage")}</th>
                    <For each={m().options}>
                      {(o) => <th class={{ c: true, best: best().includes(o.id) }}>{weekday(o.start, lang())}<br />{formatWhen(o.start, o.end)}</th>}
                    </For>
                  </tr>
                </thead>
                <tbody>
                  <For each={pollRows()} fallback={<tr><td colspan={(m().options?.length ?? 0) + 1} class="muted">{t("Noch keine Stimmen.")}</td></tr>}>
                    {(v) => (
                      <tr class={{ mine: v.member_id === me() }}>
                        <td>{v.name}</td>
                        <For each={m().options}>
                          {(o) => (
                            <td class="c">
                              <Show when={v.member_id === me() && canAnswer()} fallback={v.options.includes(o.id) ? "✓" : ""}>
                                <input type="checkbox" form="vote" name="options" value={o.id} checked={(data().my_votes ?? v.options).includes(o.id)}
                                  aria-label={formatWhen(o.start, o.end)} />
                              </Show>
                            </td>
                          )}
                        </For>
                      </tr>
                    )}
                  </For>
                </tbody>
                <tfoot>
                  <tr class="sum"><td>{t("Zusagen")}</td>
                    <For each={m().options}>{(o) => <td class="c num">{counts()[o.id] ?? 0}</td>}</For>
                  </tr>
                  <Show when={data().can_lead}>
                    <tr><td>{t("Termin festlegen")}</td>
                      <For each={m().options}>
                        {(o) => <td class="c"><button class="btn small" form="decide" name="option" value={o.id} disabled={deciding()}>{t("Wählen")}</button></td>}
                      </For>
                    </tr>
                  </Show>
                </tfoot>
              </table>
              <div class="pollfoot">
                <Show when={canAnswer()}>
                  <button class="btn primary" form="vote" disabled={voting()}>{t("Meine Auswahl speichern")}</button>
                </Show>
                <Show when={data().can_lead && meta().mail}>
                  <label class="check"><input type="checkbox" name="email" form="decide" checked /> {t("Einladung auch per E-Mail senden")}</label>
                </Show>
              </div>
            </section>
          </Show>

          <Show when={!isPoll()}>
            <section class="card">
              <h2>{t("Antworten")}</h2>
              <div class="stats four">
                <div><strong>{data().counts.yes}</strong><span>{t("Ja")}</span></div>
                <div><strong>{data().counts.maybe}</strong><span>{t("Vielleicht")}</span></div>
                <div><strong>{data().counts.no}</strong><span>{t("Nein")}</span></div>
                <div><strong>{data().counts.open}</strong><span>{t("Offen")}</span></div>
              </div>
              <table class="tight">
                <tbody>
                  <For each={data().replies} fallback={<tr><td class="muted">{t("Noch keine Antworten.")}</td></tr>}>
                    {(r) => <tr><td>{r.name}</td><td><AnswerBadge answer={r.answer} /></td><td class="small muted">{r.note}</td></tr>}
                  </For>
                </tbody>
              </table>
            </section>
          </Show>
        </div>

        <div>
          <Show when={canAnswer() && !isPoll()}>
            <section class="card">
              <h2>{t("Meine Antwort")}</h2>
              <form onSubmit={reply}>
                <div class="answers">
                  <For each={["yes", "maybe", "no"]}>
                    {(a) => <label class={["check", `a-${a}`]}><input type="radio" name="answer" value={a} required defaultChecked={myAnswer() === a} /> {t(ANSWERS[a])}</label>}
                  </For>
                </div>
                <label class="field"><span>{t("Bemerkung (optional)")}</span>
                  <input name="note" defaultValue={data().my_reply?.note ?? ""} placeholder={t("z.B. komme später")} /></label>
                <button class="btn primary" disabled={replying()}>{t("Antwort speichern")}</button>
              </form>
            </section>
          </Show>

          <Show when={data().can_lead && !isCancelled()}>
            <section class="card">
              <h2>{isPoll() ? t("Umfrage bearbeiten") : t("Termin bearbeiten")}</h2>
              <details>
                <summary>{t("Angaben ändern")}</summary>
                <form onSubmit={edit}>
                  {/* a new form after every change (sequence, status), so no stale date rows stay */}
                  <For each={[`${m().sequence}-${m().status}`]}>
                    {() => <MeetingFields meeting={m()} mail={meta().mail} poll={isPoll()} />}
                  </For>
                  <div class="actions"><button class="btn primary" disabled={editing()}>{t("Speichern")}</button></div>
                </form>
              </details>
              <form onSubmit={cancel} data-confirm={t("Termin «%(title)s» absagen?", { title: m().title })}>
                <Show when={meta().mail}>
                  <label class="check"><input type="checkbox" name="email" checked /> {t("Absage auch per E-Mail senden")}</label>
                </Show>
                <div class="actions"><button class="btn danger-outline" disabled={cancelling()}>{isPoll() ? t("Umfrage absagen") : t("Termin absagen")}</button></div>
              </form>
            </section>
          </Show>
        </div>
      </div>

      <Show when={!isPoll() && !isCancelled()}>
        <section class="card attendance">
          <header class="sheet-head">
            <div><h2>{t("Präsenzliste")}</h2><strong>{data().group.name}: {m().title}</strong></div>
            <div class="r">{weekday(m().next?.start ?? m().start, lang())} <When meeting={m()} /><Show when={m().location}><br />{m().location}</Show></div>
          </header>
          <table>
            <thead><tr><th>{t("Name")}</th><th>{t("Antwort")}</th><th class="signature">{t("Unterschrift")}</th></tr></thead>
            <tbody>
              <For each={data().replies}>
                {(r) => <tr><td>{r.name}</td><td>{t(ANSWERS[r.answer ?? ""] ?? r.answer)}</td><td class="signature" /></tr>}
              </For>
              <For each={[1, 2, 3]}>{() => <tr class="blank"><td /><td /><td class="signature" /></tr>}</For>
            </tbody>
          </table>
        </section>
      </Show>
    </>
  );
}
