import { For, refresh, Show } from "solid-js";
import { useParams } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { useAction, useSubmit } from "../../components/ui";
import { ACCEPT, fileSize, fileUrl } from "./documents";
import { DocFields } from "./Documents";

/** /documents/:id: the document with all its versions; the board uploads a new one, changes or archives it. */
export default function Document() {
  const params = useParams<{ id: string }>();
  const id = () => params.id;
  const data = useData(() => api.get("/api/documents/{doc_id}", { doc_id: id() }));
  const doc = () => data().document;
  useTitle(() => doc().title);
  const board = () => can("documents.manage");
  const after = (message: string) => {
    flash(message);
    refresh(data);
  };
  const [save, saving] = useSubmit(async (form) => {
    const f = formData(form);
    after((await api.put("/api/documents/{doc_id}", { title: f.title, kind: f.kind, date: f.date, visibility: f.visibility },
      { doc_id: id() })).message);
  });
  const [upload, uploading] = useSubmit(async (form) => {
    after((await api.post("/api/documents/{doc_id}/versions", new FormData(form), { doc_id: id() })).message);
    form.reset();
  });
  const [archive, archiving] = useAction(async (archived: boolean) => {
    after((await api.put("/api/documents/{doc_id}", { archived }, { doc_id: id() })).message);
  }, (archived: boolean) => (archived ? t("%(title)s archivieren? Das Dokument und alle Fassungen bleiben erhalten.", { title: doc().title }) : ""));
  return (
    <>
      <div class="pagehead">
        <h1>{doc().title} <span class="muted mono">{doc().id}</span></h1>
        <div class="actions">
          <a class="btn primary" href={fileUrl(doc().id)} target="_blank" rel="noopener">{t("Aktuelle Fassung öffnen")}</a>
          <a class="btn" href="/documents">{t("← Dokumente")}</a>
        </div>
      </div>
      <div class="grid two">
        <div>
          <section class="card">
            <h2>{t("%(kind)s vom %(date)s", { kind: doc().kind_label, date: date(doc().date) })}
              <Show when={doc().statutes}> <span class="badge">{t("gültige Statuten")}</span></Show>
              <Show when={doc().archived}> <span class="badge">{t("archiviert %(date)s", { date: date(doc().archived) })}</span></Show></h2>
            <p class="muted small">{doc().visibility === "board" ? t("Nur für den Vorstand sichtbar.") : t("Für alle Mitglieder sichtbar.")}</p>
            <Show when={board() && !doc().archived}>
              <form class="form-grid" onSubmit={upload}>
                <label class="field wide"><span>{t("Neue Fassung")}</span><input type="file" name="file" accept={ACCEPT} required /></label>
                <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={doc().date} /></label>
                <label class="field"><span>{t("Bemerkung")}</span>
                  <input name="note" maxlength={300} placeholder={t("z.B. Revision an der GV")} /></label>
                <div class="actions wide"><button class="btn primary" disabled={uploading()}>{t("Neue Fassung hochladen")}</button></div>
              </form>
            </Show>
          </section>
          <section class="card flush">
            <table class="list">
              <thead><tr><th>{t("Fassung")}</th><th>{t("Datum")}</th><th>{t("Datei")}</th><th>{t("Hochgeladen")}</th><th>{t("Bemerkung")}</th></tr></thead>
              <tbody>
                <For each={data().versions}>
                  {(v) => (
                    <tr>
                      <td class="num">{v.n}</td>
                      <td>{date(v.date)}</td>
                      <td><a href={fileUrl(doc().id, v.n)} target="_blank" rel="noopener">{v.name}</a> <span class="muted small">{fileSize(v.size)}</span></td>
                      <td>{date(v.uploaded.slice(0, 10))} <span class="muted small">{v.by}</span></td>
                      <td>{v.note}</td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
          </section>
        </div>
        <div>
          <Show when={board()}>
            <section class="card">
              <h2>{t("Angaben")}</h2>
              <form class="form-grid" onSubmit={save}>
                <DocFields doc={doc()} kinds={data().kinds} visibilities={data().visibilities} />
                <div class="actions wide">
                  <button class="btn primary" disabled={saving()}>{t("Speichern")}</button>
                  <Show when={doc().archived} fallback={
                    <button type="button" class="btn danger-outline" disabled={archiving()} onClick={() => archive(true)}
                      title={t("Gilt nicht mehr, bleibt aber erhalten")}>{t("Archivieren")}</button>
                  }>
                    <button type="button" class="btn" disabled={archiving()} onClick={() => archive(false)}>{t("Wieder aufnehmen")}</button>
                  </Show>
                </div>
              </form>
            </section>
          </Show>
          <Show when={data().history.length}>
            <section class="card">
              <h2>{t("Änderungsprotokoll")}</h2>
              <ul class="plain small history">
                <For each={data().history}>
                  {(c) => <li><span class="mono">{String(c.date).slice(0, 16).replace("T", " ")}</span> {c.subject} <span class="muted">– {c.author}</span></li>}
                </For>
              </ul>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
