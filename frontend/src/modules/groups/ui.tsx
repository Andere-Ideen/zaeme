// Building blocks shared by the group, meeting and dates pages.
import { createSignal, For, Show, untrack } from "solid-js";
import type { Model } from "../../api";
import { t } from "../../i18n";
import { date } from "../../format";
import { ANSWERS, formatWhen, REPEATS, repeatText, type Slot, splitDateTime, STATUSES } from "./meetings";

/** A meeting's status as a badge (planned meetings need none). */
export function MeetingBadge(props: { status: string }) {
  return (
    <Show when={props.status !== "planned"}>
      <span class={["badge", `m-${props.status}`]}>{t(STATUSES[props.status] ?? props.status)}</span>
    </Show>
  );
}

export function AnswerBadge(props: { answer: string | null | undefined }) {
  const a = () => props.answer ?? "";
  return <span class={["badge", `a-${a() || "open"}`]}>{t(ANSWERS[a()] ?? a())}</span>;
}

/** When a meeting takes place, or that its date is still being polled. */
/** What When needs of a meeting (a full one, or the short one in the group list). */
interface WhenMeeting {
  status?: string; start: string | null; end: string | null; options?: unknown[];
  next?: { start: string; end: string } | null; repeat?: { freq: string; until: string } | null;
}

/** A series shows its next date and how it repeats. */
export function When(props: { meeting: WhenMeeting }) {
  const at = () => props.meeting.next ?? props.meeting;
  return (
    <Show when={props.meeting.status !== "poll"} fallback={<span class="muted">{t("Datum offen (%(n)s Vorschläge)", { n: props.meeting.options?.length ?? 0 })}</span>}>
      <span class="num">{formatWhen(at().start, at().end)}</span>
      <Show when={repeatText(props.meeting.repeat)}>{(text) => <span class="muted small"> ({text()})</span>}</Show>
    </Show>
  );
}

/**
 * Title, place, agenda and one or more date rows (date, start, end). One row is a fixed date,
 * several rows are a date poll. Read with meetingBody(new FormData(form)).
 */
export function MeetingFields(props: { meeting?: Model<"Meeting">; mail: boolean; poll?: boolean }) {
  const m = () => props.meeting ?? { title: "", location: "", agenda: "" };
  // a snapshot to start from: the parent remounts the fields when the meeting changes
  const initial: (Slot & { id?: string })[] = untrack(() => {
    const mt = props.meeting;
    if (!mt) return [{ start: "", end: "" }];
    return mt.status === "poll" ? mt.options.map((o) => ({ id: o.id, start: o.start, end: o.end ?? "" }))
      : [{ start: mt.start ?? "", end: mt.end ?? "" }];
  });
  let next = 0;
  const [rows, setRows] = createSignal(initial.map((s) => ({ key: next++, slot: s })));
  const add = () => setRows((r) => [...r, { key: next++, slot: { start: "", end: "" } as Slot & { id?: string } }]);
  const remove = (key: number) => setRows((r) => (r.length > 1 ? r.filter((x) => x.key !== key) : r));
  return (
    <>
      <label class="field"><span>{t("Titel")}</span>
        <input name="title" required defaultValue={m().title ?? ""} placeholder={t("z.B. Probe, Sitzung, Höck")} /></label>
      <fieldset class="dates">
        <legend>{rows().length > 1 ? t("Terminvorschläge (die Gruppe stimmt ab)") : t("Datum und Zeit")}</legend>
        <For each={rows()}>
          {(row) => (
            <div class="daterow">
              <input type="hidden" name="option_id" value={row.slot.id ?? ""} />
              <label><span>{t("Datum")}</span>
                <input type="date" name="day" required={rows().length === 1} defaultValue={splitDateTime(row.slot.start).date} /></label>
              <label><span>{t("Beginn")}</span>
                <input type="time" name="start_time" required={rows().length === 1} defaultValue={splitDateTime(row.slot.start).time} /></label>
              <label><span>{t("Ende")}</span>
                <input type="time" name="end_time" defaultValue={splitDateTime(row.slot.end).time} /></label>
              <Show when={rows().length > 1}>
                <button type="button" class="btn small" title={t("Datum entfernen")} aria-label={t("Datum entfernen")}
                  onClick={() => remove(row.key)}>×</button>
              </Show>
            </div>
          )}
        </For>
        <Show when={props.poll ?? true}>
          <button type="button" class="btn small" onClick={add}>{t("+ weiteres Datum (Terminumfrage)")}</button>
        </Show>
      </fieldset>
      <Show when={rows().length === 1}>
        <RepeatFields repeat={props.meeting?.repeat ?? null} />
      </Show>
      <label class="field"><span>{t("Treffpunkt")}</span>
        <input name="location" defaultValue={m().location ?? ""} placeholder={t("z.B. Vereinslokal, Saal")} /></label>
      <label class="field"><span>{t("Traktanden / Programm")}</span>
        <textarea name="agenda" rows={4} defaultValue={m().agenda ?? ""} /></label>
      <Show when={props.mail}>
        <label class="check"><input type="checkbox" name="email" checked /> {t("Auch per E-Mail an die Gruppe senden")}</label>
      </Show>
    </>
  );
}

/** How a fixed date repeats: weekly, every two weeks, monthly; until when; which dates are left out. */
function RepeatFields(props: { repeat: Model<"Repeat"> | null }) {
  const [freq, setFreq] = createSignal(untrack(() => props.repeat?.freq ?? ""));
  return (
    <fieldset class="dates">
      <legend>{t("Wiederholung")}</legend>
      <div class="daterow">
        <label><span>{t("Wiederholen")}</span>
          <select name="freq" onChange={(e) => setFreq(e.currentTarget.value)}>
            <For each={Object.entries(REPEATS)}>{([k, label]) => <option value={k} selected={freq() === k}>{t(label)}</option>}</For>
          </select></label>
        <Show when={freq()}>
          <label><span>{t("bis")}</span>
            <input type="date" name="until" required defaultValue={props.repeat?.until ?? ""} /></label>
        </Show>
      </div>
      <Show when={freq()}>
        <label class="field"><span>{t("Fällt aus am (Daten mit Komma getrennt)")}</span>
          <input name="skip" defaultValue={(props.repeat?.skip ?? []).map(date).join(", ")} placeholder={t("z.B. 24.12.2026, 31.12.2026")} /></label>
      </Show>
    </fieldset>
  );
}
