import { For, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { lang, t } from "../../i18n";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { formatWhen, weekday } from "../groups/meetings";
import { ANSWERS, basicsFromForm } from "./assembly";
import { AssemblyBadge, BasicsFields } from "./ui";

/** The general assemblies (members: those they were invited to; the board also those in planning). */
export default function Assemblies() {
  useTitle(() => t("Generalversammlung"));
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/assemblies"));
  const [create, creating] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/assemblies", { ...basicsFromForm(fd), template: fd.get("template") === "on" });
    const target = `/assembly/${encodeURIComponent(res.assembly.id)}`;
    flash(res.message, "ok", target);
    navigate(target);
  });
  return (
    <>
      <div class="pagehead"><h1>{t("Generalversammlung")}</h1></div>
      <div class="grid two-1">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Wann")}</th><th>{t("Versammlung")}</th><th>{t("Status")}</th><th>{t("Ich")}</th></tr></thead>
            <tbody>
              <For each={data().assemblies} fallback={<tr><td colspan={4} class="muted">{t("Noch keine Versammlungen.")}</td></tr>}>
                {(a) => (
                  <tr>
                    <td class="num">{weekday(a.start, lang())} {formatWhen(a.start, a.end)}</td>
                    <td><a href={`/assembly/${encodeURIComponent(a.id)}`}><strong>{a.title}</strong></a>
                      <div class="small muted">{a.kind_label}<Show when={a.location}> · {a.location}</Show></div></td>
                    <td><AssemblyBadge status={a.status} label={a.status_label} /></td>
                    <td><Show when={a.my_answer} fallback={<span class="muted">–</span>}>
                      <span class={["badge", `a-${a.my_answer}`]}>{t(ANSWERS[a.my_answer ?? ""] ?? "")}</span>
                    </Show></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <div>
          <Show when={data().can_manage} fallback={
            <section class="card"><p class="muted">{t("Der Vorstand lädt alle Mitglieder rechtzeitig mit den Traktanden ein. Hier meldest du dich an oder ab, und nach der Versammlung findest du die Beschlüsse und das Protokoll.")}</p></section>
          }>
            <section class="card">
              <h2>{t("Versammlung planen")}</h2>
              <form id="new-assembly" onSubmit={create}>
                <BasicsFields kinds={data().kinds} />
                <label class="check"><input type="checkbox" name="template" checked /> {t("Mit den üblichen Traktanden einer ordentlichen GV beginnen")}</label>
                <div class="actions"><button class="btn primary" disabled={creating()}>{t("Anlegen")}</button></div>
              </form>
              <p class="muted small">{t("Die Mitglieder sehen die Versammlung erst, wenn du sie einlädst. Einladungsfrist laut Einstellungen: %(n)s Tage.", { n: data().notice_days })}</p>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
