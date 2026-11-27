import { For, refresh, Show } from "solid-js";
import { useParams } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money } from "../../format";
import { t } from "../../i18n";
import { can, has } from "../../session";
import { useTitle } from "../../title";
import { StatusBadge, useSubmit } from "../../components/ui";
import { candidates } from "./households";

/** /households/:id: members (current and former), contact person, name, the household's invoices. */
export default function Household() {
  const params = useParams<{ id: string }>();
  const id = () => params.id;
  const data = useData(() => api.get("/api/households/{household_id}", { household_id: id() }));
  const all = useData(() => (can("members.write")
    ? Promise.all([api.get("/api/members"), api.get("/api/households")]) : Promise.resolve(null)));
  const free = () => {
    const both = all();
    return both ? candidates(both[0].rows, both[1].rows) : [];
  };
  const h = () => data().household;
  useTitle(() => h().name);
  const ro = () => !can("members.write");
  const after = (message: string) => {
    flash(message);
    refresh(data);
    refresh(all);
  };
  const [save, saving] = useSubmit(async (form) => {
    const f = formData(form);
    after((await api.put("/api/households/{household_id}", { name: f.name, contact: f.contact || null }, { household_id: id() })).message);
  });
  const [link, linking] = useSubmit(async (form) => {
    after((await api.post("/api/households/{household_id}/members", { member: formData(form).member }, { household_id: id() })).message);
  });
  const [unlink, unlinking] = useSubmit(async (form) => {
    const member = formData(form).member;
    after((await api.post("/api/households/{household_id}/members/{member_id}/unlink", {}, { household_id: id(), member_id: member })).message);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{h().name} <span class="muted mono">{h().id}</span></h1>
        <a class="btn" href="/households">{t("← Haushalte")}</a>
      </div>
      <div class="grid two">
        <div>
          <section class="card flush">
            <table class="list">
              <thead><tr><th>{t("Mitglied")}</th><th>{t("Kategorie")}</th><th>{t("Seit")}</th><th /></tr></thead>
              <tbody>
                <For each={h().members} fallback={<tr><td colspan={4} class="muted">{t("Niemand gehört mehr zu diesem Haushalt.")}</td></tr>}>
                  {(m) => (
                    <tr>
                      <td><a href={`/members/${m.id}`}>{m.name || m.id}</a>
                        <Show when={m.id === h().contact}> <span class="badge">{t("Kontaktperson")}</span></Show></td>
                      <td>{m.category_label}<Show when={m.status_label && m.status_label !== m.category_label}> <span class="muted small">{m.status_label}</span></Show></td>
                      <td>{date(m.since)}</td>
                      <td class="r">
                        <Show when={!ro()}>
                          <form class="inline" onSubmit={unlink} data-confirm={t("%(name)s aus dem Haushalt lösen?", { name: m.name || m.id })}>
                            <input type="hidden" name="member" value={m.id} />
                            <button class="btn small" disabled={unlinking()}>{t("Lösen")}</button>
                          </form>
                        </Show>
                      </td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
          </section>
          <Show when={!ro()}>
            <section class="card">
              <h2>{t("Mitglied hinzufügen")}</h2>
              <Show when={free().length} fallback={<p class="muted">{t("Alle aktuellen Mitglieder gehören schon zu einem Haushalt.")}</p>}>
                <form class="inline" onSubmit={link}>
                  <select name="member" required aria-label={t("Mitglied")}>
                    <For each={free()}>{(m) => <option value={m.id}>{m.name} ({m.id})</option>}</For>
                  </select>{" "}
                  <button class="btn" disabled={linking()}>{t("Hinzufügen")}</button>
                </form>
              </Show>
            </section>
          </Show>
          <Show when={h().former.length}>
            <section class="card">
              <h2>{t("Früher in diesem Haushalt")}</h2>
              <ul class="plain small">
                <For each={h().former}>
                  {(m) => <li>{m.name || m.id} <span class="muted">{t("%(since)s bis %(until)s", { since: date(m.since), until: date(m.until) })}</span></li>}
                </For>
              </ul>
            </section>
          </Show>
        </div>
        <div>
          <section class="card">
            <h2>{t("Haushalt")}</h2>
            <form class="form-grid" onSubmit={save}>
              <label class="field wide"><span>{t("Name")}</span><input name="name" defaultValue={h().name} required maxlength={100} readonly={ro()} /></label>
              <label class="field wide"><span>{t("Kontaktperson (erhält die Rechnung)")}</span>
                <select name="contact" disabled={ro() || !h().members.length}>
                  <For each={h().members}>{(m) => <option value={m.id} defaultSelected={m.id === h().contact}>{m.name || m.id}</option>}</For>
                </select></label>
              <Show when={!ro()}><div class="actions wide"><button class="btn primary" disabled={saving()}>{t("Speichern")}</button></div></Show>
            </form>
          </section>
          <Show when={can("finance.read") && has("invoices")}>
            <section class="card">
              <h2>{t("Rechnungen an den Haushalt")}</h2>
              <Show when={data().invoices.length} fallback={<p class="muted">{t("Noch keine Rechnungen an diesen Haushalt.")}</p>}>
                <table>
                  <tbody>
                    <For each={data().invoices}>
                      {(i) => (
                        <tr><td>{date(i.date)}</td><td><a href={`/invoices/${i.number}`}>{i.text}</a></td>
                          <td class="r num">{money(i.amount)}</td><td><StatusBadge status={i.status} label={i.status_label} /></td></tr>
                      )}
                    </For>
                  </tbody>
                </table>
              </Show>
            </section>
          </Show>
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
