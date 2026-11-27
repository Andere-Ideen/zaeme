import { For, refresh, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date } from "../../format";
import { t } from "../../i18n";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { describeFilter, fromSearch, readFilter, toSearch, type FilterSearch } from "./filter";

/** E-mail to a filtered member list: pick by status, category and group, see who gets it, send. */
export default function Circular() {
  useTitle(() => t("Rundschreiben"));
  const [search, setSearch] = useSearchParams<FilterSearch>();
  const filter = () => fromSearch(search);
  const data = useData(() => api.get("/api/mail/circulars"));
  const preview = useData(() => {
    const f = filter();
    return api.get("/api/mail/recipients", { status: f.statuses.join(","), category: f.categories.join(","), group: f.group });
  });
  const statuses = () => (filter().statuses.length ? filter().statuses : data().default_statuses);
  const count = () => preview().recipients.length;
  const names = (rows: { name: string }[]) => rows.map((r) => r.name).join(", ");
  const changeFilter = (e: Event) => setSearch(toSearch(readFilter(e.currentTarget as HTMLFormElement)));
  const [send, sending] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const f = filter();
    const res = await api.post("/api/mail/circulars", {
      subject: String(fd.get("subject") ?? ""), body: String(fd.get("body") ?? ""),
      statuses: f.statuses, categories: f.categories, group: f.group,
    });
    flash(res.message);
    form.reset();
    refresh(data);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{t("Rundschreiben")}</h1>
        <div class="actions"><a class="btn" href="/members">{t("Zur Mitgliederliste")}</a></div>
      </div>
      <div class="grid two-1">
        <div>
          <section class="card">
            <h2>{t("Empfänger auswählen")}</h2>
            <form id="filter" onChange={changeFilter} onSubmit={(e) => e.preventDefault()}>
              <fieldset class="choices">
                <legend>{t("Status")}</legend>
                <For each={data().statuses}>
                  {(s) => <label class="check"><input type="checkbox" name="status" value={s.key} checked={statuses().includes(s.key)} /> {s.label}</label>}
                </For>
              </fieldset>
              <fieldset class="choices">
                <legend>{t("Kategorie (keine ausgewählt: alle)")}</legend>
                <For each={data().categories}>
                  {(c) => <label class="check"><input type="checkbox" name="category" value={c.key} checked={filter().categories.includes(c.key)} /> {c.label}</label>}
                </For>
              </fieldset>
              <Show when={data().groups.length}>
                <label class="field"><span>{t("Gruppe")}</span>
                  <select name="group">
                    <option value="">{t("Alle Gruppen")}</option>
                    <For each={data().groups}>{(g) => <option value={g.key} selected={filter().group === g.key}>{g.name}</option>}</For>
                  </select>
                </label>
              </Show>
            </form>
          </section>
          <section class="card">
            <h2>{t("Rundschreiben verfassen")}</h2>
            <form id="circular" onSubmit={send} data-confirm={t("Rundschreiben an %(n)s Mitglieder senden?", { n: count() })}>
              <label class="field"><span>{t("Betreff")}</span><input name="subject" maxlength={200} required /></label>
              <label class="field"><span>{t("Nachricht")}</span><textarea name="body" rows={10} maxlength={20000} required /></label>
              <p class="small muted">{t("Jede E-Mail endet mit einem Hinweis, wie man Rundschreiben unter «Meine Daten» abbestellt. Antworten gehen an die E-Mail-Adresse des Vereins.")}</p>
              <button class="btn primary" disabled={sending() || count() === 0}>{t("An %(n)s Mitglieder senden", { n: count() })}</button>
            </form>
          </section>
        </div>
        <div>
          <section class="card recipients">
            <h2>{t("Empfänger")}</h2>
            <p><strong>{t("%(n)s Mitglieder erhalten die E-Mail.", { n: count() })}</strong></p>
            <Show when={count()}>
              <details><summary>{t("Namen anzeigen")}</summary><p class="small">{names(preview().recipients)}</p></details>
            </Show>
            <Show when={preview().without_email.length}>
              <h3>{t("Ohne E-Mail-Adresse (%(n)s)", { n: preview().without_email.length })}</h3>
              <p class="small without-email">{names(preview().without_email)}</p>
              <p class="small muted">{t("Sie erhalten das Rundschreiben nicht. Wenn nötig, schick ihnen einen Brief.")}</p>
            </Show>
            <Show when={preview().opted_out.length}>
              <h3>{t("Rundschreiben abbestellt (%(n)s)", { n: preview().opted_out.length })}</h3>
              <p class="small opted-out">{names(preview().opted_out)}</p>
            </Show>
          </section>
          <section class="card">
            <h2>{t("Versandt")}</h2>
            <ul class="plain small sent">
              <For each={data().circulars} fallback={<li class="muted">{t("Noch keine Rundschreiben versandt.")}</li>}>
                {(c) => (
                  <li>
                    <strong>{c.subject}</strong><br />
                    {date(c.date)} · {c.user} · {t("%(n)s Empfänger, %(done)s zugestellt", { n: c.recipients, done: c.delivered })}<br />
                    <span class="muted">{describeFilter(c.filter, data())}</span>
                  </li>
                )}
              </For>
            </ul>
          </section>
        </div>
      </div>
    </>
  );
}
