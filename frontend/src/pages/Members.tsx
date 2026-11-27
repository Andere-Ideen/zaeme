import { For, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, formData, url } from "../api";
import { useData } from "../data";
import { date } from "../format";
import { lang, t } from "../i18n";
import { can, getMeta, has } from "../session";
import { useTitle } from "../title";
import { applyFilter } from "../components/ui";

export default function Members() {
  useTitle(() => t("Mitglieder"));
  const [search, setSearch] = useSearchParams<{ q: string; status: string; category: string }>();
  const status = () => search.status ?? "current";
  const data = useData(() => api.get("/api/members", { q: search.q, status: status() || "all", category: search.category }));
  const meta = useData(() => getMeta(lang()));
  // the same selection on the circular page: "current" is its default, nobody mails the deceased;
  // a text search can't be carried over, so the button is hidden then (and for the deceased)
  const mailStatus = () => {
    if (status() === "current") return undefined;
    if (status()) return status();
    return Object.keys(meta().statuses).filter((k) => k !== "deceased" && k !== "external").join(",");   // external people only when picked
  };
  const filter = (e: SubmitEvent) => {
    e.preventDefault();
    const f = formData(e.currentTarget as HTMLFormElement);
    setSearch({ q: f.q || undefined, status: f.status === "current" ? undefined : f.status, category: f.category || undefined });
  };
  return (
    <>
      <div class="pagehead">
        <h1>{t("Mitglieder")} <span class="muted">({data().rows.length})</span></h1>
        <div class="actions">
          <Show when={can("members.write")}><a class="btn primary" href="/members/new">{t("+ Mitglied erfassen")}</a></Show>
          <Show when={has("households")}><a class="btn" href="/households">{t("Haushalte")}</a></Show>
          <Show when={has("inventory")}><a class="btn" href="/inventory">{t("Inventar")}</a></Show>
          <Show when={has("mail") && can("mail.send") && !search.q && status() !== "deceased"}>
            <a class="btn" href={url("/members/mail", { status: mailStatus(), category: search.category })}>{t("E-Mail an diese Auswahl")}</a>
          </Show>
          <a class="btn" href="/api/members/export.csv" download>{t("CSV exportieren")}</a>
        </div>
      </div>
      <form class="filters card" onSubmit={filter}>
        <input type="search" name="q" defaultValue={search.q ?? ""} placeholder={t("Suchen: Name, Ort, E-Mail, Nr.")} />
        <select name="status" onChange={applyFilter}>
          <option value="current" selected={status() === "current"}>{t("Aktuelle Mitglieder")}</option>
          <option value="" selected={status() === ""}>{t("Alle")}</option>
          <For each={Object.entries(meta().statuses)}>{([k, l]) => <option value={k} selected={status() === k}>{l}</option>}</For>
        </select>
        <select name="category" onChange={applyFilter}>
          <option value="">{t("Alle Kategorien")}</option>
          <For each={meta().categories}>{(c) => <option value={c.key} selected={search.category === c.key}>{c.label}</option>}</For>
        </select>
        <button class="btn">{t("Filtern")}</button>
      </form>
      <div class="card flush">
        <table class="list">
          <thead><tr><th>{t("Nr.")}</th><th>{t("Name")}</th><th>{t("Ort")}</th><th>{t("E-Mail")}</th><th>{t("Kategorie")}</th><th>{t("Status")}</th><th>{t("Login")}</th></tr></thead>
          <tbody>
            <For each={data().rows} fallback={<tr><td colspan={7} class="muted">{t("Keine Mitglieder gefunden.")}</td></tr>}>
              {(m) => (
                <tr>
                  <td class="mono">{m.id}</td>
                  <td><a href={`/members/${m.id}`}>{m.last_name} {m.first_name}</a><Show when={m.function}> <span class="badge">{m.function}</span></Show></td>
                  <td>{m.postcode} {m.city}</td>
                  <td>{m.email}</td>
                  <td>{m.category_label}</td>
                  <td>{m.status_label}<Show when={m.left && m.status !== "active"}> <span class="muted small">{date(m.left)}</span></Show></td>
                  <td>{m.login ?? "–"}</td>
                </tr>
              )}
            </For>
          </tbody>
        </table>
      </div>
    </>
  );
}
