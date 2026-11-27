import { For, refresh, Show } from "solid-js";
import { useParams } from "@solidjs/router";
import { api, formData, url } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date } from "../../format";
import { lang, t } from "../../i18n";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { weekday } from "../groups/meetings";
import { ANSWERS } from "./assembly";
import { AgendaEditor, AttendanceCard, BasicsCard, CancelCard, DecisionForm, InviteCard, MinutesCard } from "./Board";
import { AssemblyBadge, ResultBadge, Votes } from "./ui";

/**
 * One general assembly. Members: when and where, the agenda, signing up or sending apologies,
 * the decisions and the approved minutes. The board also plans, invites, records attendance and
 * decisions and writes the minutes (Board.tsx).
 */
export default function Assembly() {
  const params = useParams<{ id: string }>();
  const at = () => ({ assembly_id: params.id ?? "" });
  const data = useData(() => api.get("/api/assemblies/{assembly_id}", at()));
  const a = () => data().assembly;
  useTitle(() => a().title);
  const done = () => refresh(data);
  const open = () => a().status === "planned" || a().status === "invited";
  const board = () => data().can_manage;
  const recording = () => board() && a().status === "invited" && a().held;
  const decided = () => a().agenda.some((i) => i.decision);

  const [reply, replying] = useSubmit(async (form) => {
    const f = formData(form);
    const res = await api.post("/api/assemblies/{assembly_id}/reply", { answer: f.answer ?? "", note: f.note ?? "" }, at());
    flash(res.message);
    done();
  });

  return (
    <>
      <div class="pagehead">
        <h1>{a().title} <AssemblyBadge status={a().status} label={a().status_label} /></h1>
        <div class="actions">
          <a class="btn" href={url("/api/assemblies/{assembly_id}/calendar.ics", at())} download={`${a().id}.ics`}>{t("In den Kalender")}</a>
          <Show when={!board()}>
            <a class="btn" href={url("/api/assemblies/{assembly_id}/invitation.pdf", at())} target="_blank" rel="noopener">{t("Einladung (PDF)")}</a>
          </Show>
          <a class="btn" href="/assembly">{t("Alle Versammlungen")}</a>
        </div>
      </div>
      <div class="grid two">
        <div>
          <section class="card">
            <dl class="kv">
              <dt>{t("Art")}</dt><dd>{a().kind_label}</dd>
              <dt>{t("Wann")}</dt><dd class={{ struck: a().status === "cancelled" }}>{weekday(a().start, lang())} {a().when}</dd>
              <Show when={a().location}><dt>{t("Versammlungsort")}</dt><dd>{a().location}</dd></Show>
              <Show when={a().invited}><dt>{t("Eingeladen am")}</dt><dd>{date(a().invited?.slice(0, 10))}</dd></Show>
              <Show when={a().minutes_approved}><dt>{t("Protokoll genehmigt")}</dt><dd>{date(a().minutes_approved)}</dd></Show>
            </dl>
            <Show when={a().note}><div class="body">{a().note}</div></Show>
            <Show when={a().status === "cancelled"}><p class="flash warn">{t("Diese Versammlung ist abgesagt.")}</p></Show>
            <Show when={board() && open()}><BasicsCard data={data()} done={done} /></Show>
          </section>

          <section class="card">
            <h2>{t("Traktanden")}</h2>
            <Show when={board() && open() && !a().held} fallback={
              <ol class="agenda">
                <For each={a().agenda} fallback={<li class="muted">{t("Noch keine Traktanden.")}</li>}>
                  {(it) => (
                    <li>
                      <strong>{it.title}</strong> <Show when={it.kind !== "info"}><span class="badge">{it.kind_label}</span></Show>
                      <Show when={board() && it.kind !== "info" && !it.announced}>
                        {" "}<span class="badge warn" title={t("Stand nicht in der Einladung: kein Beschluss möglich (Art. 67 Abs. 3 ZGB)")}>{t("nicht eingeladen")}</span>
                      </Show>
                      <Show when={it.text}><div class="body small">{it.text}</div></Show>
                      <Show when={it.decision}>
                        {(d) => (
                          <div class="decision">
                            <ResultBadge result={d().result} label={d().result_label} />
                            <Show when={d().text}> <span>{d().text}</span></Show>{" "}
                            <Votes yes={d().yes} no={d().no} abstain={d().abstain} />
                            <Show when={d().note}><div class="small muted">{d().note}</div></Show>
                          </div>
                        )}
                      </Show>
                      <Show when={recording() && it.kind !== "info" && it.announced}>
                        <DecisionForm data={data()} item={it} done={done} />
                      </Show>
                    </li>
                  )}
                </For>
              </ol>
            }>
              {/* a new editor after each save (sequence), so no stale rows stay */}
              <For each={[a().sequence]}>{() => <AgendaEditor data={data()} done={done} />}</For>
            </Show>
          </section>

          <Show when={data().minutes && !recording()}>
            <section class="card">
              <h2>{t("Protokoll")}</h2>
              <div class="body minutes">{data().minutes}</div>
              <div class="actions">
                <a class="btn" href={url("/api/assemblies/{assembly_id}/minutes.pdf", at())} target="_blank" rel="noopener">{t("Protokoll (PDF)")}</a>
              </div>
            </section>
          </Show>
        </div>

        <div>
          <Show when={data().can_reply}>
            <section class="card">
              <h2>{t("Meine Anmeldung")}</h2>
              <form id="reply" onSubmit={reply}>
                <div class="answers">
                  <For each={Object.entries(ANSWERS)}>
                    {([k, l]) => <label class={["check", `a-${k}`]}><input type="radio" name="answer" value={k} required defaultChecked={data().my_reply?.answer === k} /> {t(l)}</label>}
                  </For>
                </div>
                <label class="field"><span>{t("Bemerkung (optional)")}</span>
                  <input name="note" maxlength={500} defaultValue={data().my_reply?.note ?? ""} /></label>
                <button class="btn primary" disabled={replying()}>{t("Speichern")}</button>
              </form>
            </section>
          </Show>

          <section class="card">
            <h2>{t("Teilnahme")}</h2>
            <div class="stats four">
              <div><strong>{data().counts.voters}</strong><span>{t("Stimmberechtigte")}</span></div>
              <div><strong>{data().counts.yes}</strong><span>{t("angemeldet")}</span></div>
              <div><strong>{data().counts.no}</strong><span>{t("entschuldigt")}</span></div>
              <div><strong>{data().counts.present}</strong><span>{t("anwesend")}</span></div>
            </div>
            <Show when={data().counts.guests}><p class="small muted">{t("Dazu %(n)s Gäste ohne Stimmrecht.", { n: data().counts.guests })}</p></Show>
          </section>

          <Show when={board()}>
            <Show when={a().status !== "cancelled"}><InviteCard data={data()} done={done} /></Show>
            <Show when={recording()}>
              <AttendanceCard data={data()} done={done} />
              <MinutesCard data={data()} done={done} />
            </Show>
            <Show when={board() && open() && !decided()}>
              <section class="card"><h2>{t("Absagen")}</h2><CancelCard data={data()} done={done} /></section>
            </Show>
          </Show>
        </div>
      </div>
    </>
  );
}
