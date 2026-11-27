import { For, refresh, Show } from "solid-js";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { t } from "../../i18n";
import { user } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { stamp } from "./addressBooks";
import { connectionBody, found, mappingBody, options, reauthBody, statusLine, type Server } from "./davServer";

/** The administrator's password (and second factor) to confirm a change of the connection. */
function Confirm(props: { needsCode: boolean }) {
  return (
    <fieldset class="field"><legend>{t("Zur Bestätigung")}</legend>
      <input type="text" value={user()?.username ?? ""} autocomplete="username" aria-hidden="true" hidden />
      <label class="field"><span>{t("Dein Zäme-Passwort")}</span>
        <input type="password" name="current_password" autocomplete="current-password" required /></label>
      <Show when={props.needsCode}>
        <label class="field"><span>{t("Code aus der Authenticator-App")}</span>
          <input name="code" inputmode="numeric" autocomplete="one-time-code" required /></label>
      </Show>
    </fieldset>
  );
}

/** /admin/dav: connect a CalDAV/CardDAV server, test it, choose per group where its address book and calendar go. */
export default function DavServer() {
  useTitle(() => t("Kalender und Adressbücher"));
  const data = useData(() => api.get("/api/address-books/server"));
  const [save, saving] = useSubmit(async (form) => {
    flash((await api.put("/api/address-books/server", connectionBody(form))).message);
    form.reset();
    refresh(data);
  });
  const [remove, removing] = useSubmit(async (form) => {
    flash((await api.post("/api/address-books/server/remove", reauthBody(form))).message);
    refresh(data);
  });
  const [check, checking] = useSubmit(async () => {
    flash((await api.post("/api/address-books/server/check", {})).message);
    refresh(data);
  });
  const [reload, reloading] = useSubmit(async () => { refresh(data); });
  const [sync, syncing] = useSubmit(async () => {
    flash((await api.post("/api/address-books/sync", {})).message);
    refresh(data);
  });
  const [map, mapping] = useSubmit(async (form) => {
    flash((await api.put("/api/address-books/server/collections", mappingBody(form, data().groups))).message);
    refresh(data);
  });
  const conn = () => data().connection;
  const managed = () => !!conn()?.managed;
  return (
    <>
      <h1>{t("Kalender und Adressbücher")}</h1>
      <p class="muted">{t("Zäme schreibt die Adressbücher und Kalender der Gruppen auf einen CalDAV- und CardDAV-Server, zum Beispiel Nextcloud, Radicale, Baïkal, Stalwart oder mailbox.org. Von dort holen Telefon und Mailprogramm sie selbst. Nur in eine Richtung: Änderungen machst du in Zäme; was jemand auf dem Server ändert, überschreibt Zäme beim nächsten Abgleich.")}</p>
      <Show when={data().files_instead}>
        <p class="flash warn">{t("Auf diesem Server gehen Gruppen und Adressbücher in einen Ordner (Einstellung des Betreibers); ein verbundener Server bekommt nichts.")}</p>
      </Show>
      <div class="grid two">
        <section class="card">
          <h2>{t("Server")}</h2>
          <Show when={!managed()} fallback={
            <>
              <p class="small">{t("Diese Verbindung richtet der Hosting-Dienst ein. Du kannst hier wählen, welche Gruppen abgeglichen werden.")}</p>
              <dl class="kv">
                <dt>{t("Adresse")}</dt><dd class="mono">{conn()!.url}</dd>
                <dt>{t("Benutzername")}</dt><dd class="mono">{conn()!.username}</dd>
              </dl>
            </>
          }>
            <Show when={conn()?.password_problem === "key"}>
              <p class="flash warn small">{t("Das gespeicherte Passwort lässt sich nicht mehr lesen (der Schlüssel des Servers hat sich geändert). Bitte das Passwort neu eingeben.")}</p>
            </Show>
            <form onSubmit={save}>
              <label class="field"><span>{t("Adresse des Servers")}</span>
                <input name="url" type="url" defaultValue={conn()?.url ?? ""} placeholder="https://cloud.example.ch/remote.php/dav" required /></label>
              <p class="small muted">{t("Die Adresse des Servers oder deines Kontos darauf. Zäme sucht die Kalender und Adressbücher selbst. Nur https://.")}</p>
              <label class="field"><span>{t("Adresse für Adressbücher (nur wenn anders)")}</span>
                <input name="carddav_url" type="url" defaultValue={conn()?.carddav_url ?? ""} /></label>
              <label class="field"><span>{t("Benutzername")}</span>
                <input name="username" defaultValue={conn()?.username ?? ""} autocomplete="off" required /></label>
              <label class="field"><span>{t("Passwort oder App-Passwort")}</span>
                <input type="password" name="password" autocomplete="new-password"
                       placeholder={conn()?.password_set && conn()?.password_problem !== "key"
                         ? t("gesetzt am %(when)s – leer lassen zum Behalten", { when: stamp(conn()?.password_set_at) }) : ""} /></label>
              <p class="small muted">{t("Nimm ein App-Passwort, das nur für Zäme gilt (in Nextcloud: Einstellungen → Sicherheit). Dein Hauptpasswort steht dann nie in Zäme, und du kannst den Zugang auf dem Server jederzeit widerrufen. Zäme speichert das Passwort verschlüsselt und zeigt es nie mehr an.")}</p>
              <label class="check"><input type="checkbox" name="enabled" defaultChecked={conn()?.enabled ?? true} /> {t("Abgleich eingeschaltet")}</label>
              <label class="check"><input type="checkbox" name="auto_create" defaultChecked={conn()?.auto_create ?? true} /> {t("Für jede Gruppe ohne eigene Wahl ein Adressbuch und einen Kalender anlegen")}</label>
              <Confirm needsCode={data().needs_code} />
              <div class="actions"><button class="btn primary" disabled={saving()}>{t("Speichern")}</button></div>
            </form>
          </Show>
        </section>
        <div>
          <section class="card">
            <h2>{t("Verbindung")}</h2>
            <Show when={conn()} fallback={<p class="small muted">{t("Noch kein Server eingerichtet.")}</p>}>
              <Show when={data().check} fallback={<p class="small muted">{t("Noch nicht getestet.")}</p>}>
                {(c) => (
                  <>
                    <p class="small"><strong>{c().ok ? t("Verbindung in Ordnung") : t("Verbindung fehlgeschlagen")}</strong>
                      {" "}<span class="muted">{stamp(c().at)}</span></p>
                    <Show when={c().ok}><p class="small">{found(data().collections)}</p></Show>
                    <For each={c().errors}>{(e) => <p class="small flash warn">{e}</p>}</For>
                    <Show when={!c().current}><p class="small muted">{t("Dieser Test gilt noch für die vorherige Verbindung.")}</p></Show>
                  </>
                )}
              </Show>
              <Show when={data().check_pending}><p class="small muted">{t("Der Test wartet auf den Hintergrunddienst.")}</p></Show>
              <div class="actions">
                <form class="inline" onSubmit={check}><button class="btn small" disabled={checking()}>{t("Verbindung testen")}</button></form>
                <form class="inline" onSubmit={reload}><button class="btn small" disabled={reloading()}>{t("Aktualisieren")}</button></form>
              </div>
              <dl class="kv">
                <dt>{t("Letzter Abgleich")}</dt>
                <dd>{data().sync.at ? stamp(data().sync.at) : t("noch nie")}<Show when={data().sync.result}><br /><span class="muted">{data().sync.result}</span></Show></dd>
                <Show when={data().sync.error}><dt>{t("Fehler")}</dt><dd>{data().sync.error}</dd></Show>
              </dl>
              <Show when={data().sync.pending}><p class="small muted">{t("Ein Abgleich wartet auf den Hintergrunddienst.")}</p></Show>
              <form onSubmit={sync}><button class="btn small" disabled={syncing()}>{t("Jetzt abgleichen")}</button></form>
            </Show>
          </section>
          <Show when={conn() && !managed()}>
            <section class="card">
              <h2>{t("Verbindung entfernen")}</h2>
              <p class="small">{t("Zäme gleicht dann nichts mehr ab und vergisst das Passwort. Was schon auf dem Server ist, bleibt dort.")}</p>
              <form onSubmit={remove} data-confirm={t("Die Verbindung zum Server entfernen?")}>
                <Confirm needsCode={data().needs_code} />
                <div class="actions"><button class="btn danger" disabled={removing()}>{t("Entfernen")}</button></div>
              </form>
            </section>
          </Show>
        </div>
      </div>
      <Show when={conn()}>
        <section class="card flush">
          <h2 class="pad">{t("Pro Gruppe")}</h2>
          <form onSubmit={map}>
            <table class="list">
              <thead><tr><th>{t("Gruppe")}</th><th>{t("Adressbuch")}</th><th>{t("Kalender")}</th></tr></thead>
              <tbody>
                <For each={data().groups}>
                  {(g) => (
                    <tr>
                      <td>{g.name}<Show when={g.auto}> <span class="badge">{t("automatisch")}</span></Show></td>
                      <td>
                        <select name={`addressbook:${g.key}`} aria-label={t("Adressbuch")}>
                          <For each={options("addressbook", data().collections, g.addressbook)}>
                            {(o) => <option value={o.value} defaultSelected={o.value === g.addressbook}>{o.label}</option>}
                          </For>
                        </select>
                        <Show when={g.addressbook_status}><br /><span class="small muted">{statusLine(g.addressbook_status)}</span></Show>
                      </td>
                      <td>
                        <Show when={g.calendar_possible} fallback={<span class="muted">–</span>}>
                          <select name={`calendar:${g.key}`} aria-label={t("Kalender")}>
                            <For each={options("calendar", data().collections, g.calendar)}>
                              {(o) => <option value={o.value} defaultSelected={o.value === g.calendar}>{o.label}</option>}
                            </For>
                          </select>
                          <Show when={g.calendar_status}><br /><span class="small muted">{statusLine(g.calendar_status)}</span></Show>
                        </Show>
                      </td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
            <p class="small muted pad">{t("Zäme schreibt mit diesem einen Konto. Wer die Sammlungen sieht, regelst du auf dem Server mit Freigaben: das Adressbuch «Alle Mitglieder (Vorstand)» nur für den Vorstand. In den Adressbüchern der Gruppen stehen nur die Mitglieder, die ihre Kontaktdaten teilen.")}</p>
            <div class="actions pad"><button class="btn primary" disabled={mapping()}>{t("Speichern")}</button></div>
          </form>
        </section>
      </Show>
    </>
  );
}
