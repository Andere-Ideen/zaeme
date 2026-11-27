import { For, refresh, Show } from "solid-js";
import { api } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { lang, t } from "../i18n";
import { getMeta, user } from "../session";
import { useTitle } from "../title";
import { useAction, useSubmit } from "../components/ui";

export default function AdminUsers() {
  useTitle(() => t("Logins"));
  const data = useData(() => api.get("/api/admin/users"));
  const meta = useData(() => getMeta(lang()));
  const extraRoles = () => Object.entries(meta().roles).filter(([k]) => k !== "member");
  const [save, saving] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const username = String(fd.get("username"));
    const res = await api.put("/api/admin/users/{username}",
      { roles: fd.getAll("roles").map(String), active: fd.get("active") === "on" }, { username });
    flash(res.message);
    refresh(data);
  });
  const [resetTotp, resetting] = useAction(async (username: string) => {
    flash((await api.post("/api/admin/users/{username}/totp/reset", {}, { username })).message);
    refresh(data);
  }, (username) => t("Zwei-Faktor-Anmeldung von %(username)s zurücksetzen? Nur tun, wenn die Person Handy und Ersatzcodes verloren hat.", { username }));
  return (
    <>
      <h1>{t("Logins & Rollen")}</h1>
      <p class="muted">{t("Neue Logins werden auf der Seite des Mitglieds erstellt. Jedes Login hat mindestens die Rolle «Mitglied» (nur eigene Daten). Weitere Rollen geben zusätzliche Rechte.")}</p>
      <For each={data().users}>
        {(u, i) => <form id={`u-${i()}`} onSubmit={save}><input type="hidden" name="username" value={u.username} /></form>}
      </For>
      <div class="card flush">
        <table class="list">
          <thead>
            <tr><th>{t("Login")}</th><th>{t("Mitglied")}</th>
              <For each={extraRoles()}>{([, l]) => <th class="c">{l}</th>}</For>
              <th class="c">{t("Aktiv")}</th><th /></tr>
          </thead>
          <tbody>
            <For each={data().users}>
              {(u, i) => (
                <tr>
                  <td class="mono">{u.username}<Show when={!u.has_password}> <span class="badge">{t("Einladung offen")}</span></Show>
                    <Show when={u.totp}> <span class="badge" title={t("Zwei-Faktor-Anmeldung eingeschaltet")}>2FA</span>
                      {/* one's own goes off under "Passwort ändern", with a code */}
                      <Show when={u.username !== user()?.username}>
                        {" "}<button type="button" class="linkbtn small" disabled={resetting()} onClick={() => resetTotp(u.username)}>{t("2FA zurücksetzen")}</button></Show></Show></td>
                  <td><a href={`/members/${u.member_id}`}>{u.name || u.member_id}</a></td>
                  <For each={extraRoles()}>
                    {([k, l]) => <td class="c"><input form={`u-${i()}`} type="checkbox" name="roles" value={k} defaultChecked={u.roles.includes(k)} aria-label={l} /></td>}
                  </For>
                  <td class="c"><input form={`u-${i()}`} type="checkbox" name="active" defaultChecked={u.active} aria-label={t("Aktiv")} /></td>
                  <td><button form={`u-${i()}`} class="btn small" disabled={saving()}>{t("Speichern")}</button></td>
                </tr>
              )}
            </For>
          </tbody>
        </table>
      </div>
      <section class="card">
        <h2>{t("Was dürfen die Rollen?")}</h2>
        <table>
          <thead><tr><th>{t("Berechtigung")}</th><For each={Object.values(meta().roles)}>{(l) => <th class="c">{l}</th>}</For></tr></thead>
          <tbody>
            <tr><td>{t("Eigene Daten sehen und ändern, eigene Rechnungen")}</td><For each={Object.keys(meta().roles)}>{() => <td class="c">✓</td>}</For></tr>
            <For each={meta().permissions}>
              {(p) => <tr><td>{p.label}</td><For each={Object.keys(meta().roles)}>{(k) => <td class="c">{p.roles.includes(k) ? "✓" : ""}</td>}</For></tr>}
            </For>
          </tbody>
        </table>
      </section>
    </>
  );
}
