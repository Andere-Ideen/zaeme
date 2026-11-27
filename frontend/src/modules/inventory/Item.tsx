import { For, refresh, Show } from "solid-js";
import { useParams } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, today } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { useAction, useSubmit } from "../../components/ui";
import { itemBody, whereIs } from "./inventory";
import { ItemFields } from "./Inventory";

/** /inventory/:id: the item's fields, who has it (lend, take back), earlier loans, retire. */
export default function Item() {
  const params = useParams<{ id: string }>();
  const id = () => params.id;
  const data = useData(() => api.get("/api/inventory/{item_id}", { item_id: id() }));
  const list = useData(() => api.get("/api/inventory"));
  // current members to lend to (applicants and former members aren't offered)
  const members = useData(() => (can("inventory.manage") ? api.get("/api/members") : Promise.resolve({ rows: [] })));
  const item = () => data().item;
  useTitle(() => item().name);
  const ro = () => !can("inventory.manage");
  const after = (message: string) => {
    flash(message);
    refresh(data);
    refresh(list);
  };
  const [save, saving] = useSubmit(async (form) => {
    after((await api.put("/api/inventory/{item_id}", itemBody(formData(form)), { item_id: id() })).message);
  });
  const [lend, lending] = useSubmit(async (form) => {
    const f = formData(form);
    after((await api.post("/api/inventory/{item_id}/lend", { member: f.member, since: f.since, note: f.note ?? "" }, { item_id: id() })).message);
  });
  const [giveBack, returning] = useSubmit(async (form) => {
    after((await api.post("/api/inventory/{item_id}/return", { date: formData(form).date }, { item_id: id() })).message);
  });
  const [retire, retiring] = useAction(async (retired: boolean) => {
    after((await api.put("/api/inventory/{item_id}", { retired }, { item_id: id() })).message);
  }, (retired: boolean) => (retired ? t("%(name)s ausmustern? Der Eintrag und die Ausleihen bleiben erhalten.", { name: item().name }) : ""));
  return (
    <>
      <div class="pagehead">
        <h1>{item().name} <span class="muted mono">{item().id}</span></h1>
        <a class="btn" href="/inventory">{t("← Inventar")}</a>
      </div>
      <div class="grid two">
        <div>
          <section class="card">
            <h2>{t("Ausleihe")}</h2>
            <p>{whereIs(item())}<Show when={item().since}> <span class="muted small">{t("seit %(date)s", { date: date(item().since) })}</span></Show></p>
            <Show when={!ro() && !item().retired}>
              <Show when={item().holder} fallback={
                <form class="form-grid" onSubmit={lend}>
                  <label class="field wide"><span>{t("Mitglied")}</span>
                    <select name="member" required>
                      <option value="">{t("– bitte wählen –")}</option>
                      <For each={members().rows}>{(m) => <option value={m.id}>{m.last_name} {m.first_name} ({m.id})</option>}</For>
                    </select></label>
                  <label class="field"><span>{t("Seit")}</span><input type="date" name="since" defaultValue={today()} max={today()} required /></label>
                  <label class="field"><span>{t("Bemerkung")}</span><input name="note" maxlength={200} placeholder={t("z.B. mit Koffer")} /></label>
                  <div class="actions wide"><button class="btn primary" disabled={lending()}>{t("Ausleihen")}</button></div>
                </form>
              }>
                <form class="inline" onSubmit={giveBack}>
                  <label>{t("Zurück am")} <input type="date" name="date" defaultValue={today()} max={today()} required /></label>{" "}
                  <button class="btn primary" disabled={returning()}>{t("Rückgabe erfassen")}</button>
                </form>
              </Show>
            </Show>
          </section>
          <section class="card flush">
            <table class="list">
              <thead><tr><th>{t("Mitglied")}</th><th>{t("Seit")}</th><th>{t("Bis")}</th><th>{t("Bemerkung")}</th></tr></thead>
              <tbody>
                <For each={data().loans} fallback={<tr><td colspan={4} class="muted">{t("Noch nie ausgeliehen.")}</td></tr>}>
                  {(l) => (
                    <tr>
                      <td><Show when={l.name} fallback={<span class="muted">{l.member}</span>}><a href={`/members/${l.member}`}>{l.name}</a></Show></td>
                      <td>{date(l.since)}</td>
                      <td>{l.until ? date(l.until) : <span class="badge">{t("ausgeliehen")}</span>}</td>
                      <td>{l.note}</td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
          </section>
        </div>
        <div>
          <section class="card">
            <h2>{t("Gegenstand")}<Show when={item().retired}> <span class="badge">{t("ausgemustert %(date)s", { date: date(item().retired) })}</span></Show></h2>
            <form class="form-grid" onSubmit={save}>
              <ItemFields item={item()} categories={list().categories} readonly={ro()} />
              <Show when={!ro()}>
                <div class="actions wide">
                  <button class="btn primary" disabled={saving()}>{t("Speichern")}</button>
                  <Show when={item().retired} fallback={
                    <button type="button" class="btn danger-outline" disabled={retiring() || !!item().holder} onClick={() => retire(true)}
                      title={item().holder ? t("Erst nach der Rückgabe") : t("Verkauft, kaputt oder verloren")}>{t("Ausmustern")}</button>
                  }>
                    <button type="button" class="btn" disabled={retiring()} onClick={() => retire(false)}>{t("Wieder ins Inventar aufnehmen")}</button>
                  </Show>
                </div>
              </Show>
            </form>
          </section>
          <section class="card">
            <h2>{t("Änderungsprotokoll")}</h2>
            <ul class="plain small history">
              <For each={data().history}>
                {(c) => <li><span class="mono">{String(c.date).slice(0, 16).replace("T", " ")}</span> {c.subject} <span class="muted">– {c.author}</span></li>}
              </For>
            </ul>
          </section>
        </div>
      </div>
    </>
  );
}
