import { For, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, formData, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { t } from "../../i18n";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { When } from "./ui";

/** The user's groups (all groups for those who manage them) and the form for a new group. */
export default function Groups() {
  useTitle(() => t("Gruppen"));
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/groups"));
  const [create, creating] = useSubmit(async (form) => {
    const f = formData(form);
    const body: Model<"GroupIn"> = { name: f.name ?? "", description: f.description ?? "" };
    if (f.key?.trim()) body.key = f.key.trim();
    const res = await api.post("/api/groups", body);
    const target = `/groups/${encodeURIComponent(res.group.key)}`;
    flash(res.message, "ok", target);
    navigate(target);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{t("Gruppen")}</h1>
        <a class="btn" href="/dates">{t("Alle Termine")}</a>
      </div>
      <div class="grid two-1">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Gruppe")}</th><th class="r">{t("Mitglieder")}</th><th>{t("Ich")}</th><th>{t("Nächster Termin")}</th></tr></thead>
            <tbody>
              <For each={data().groups} fallback={<tr><td colspan={4} class="muted">{t("Du bist noch in keiner Gruppe.")}</td></tr>}>
                {(g) => (
                  <tr>
                    <td><a href={`/groups/${encodeURIComponent(g.key)}`}><strong>{g.name}</strong></a>
                      <Show when={g.auto}> <span class="badge">{t("automatisch")}</span></Show>
                      <Show when={g.description}><div class="small muted">{g.description}</div></Show></td>
                    <td class="r num">{g.member_count}</td>
                    <td>{g.leader ? t("Leitung") : g.member ? t("Mitglied") : "–"}</td>
                    <td><Show when={g.next_meeting} fallback={<span class="muted">–</span>}>
                      {(m) => <a href={`/groups/${encodeURIComponent(g.key)}/meetings/${encodeURIComponent(m().id)}`}><When meeting={m()} /> · {m().title}</a>}
                    </Show></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <div>
          <Show when={data().can_manage}>
            <section class="card">
              <h2>{t("Neue Gruppe")}</h2>
              <form onSubmit={create}>
                <label class="field"><span>{t("Name")}</span><input name="name" required placeholder={t("z.B. Chor, Junioren, OK Sommerfest")} /></label>
                <label class="field"><span>{t("Kürzel (optional, für die Adresse)")}</span>
                  <input name="key" pattern="[a-z0-9][a-z0-9\-]{1,39}" placeholder={t("wird aus dem Namen gebildet")} /></label>
                <label class="field"><span>{t("Beschreibung")}</span><textarea name="description" rows={3} /></label>
                <button class="btn primary" disabled={creating()}>{t("Gruppe erstellen")}</button>
              </form>
            </section>
          </Show>
          <section class="card">
            <h2>{t("So funktionieren Gruppen")}</h2>
            <p class="small muted">{t("Gruppenleiter·innen schreiben der Gruppe, planen Termine und machen Terminumfragen. Mitglieder lesen die Nachrichten, sagen zu oder ab und abonnieren ihre Termine im eigenen Kalender.")}</p>
            <p class="small muted">{t("Die automatischen Gruppen (alle Mitglieder, Vorstand, Kategorien) bilden sich von selbst aus der Mitgliederliste.")}</p>
          </section>
        </div>
      </div>
    </>
  );
}
