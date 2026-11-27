import { For, Show } from "solid-js";
import { useNavigate, useSearchParams } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, today } from "../../format";
import { t } from "../../i18n";
import { can, has } from "../../session";
import { useTitle } from "../../title";
import { applyFilter, useSubmit } from "../../components/ui";
import { ACCEPT, assemblyDocUrl, fileSize, fileUrl, filterDocs, SHOW, type Show as State } from "./documents";

/** Title, kind, date and visibility of a document: for a new one and on the document's page. */
export function DocFields(props: { doc?: { title: string; kind: string; date: string; visibility: string };
  kinds: Record<string, string>; visibilities: Record<string, string>; readonly?: boolean }) {
  return (
    <>
      <label class="field wide"><span>{t("Titel")}</span>
        <input name="title" required maxlength={150} defaultValue={props.doc?.title ?? ""} readonly={props.readonly}
          placeholder={t("z.B. Statuten")} /></label>
      <label class="field"><span>{t("Art")}</span>
        <select name="kind" disabled={props.readonly}>
          <For each={Object.entries(props.kinds)}>
            {([k, label]) => <option value={k} defaultSelected={(props.doc?.kind ?? "statutes") === k}>{label}</option>}
          </For>
        </select></label>
      <label class="field"><span>{t("Datum")}</span>
        <input type="date" name="date" required defaultValue={props.doc?.date ?? today()} readonly={props.readonly} /></label>
      <label class="field wide"><span>{t("Sichtbar für")}</span>
        <select name="visibility" disabled={props.readonly}>
          <For each={Object.entries(props.visibilities)}>
            {([k, label]) => <option value={k} defaultSelected={(props.doc?.visibility ?? "board") === k}>{label}</option>}
          </For>
        </select></label>
    </>
  );
}

/** /documents: statutes, regulations, minutes; members see those shown to all, the board uploads. */
export default function Documents() {
  useTitle(() => t("Dokumente"));
  const navigate = useNavigate();
  const [search, setSearch] = useSearchParams<{ q: string; kind: string; show: string }>();
  const data = useData(() => api.get("/api/documents"));
  const show = () => (SHOW.some(([k]) => k === search.show) ? search.show : "") as State;
  const rows = () => filterDocs(data().rows, search.q, search.kind, show());
  const board = () => can("documents.manage");
  const filter = (e: SubmitEvent) => {
    e.preventDefault();
    const f = formData(e.currentTarget as HTMLFormElement);
    setSearch({ q: f.q || undefined, kind: f.kind || undefined, show: f.show || undefined });
  };
  const [upload, uploading] = useSubmit(async (form) => {
    const res = await api.post("/api/documents", new FormData(form));
    const target = `/documents/${res.document.id}`;
    flash(res.message, "ok", target);
    navigate(target);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{t("Dokumente")} <span class="muted">({rows().length})</span></h1>
        <Show when={data().statutes}>
          {(id) => <div class="actions"><a class="btn" href={fileUrl(id())} target="_blank" rel="noopener">{t("Aktuelle Statuten")}</a></div>}
        </Show>
      </div>
      <form class="filters card" onSubmit={filter}>
        <input type="search" name="q" defaultValue={search.q ?? ""} placeholder={t("Suchen: Titel, Dateiname")} />
        <select name="kind" aria-label={t("Art")} onChange={applyFilter}>
          <option value="">{t("Alle Arten")}</option>
          <For each={Object.entries(data().kinds)}>{([k, label]) => <option value={k} selected={search.kind === k}>{label}</option>}</For>
        </select>
        <select name="show" aria-label={t("Status")} onChange={applyFilter}>
          <For each={SHOW}>{([k, label]) => <option value={k} selected={show() === k}>{t(label)}</option>}</For>
        </select>
        <button class="btn">{t("Filtern")}</button>
      </form>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Titel")}</th><th>{t("Art")}</th><th>{t("Datum")}</th><th>{t("Fassung")}</th><th /></tr></thead>
            <tbody>
              <For each={rows()} fallback={<tr><td colspan={5} class="muted">{t("Keine Dokumente gefunden.")}</td></tr>}>
                {(d) => (
                  <tr>
                    <td><a href={`/documents/${d.id}`}>{d.title}</a>
                      <Show when={d.statutes}> <span class="badge">{t("gültig")}</span></Show>
                      <Show when={board() && d.visibility === "board"}> <span class="badge">{t("nur Vorstand")}</span></Show></td>
                    <td>{d.kind_label}</td>
                    <td>{date(d.date)}</td>
                    <td class="num">{d.version}</td>
                    <td class="r"><a href={fileUrl(d.id)} target="_blank" rel="noopener" title={d.name}>{t("Öffnen")}</a>
                      {" "}<span class="muted small">{fileSize(d.size)}</span></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <div>
          <Show when={has("assembly") && data().assembly.length}>
            <section class="card flush" id="assembly-documents">
              <h2 class="pad">{t("Generalversammlungen")}</h2>
              <table class="list">
                <tbody>
                  <For each={data().assembly}>
                    {(d) => (
                      <tr>
                        <td><a href={`/assembly/${encodeURIComponent(d.assembly)}`}>{d.title}</a></td>
                        <td>{d.label}<Show when={d.draft}> <span class="badge warn">{t("Entwurf")}</span></Show></td>
                        <td>{date(d.date)}</td>
                        <td class="r"><a href={assemblyDocUrl(d)} target="_blank" rel="noopener" title={d.name}>{t("Öffnen")}</a></td>
                      </tr>
                    )}
                  </For>
                </tbody>
              </table>
              <p class="muted small pad">{t("Einladungen, wie sie verschickt wurden, und die Protokolle; geändert werden sie bei der Versammlung.")}</p>
            </section>
          </Show>
          <Show when={board()}>
            <section class="card">
              <h2>{t("Dokument ablegen")}</h2>
              <form class="form-grid" onSubmit={upload}>
                <DocFields kinds={data().kinds} visibilities={data().visibilities} />
                <label class="field wide"><span>{t("Datei")}</span><input type="file" name="file" accept={ACCEPT} required /></label>
                <label class="field wide"><span>{t("Bemerkung")}</span>
                  <input name="note" maxlength={300} placeholder={t("z.B. beschlossen an der GV")} /></label>
                <div class="actions wide"><button class="btn primary" disabled={uploading()}>{t("Hochladen")}</button></div>
              </form>
            </section>
          </Show>
          <section class="card">
            <h2>{t("So funktionieren die Dokumente")}</h2>
            <p class="small">{board()
              ? t("Statuten, Reglemente, Protokolle und Jahresberichte des Vereins. Eine neue Fassung lädst du auf der Seite des Dokuments hoch; die früheren bleiben mit Datum und Person erhalten. «Nur Vorstand» sehen nur Vorstand und Admins, die übrigen alle Mitglieder. Was nicht mehr gilt, wird archiviert statt gelöscht.")
              : t("Statuten, Reglemente, Protokolle und Jahresberichte, die der Vorstand für alle Mitglieder abgelegt hat. Frühere Fassungen findest du auf der Seite des Dokuments.")}</p>
          </section>
        </div>
      </div>
    </>
  );
}
