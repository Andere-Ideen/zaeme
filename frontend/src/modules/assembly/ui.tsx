// Building blocks of the general assembly pages.
import { For, Show } from "solid-js";
import { t } from "../../i18n";
import { splitDateTime } from "../groups/meetings";
import type { Assembly } from "./assembly";

export function AssemblyBadge(props: { status: string; label: string }) {
  return <span class={["badge", `ga-${props.status}`]}>{props.label}</span>;
}

export function ResultBadge(props: { result: string; label: string }) {
  return <span class={["badge", `r-${props.result}`]}>{props.label}</span>;
}

/** Title, kind, date and times, place and notes of an assembly; read with basicsFromForm(). */
export function BasicsFields(props: { kinds: Record<string, string>; assembly?: Assembly }) {
  const a = () => props.assembly;
  const start = () => splitDateTime(a()?.start), end = () => splitDateTime(a()?.end);
  return (
    <>
      <label class="field"><span>{t("Titel")}</span>
        <input name="title" required maxlength={200} defaultValue={a()?.title ?? ""} placeholder={t("z.B. Generalversammlung 2027")} /></label>
      <label class="field"><span>{t("Art")}</span>
        <select name="kind">
          <For each={Object.entries(props.kinds)}>{([k, l]) => <option value={k} defaultSelected={(a()?.kind ?? "ordinary") === k}>{l}</option>}</For>
        </select></label>
      <div class="daterow">
        <label><span>{t("Datum")}</span><input type="date" name="day" required defaultValue={start().date} /></label>
        <label><span>{t("Beginn")}</span><input type="time" name="start_time" required defaultValue={start().time} /></label>
        <label><span>{t("Ende")}</span><input type="time" name="end_time" defaultValue={end().time} /></label>
      </div>
      <label class="field"><span>{t("Versammlungsort")}</span>
        <input name="location" maxlength={200} defaultValue={a()?.location ?? ""} placeholder={t("z.B. Restaurant Krone, Saal")} /></label>
      <label class="field"><span>{t("Hinweise in der Einladung (optional)")}</span>
        <textarea name="note" rows={3} maxlength={2000} defaultValue={a()?.note ?? ""}
          placeholder={t("z.B. Anträge bis 1. März an den Vorstand. Anschliessend Nachtessen.")} /></label>
    </>
  );
}

/** "Ja 20 · Nein 1 · Enthaltungen 2" of a decision with counted votes. */
export function Votes(props: { yes: number | null; no: number | null; abstain: number | null }) {
  return (
    <Show when={props.yes !== null}>
      <span class="small muted">{t("Ja %(yes)s · Nein %(no)s · Enthaltungen %(abstain)s", { yes: props.yes, no: props.no, abstain: props.abstain })}</span>
    </Show>
  );
}
