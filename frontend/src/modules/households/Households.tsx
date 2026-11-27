import { createSignal, For, Show } from "solid-js";
import { useNavigate, useSearchParams } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { byState, candidates, memberNames, suggestName } from "./households";

/** /households: every household with its members; the board creates new ones (?member= preselects one). */
export default function Households() {
  useTitle(() => t("Haushalte"));
  const navigate = useNavigate();
  const [search] = useSearchParams<{ member: string }>();
  const data = useData(() => api.get("/api/households"));
  const members = useData(() => (can("members.write") ? api.get("/api/members") : Promise.resolve({ rows: [] })));
  const free = () => candidates(members().rows, data().rows);
  const [chosen, setChosen] = createSignal(() => search.member ?? "");   // follows ?member=, set by the select
  const person = () => free().find((m) => m.id === (chosen() || free()[0]?.id));
  const [create, creating] = useSubmit(async (form) => {
    const f = formData(form);
    const res = await api.post("/api/households", { name: f.name, members: [f.member] });
    const target = `/households/${res.household.id}`;
    flash(res.message, "ok", target);
    navigate(target);
  });
  const rows = () => byState(data().rows);
  return (
    <>
      <div class="pagehead">
        <h1>{t("Haushalte")} <span class="muted">({rows().current.length})</span></h1>
        <a class="btn" href="/members">{t("← Mitglieder")}</a>
      </div>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Haushalt")}</th><th>{t("Kontaktperson")}</th><th>{t("Mitglieder")}</th></tr></thead>
            <tbody>
              <For each={rows().current} fallback={<tr><td colspan={3} class="muted">{t("Noch keine Haushalte.")}</td></tr>}>
                {(h) => (
                  <tr>
                    <td><a href={`/households/${h.id}`}>{h.name}</a></td>
                    <td>{h.contact_name || "–"}</td>
                    <td>{memberNames(h)}</td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
          <Show when={rows().dissolved.length}>
            <details>
              <summary>{t("Aufgelöste Haushalte (%(n)s)", { n: rows().dissolved.length })}</summary>
              <ul class="plain small">
                <For each={rows().dissolved}>{(h) => <li><a href={`/households/${h.id}`}>{h.name}</a></li>}</For>
              </ul>
            </details>
          </Show>
        </section>
        <div>
          <Show when={can("members.write")}>
            <section class="card">
              <h2>{t("Neuer Haushalt")}</h2>
              <Show when={free().length} fallback={<p class="muted">{t("Alle aktuellen Mitglieder gehören schon zu einem Haushalt.")}</p>}>
                <form class="form-grid" onSubmit={create}>
                  <label class="field wide"><span>{t("Kontaktperson (erhält die Rechnung)")}</span>
                    <select name="member" required onChange={(e) => setChosen(e.currentTarget.value)}>
                      <For each={free()}>{(m) => <option value={m.id} selected={m.id === chosen()}>{m.name} ({m.id})</option>}</For>
                    </select></label>
                  <label class="field wide"><span>{t("Name")}</span>
                    <input name="name" required maxlength={100} defaultValue={suggestName(person())} /></label>
                  <p class="muted small wide">{t("Weitere Mitglieder fügst du danach auf der Seite des Haushalts hinzu.")}</p>
                  <div class="actions wide"><button class="btn primary" disabled={creating()}>{t("Haushalt erfassen")}</button></div>
                </form>
              </Show>
            </section>
          </Show>
          <section class="card">
            <h2>{t("So funktionieren Haushalte")}</h2>
            <p class="small">{t("Mitglieder eines Haushalts (z.B. eine Familie) erhalten beim Verrechnen der Mitgliederbeiträge eine gemeinsame Rechnung an die Kontaktperson. Ein Beitrag einer Kategorie «pro Haushalt» zählt dabei nur einmal, andere Beiträge pro Mitglied.")}</p>
            <Show when={can("settings.manage")}>
              <p class="small"><a href="/admin/settings">{t("Kategorien mit Haushaltsbeitrag in den Einstellungen festlegen")}</a></p>
            </Show>
          </section>
        </div>
      </div>
    </>
  );
}
