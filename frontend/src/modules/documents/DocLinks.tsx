import { For, Show } from "solid-js";
import { date } from "../../format";
import { t } from "../../i18n";
import { fileUrl, type Doc } from "./documents";

/** A short list of documents (on "My data" and the dashboard): title, kind and date, a link to the file. */
export function DocLinks(props: { docs: Doc[] }) {
  return (
    <ul class="plain doc-links">
      <For each={props.docs}>
        {(d) => (
          <li><a href={`/documents/${encodeURIComponent(d.id)}`}>{d.title}</a>
            <Show when={d.statutes}> <span class="badge">{t("gültig")}</span></Show>
            {" "}<span class="muted small">{d.kind_label} · {date(d.date)}</span>
            {" "}<a class="small" href={fileUrl(d.id)} target="_blank" rel="noopener" title={d.name}>{t("Öffnen")}</a></li>
        )}
      </For>
    </ul>
  );
}
