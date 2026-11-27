import { For, Show } from "solid-js";
import { useNavigate, useSearchParams } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money } from "../../format";
import { lang, t } from "../../i18n";
import { can, getMeta } from "../../session";
import { useTitle } from "../../title";
import { applyFilter, useSubmit } from "../../components/ui";
import { filterItems, itemBody, SHOW, type Item, type Show as State } from "./inventory";

/** The item's fields, for a new item and on the item's page (`categories`: those in use, offered in a list). */
export function ItemFields(props: { item?: Item; categories: string[]; readonly?: boolean }) {
  const v = (k: "name" | "category" | "serial" | "location" | "notes") => props.item?.[k] ?? "";
  const meta = useData(() => getMeta(lang()));   // the association's currency, not always CHF
  return (
    <>
      <label class="field wide"><span>{t("Bezeichnung")}</span>
        <input name="name" required maxlength={100} defaultValue={v("name")} readonly={props.readonly} /></label>
      <label class="field"><span>{t("Kategorie")}</span>
        <input name="category" maxlength={50} list="inventory-categories" defaultValue={v("category")} readonly={props.readonly}
          placeholder={t("z.B. Instrumente")} />
        <datalist id="inventory-categories"><For each={props.categories}>{(c) => <option value={c} />}</For></datalist></label>
      <label class="field"><span>{t("Seriennummer")}</span>
        <input name="serial" maxlength={100} defaultValue={v("serial")} readonly={props.readonly} /></label>
      <label class="field"><span>{t("Wert (%(currency)s)", { currency: meta().currency })}</span>
        <input name="value" inputmode="decimal" defaultValue={props.item?.value ?? ""} readonly={props.readonly} /></label>
      <label class="field"><span>{t("Standort")}</span>
        <input name="location" maxlength={100} defaultValue={v("location")} readonly={props.readonly} /></label>
      <label class="field wide"><span>{t("Bemerkungen")}</span>
        <textarea name="notes" rows={2} maxlength={2000} readonly={props.readonly} defaultValue={v("notes")} /></label>
    </>
  );
}

/** /inventory: everything the association owns, who has it; the board enters new items. */
export default function Inventory() {
  useTitle(() => t("Inventar"));
  const navigate = useNavigate();
  const [search, setSearch] = useSearchParams<{ q: string; category: string; show: string }>();
  const data = useData(() => api.get("/api/inventory"));
  const show = () => (SHOW.some(([k]) => k === search.show) ? search.show : "") as State;
  const rows = () => filterItems(data().rows, search.q, search.category, show());
  const filter = (e: SubmitEvent) => {
    e.preventDefault();
    const f = formData(e.currentTarget as HTMLFormElement);
    setSearch({ q: f.q || undefined, category: f.category || undefined, show: f.show || undefined });
  };
  const [create, creating] = useSubmit(async (form) => {
    const res = await api.post("/api/inventory", itemBody(formData(form)));
    const target = `/inventory/${res.item.id}`;
    flash(res.message, "ok", target);
    navigate(target);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{t("Inventar")} <span class="muted">({rows().length})</span></h1>
        <div class="actions">
          <a class="btn" href="/api/inventory/export.csv" download>{t("CSV exportieren")}</a>
          <a class="btn" href="/members">{t("← Mitglieder")}</a>
        </div>
      </div>
      <form class="filters card" onSubmit={filter}>
        <input type="search" name="q" defaultValue={search.q ?? ""} placeholder={t("Suchen: Bezeichnung, Seriennummer, Standort, Mitglied")} />
        <select name="category" aria-label={t("Kategorie")} onChange={applyFilter}>
          <option value="">{t("Alle Kategorien")}</option>
          <For each={data().categories}>{(c) => <option value={c} selected={search.category === c}>{c}</option>}</For>
        </select>
        <select name="show" aria-label={t("Status")} onChange={applyFilter}>
          <For each={SHOW}>{([k, label]) => <option value={k} selected={show() === k}>{t(label)}</option>}</For>
        </select>
        <button class="btn">{t("Filtern")}</button>
      </form>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Nr.")}</th><th>{t("Bezeichnung")}</th><th>{t("Kategorie")}</th><th>{t("Ausgeliehen an")}</th><th class="r">{t("Wert")}</th></tr></thead>
            <tbody>
              <For each={rows()} fallback={<tr><td colspan={5} class="muted">{t("Keine Gegenstände gefunden.")}</td></tr>}>
                {(i) => (
                  <tr>
                    <td class="mono">{i.id}</td>
                    <td><a href={`/inventory/${i.id}`}>{i.name}</a><Show when={i.serial}> <span class="muted small">{i.serial}</span></Show></td>
                    <td>{i.category}</td>
                    <td><Show when={i.holder} fallback={<span class="muted">{i.retired ? t("ausgemustert %(date)s", { date: date(i.retired) }) : t("verfügbar")}</span>}>
                      {(h) => <><a href={`/members/${h().id}`}>{h().name || h().id}</a> <span class="muted small">{t("seit %(date)s", { date: date(i.since) })}</span></>}
                    </Show></td>
                    <td class="r num">{i.value ? money(i.value) : "–"}</td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
          <p class="muted small pad">{t("Wert des Inventars: %(total)s; ausgeliehen: %(n)s", { total: money(data().total_value), n: data().lent })}</p>
        </section>
        <div>
          <Show when={can("inventory.manage")}>
            <section class="card">
              <h2>{t("Neuer Gegenstand")}</h2>
              <form class="form-grid" onSubmit={create}>
                <ItemFields categories={data().categories} />
                <div class="actions wide"><button class="btn primary" disabled={creating()}>{t("Erfassen")}</button></div>
              </form>
            </section>
          </Show>
          <section class="card">
            <h2>{t("So funktioniert das Inventar")}</h2>
            <p class="small">{t("Instrumente, Kostüme und Material mit Seriennummer, Wert und Standort. Auf der Seite eines Gegenstands erfasst der Vorstand, wem er ausgeliehen ist und wann er zurückkommt; die Ausleihen bleiben in der Geschichte. Mitglieder sehen unter «Meine Daten», was sie ausgeliehen haben.")}</p>
          </section>
        </div>
      </div>
    </>
  );
}
