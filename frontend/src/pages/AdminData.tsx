import { For, refresh, Show } from "solid-js";
import { api, formData } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { t } from "../i18n";
import { useTitle } from "../title";
import { useAction, useSubmit } from "../components/ui";

export default function AdminData() {
  useTitle(() => t("Daten & Backup"));
  const data = useData(() => api.get("/api/admin/data"));
  const run = (action: "verify" | "push" | "pull") => useAction(async () => {
    const res = await api.post(`/api/admin/data/${action}` as const);
    flash(res.message, "ok" in res && !res.ok ? "error" : "ok");
    refresh(data);
  });
  const [verify, verifying] = run("verify");
  const [push, pushing] = run("push");
  const [pull, pulling] = run("pull");
  const [saveRemote, savingRemote] = useSubmit(async (form) => {
    const f = formData(form);
    const res = await api.put("/api/admin/data/remote", { remote: f.remote ?? "", auto_push: f.auto_push === "on" });
    flash(res.message);
    refresh(data);
  });
  const stamp = (d: string) => String(d).slice(0, 16).replace("T", " ");
  return (
    <>
      <h1>{t("Daten & Backup")}</h1>
      <div class="grid two">
        <div>
          <section class="card">
            <h2>{t("Datenverzeichnis")}</h2>
            <p class="mono small">{data().path}</p>
            <p>{t("Alle Daten sind Textdateien in einem git-Repository. Jede Änderung ist ein Commit mit Autor und Zeitstempel.")}
              <Show when={data().dirty}> <span class="badge s-ueberfaellig">{t("nicht versionierte Änderungen")}</span></Show></p>
            <div class="actions">
              <a class="btn primary" href="/api/admin/data/backup.bundle" download>{t("Komplett-Backup herunterladen (.bundle)")}</a>
              <button class="btn" type="button" onClick={verify} disabled={verifying()}>{t("Integrität prüfen")}</button>
            </div>
            <p class="muted small">{t("Wiederherstellen:")} <code>git clone zaeme-backup-….bundle {t("vereinsdaten")}</code></p>
          </section>
          <section class="card">
            <h2>{t("Privates git-Remote")}</h2>
            <Show when={data().push_error}>
              <div class="flash error">{t("Letzter automatischer Push fehlgeschlagen: %(error)s", { error: data().push_error })}</div>
            </Show>
            <Show when={data().can_configure}>
              <form onSubmit={saveRemote}>
                <label class="field"><span>{t("Remote-URL (z.B. git@github.com:verein/daten.git)")}</span>
                  <input name="remote" defaultValue={data().remote} /></label>
                <label class="check"><input type="checkbox" name="auto_push" defaultChecked={data().auto_push} /> {t("Nach jeder Änderung automatisch pushen")}</label>
                <button class="btn" disabled={savingRemote()}>{t("Speichern")}</button>
              </form>
            </Show>
            <Show when={data().remote}>
              <div class="actions">
                <button class="btn" type="button" onClick={push} disabled={pushing()}>Push</button>
                <button class="btn" type="button" onClick={pull} disabled={pulling()}>Pull</button>
              </div>
            </Show>
            <p class="muted small">{t("Nur private Repositories verwenden – es sind Personendaten (DSG). Zugriff am besten mit einem Deploy-Key des Servers.")}</p>
          </section>
          <Show when={data().jobs.pending.length || data().jobs.failed.length}>
            <section class="card">
              <h2>{t("Hintergrundaufgaben")}</h2>
              <ul class="plain small">
                <For each={data().jobs.pending}>
                  {(j) => <li><span class="mono">{j.kind}</span> <span class="muted">{t("wartet")}{j.attempts ? ` · ${t("Versuch %(n)s", { n: j.attempts + 1 })}` : ""}</span>
                    <Show when={j.error}> <span class="neg">{j.error}</span></Show></li>}
                </For>
                <For each={data().jobs.failed}>
                  {(j) => <li><span class="mono">{j.kind}</span> <span class="badge s-ueberfaellig">{t("fehlgeschlagen")}</span> <span class="muted">{j.error}</span></li>}
                </For>
              </ul>
            </section>
          </Show>
          <Show when={data().tags.length}>
            <section class="card">
              <h2>{t("Abschlüsse (git-Tags)")}</h2>
              <ul class="plain mono small"><For each={data().tags}>{(tag: string) => <li>{tag}</li>}</For></ul>
            </section>
          </Show>
        </div>
        <section class="card">
          <h2>{t("Änderungsprotokoll")}</h2>
          <ul class="plain small history">
            <For each={data().history}>
              {(h) => <li><span class="mono muted">{h.sha.slice(0, 8)}</span> <span class="mono">{stamp(h.date)}</span> {h.subject} <span class="muted">– {h.author}</span></li>}
            </For>
          </ul>
        </section>
      </div>
    </>
  );
}
