import { createSignal, For, refresh, Show } from "solid-js";
import { api } from "../../api";
import { useData } from "../../data";
import { flash, flashError } from "../../flash";
import { date } from "../../format";
import { t } from "../../i18n";
import { useTitle } from "../../title";
import { useAction, useSubmit } from "../../components/ui";
import { example, maxExpiry, stamp, stateLabel, tokenBody, type Token } from "./tokens";

/** /tokens: read-only API tokens of the own login (all logins' for an admin): create, list, revoke. */
export default function Tokens() {
  useTitle(() => t("API-Tokens"));
  const data = useData(() => api.get("/api/tokens"));
  const [created, setCreated] = createSignal<{ secret: string; scope: string[] } | null>(null);
  const [create, creating] = useSubmit(async (form) => {
    const res = await api.post("/api/tokens", tokenBody(form));
    setCreated({ secret: res.secret, scope: res.token.scope.map((s) => s.key) });
    flash(res.message);
    form.reset();
    refresh(data);
  });
  const [revoke, revoking] = useAction(async (tok: Token) => {
    flash((await api.del("/api/tokens/{token_id}", { token_id: tok.id })).message);
    refresh(data);
  }, (tok) => t("Token «%(name)s» widerrufen? Programme, die es benutzen, erhalten danach keine Daten mehr.", { name: tok.name }));
  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      flash(t("Token kopiert."));
    } catch (err) {
      flashError(err);
    }
  };
  return (
    <>
      <h1>{t("API-Tokens")}</h1>
      <p class="muted">{t("Mit einem Token liest ein anderes Programm (Tabelle, Skript, Website) Daten aus Zäme, ohne Passwort: nur lesen, nur die gewählten Bereiche und nur bis zum Ablaufdatum. Es kann nie mehr als dein Login und gilt nur, solange dein Login diese Rechte hat.")}</p>
      <Show when={created()}>
        {(c) => (
          <div class="flash ok">
            {t("Dein neues Token (nur jetzt sichtbar, wie ein Passwort behandeln):")}<br />
            <input class="copy" readonly value={c().secret} aria-label={t("Token")} onFocus={(e) => e.currentTarget.select()} />
            <div class="actions">
              <button class="btn small" type="button" onClick={() => copy(c().secret)}>{t("Kopieren")}</button>
              <button class="btn small" type="button" onClick={() => setCreated(null)}>{t("Ausblenden")}</button>
            </div>
            <p class="small">{t("Beispiel:")} <code>{example(location.origin, c().secret, c().scope)}</code></p>
          </div>
        )}
      </Show>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead>
              <tr><th>{t("Name")}</th><Show when={data().all}><th>{t("Login")}</th></Show><th>{t("Darf lesen")}</th>
                <th>{t("Gültig bis")}</th><th>{t("Zuletzt benutzt")}</th><th /></tr>
            </thead>
            <tbody>
              <For each={data().rows} fallback={<tr><td colspan={data().all ? 6 : 5} class="muted">{t("Noch keine Tokens.")}</td></tr>}>
                {(tok) => (
                  <tr>
                    <td>{tok.name} <span class="muted small mono">{tok.id}</span>
                      <Show when={tok.state !== "active"}> <span class="badge">{stateLabel(tok.state)}</span></Show>
                      <br /><span class="muted small">{t("erstellt %(when)s", { when: stamp(tok.created) })}</span></td>
                    <Show when={data().all}><td>{tok.by}<Show when={tok.by !== tok.user}> <span class="muted small mono">{tok.user}</span></Show></td></Show>
                    <td>{tok.scope.map((s) => s.label).join(", ")}</td>
                    <td>{date(tok.expires)}</td>
                    <td>{tok.last_used ? stamp(tok.last_used) : <span class="muted">{t("nie")}</span>}</td>
                    <td><button type="button" class="btn small" disabled={revoking()} onClick={() => revoke(tok)}>{t("Token widerrufen")}</button></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <div>
          <section class="card">
            <h2>{t("Neues Token")}</h2>
            <Show when={data().scopes.length} fallback={<p class="muted">{t("Dein Login hat keine Leserechte, die ein Token erhalten könnte.")}</p>}>
              <form class="form-grid" onSubmit={create}>
                <label class="field wide"><span>{t("Name")}</span>
                  <input name="name" required maxlength={60} placeholder={t("z.B. Mitgliederliste für die Website")} /></label>
                <fieldset class="field wide"><legend>{t("Darf lesen")}</legend>
                  <For each={data().scopes}>
                    {(s) => <label class="check"><input type="checkbox" name="scope" value={s.key} /> {s.label}</label>}
                  </For>
                </fieldset>
                <label class="field"><span>{t("Gültig bis")}</span>
                  <input type="date" name="expires" required defaultValue={data().default_expires} max={maxExpiry(data().max_days)} /></label>
                <div class="actions wide"><button class="btn primary" disabled={creating()}>{t("Token erstellen")}</button></div>
              </form>
            </Show>
          </section>
          <section class="card">
            <h2>{t("So funktionieren Tokens")}</h2>
            <p class="small">{t("Das Programm schickt das Token bei jeder Abfrage im Kopf «Authorization: Bearer …» mit. Es kann nur lesen: Ändern, Buchen oder Löschen ist mit einem Token nie möglich. Erstellen und Widerrufen stehen im Protokoll des Vereins; das Token selbst speichert Zäme nicht, nur einen Fingerabdruck davon.")}</p>
            <p class="small">{t("Ein neues Passwort, eine Änderung der Zwei-Faktor-Anmeldung, der Verlust der Rolle oder ein ausgeschaltetes Login beenden die Tokens des Logins für immer. Abgelaufene und beendete Tokens zählen nicht zur Höchstzahl.")}</p>
            <Show when={data().all}><p class="small">{t("Als Administrator/in siehst du die Tokens aller Logins und kannst jedes widerrufen.")}</p></Show>
          </section>
        </div>
      </div>
    </>
  );
}
