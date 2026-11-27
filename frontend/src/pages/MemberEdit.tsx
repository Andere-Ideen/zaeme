import { createSignal, For, refresh, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, fields, formData, type Model } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { date, money, suggestUsername, today } from "../format";
import { lang, t, tHtml } from "../i18n";
import { can, getMeta, has } from "../session";
import { useTitle } from "../title";
import { ModuleMemberSections } from "../components/ModuleSlots";
import { CustomFieldInput, MemberField, rolesLabel, StatusBadge, useAction, useSubmit } from "../components/ui";
import { orphans } from "../memberFields";
import { MyLoans } from "../modules/inventory/Loans";

/** /members/new (no id) and /members/:id */
export default function MemberEdit(props: { params: { id?: string } }) {
  const isNew = () => !props.params.id;
  const id = () => props.params.id ?? "";
  const navigate = useNavigate();
  const meta = useData(() => getMeta(lang()));
  const data = useData(() =>
    isNew() ? Promise.resolve<Model<"MemberView">>({ member: {} as Model<"Member">, login: null, invoices: [], household: null, loans: [], history: [], purgeable: false })
      : api.get("/api/members/{member_id}", { member_id: id() }));
  useTitle(() => (isNew() ? t("Neues Mitglied") : props.params.id ?? ""));
  const ro = () => !can("members.write");
  const [invite, setInvite] = createSignal("");

  const [save, saving] = useSubmit(async (form) => {
    const body = formData(form);
    if (isNew()) {
      const res = await api.post("/api/members", body);
      const target = `/members/${res.member.id}`;
      flash(res.message, "ok", target);
      navigate(target);
    } else {
      const res = await api.put("/api/members/{member_id}", body, { member_id: id() });
      flash(res.message);
      refresh(data);
    }
  });
  const [createLogin, creatingLogin] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/members/{member_id}/login",
      { username: String(fd.get("username") ?? ""), roles: fd.getAll("roles").map(String), send_mail: fd.get("send_mail") === "on" },
      { member_id: id() });
    setInvite(res.invite_link);
    flash(res.message);
    refresh(data);
  });
  const [accept, accepting] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/members/{member_id}/application/accept",
      { joined: String(fd.get("joined") ?? ""), invoice: fd.get("invoice") === "on" }, { member_id: id() });
    flash(res.message);
    refresh(data);
  });
  const [reject, rejecting] = useAction(async () => {
    flash((await api.post("/api/members/{member_id}/application/reject", {}, { member_id: id() })).message, "ok", "/members");
    navigate("/members");
  }, () => t("Antrag ablehnen? Die Angaben werden aus der Mitgliederliste entfernt."));
  const [invoice, invoicing] = useSubmit(async (form) => {
    const res = await api.post("/api/members/{member_id}/invoices", fields(form, "text", "amount", "date", "due"), { member_id: id() });
    flash(res.message);
    form.reset();
    refresh(data);
  });
  const [purge, purging] = useSubmit(async () => {
    const res = await api.del("/api/members/{member_id}", { member_id: id() });
    flash(res.message, "ok", "/members");
    navigate("/members");
  });

  return (
    <>
      <div class="pagehead">
        <h1>
          <Show when={!isNew()} fallback={t("Neues Mitglied")}>
            {data().member.name} <span class="muted mono">{data().member.id}</span>
          </Show>
        </h1>
        <a class="btn" href="/members">{t("← Liste")}</a>
      </div>
      <div class="grid two">
        <section class="card">
          <form class="form-grid" onSubmit={save}>
            <h2 class="wide">{t("Personalien")}</h2>
            <For each={meta().self_fields}>
              {(f) => <MemberField field={f} value={data().member[f.key]} categories={meta().categories} statuses={meta().statuses} languages={meta().languages} readonly={ro()} />}
            </For>
            <Show when={meta().custom_fields.length || orphans(data().member.custom, meta().custom_fields).length}>
              <h2 class="wide">{t("Zusatzfelder")}</h2>
              <For each={meta().custom_fields}>
                {(f) => <CustomFieldInput field={f} value={data().member.custom?.[f.key]} readonly={ro()} />}
              </For>
              <Show when={orphans(data().member.custom, meta().custom_fields).length}>
                <div class="wide small">
                  <p class="muted">{t("Werte von Feldern, die in den Einstellungen entfernt wurden (bleiben gespeichert und im Export):")}</p>
                  <dl class="kv">
                    <For each={orphans(data().member.custom, meta().custom_fields)}>
                      {([k, v]) => <><dt class="mono">{k}</dt><dd>{v}</dd></>}
                    </For>
                  </dl>
                </div>
              </Show>
            </Show>
            <h2 class="wide">{t("Mitgliedschaft")}</h2>
            <For each={meta().board_fields}>
              {(f) => <MemberField field={f} value={data().member[f.key]} categories={meta().categories} statuses={meta().statuses} languages={meta().languages} readonly={ro()} />}
            </For>
            <Show when={data().member.resignation_declared}>
              <p class="wide muted small">{t("Austritt erklärt am %(date)s.", { date: date(data().member.resignation_declared) })}</p>
            </Show>
            <Show when={!ro()}>
              <div class="actions wide"><button class="btn primary" disabled={saving()}>{isNew() ? t("Erfassen") : t("Speichern")}</button></div>
            </Show>
          </form>
        </section>

        <Show when={!isNew()}>
          <div>
            <Show when={data().member.status === "applicant" && data().member.application}>
              {(a) => (
                <section class="card">
                  <h2>{t("Beitrittsgesuch")}</h2>
                  <p class="small">{t("Online eingegangen am %(date)s.", { date: date(a().date) })}</p>
                  <Show when={a().message}><blockquote>{a().message}</blockquote></Show>
                  <Show when={a().duplicate_email}><div class="flash warn">{t("Diese E-Mail-Adresse gehört schon einem anderen Mitglied. Bitte vor dem Annehmen klären.")}</div></Show>
                  <Show when={can("members.write")}>
                    <form onSubmit={accept}>
                      <label class="field"><span>{t("Eintritt")}</span><input type="date" name="joined" defaultValue={today()} required /></label>
                      <Show when={can("finance.write") && has("invoices")}>
                        <label class="check"><input type="checkbox" name="invoice" checked /> {t("Beitrag für dieses Jahr verrechnen")}</label>
                      </Show>
                      <div class="actions">
                        <button class="btn primary" disabled={accepting() || rejecting()}>{t("Antrag annehmen")}</button>
                        <button class="btn danger-outline" type="button" disabled={accepting() || rejecting()} onClick={reject}>{t("Ablehnen")}</button>
                      </div>
                    </form>
                  </Show>
                </section>
              )}
            </Show>
            <Show when={has("households")}>
              <section class="card">
                <h2>{t("Haushalt")}</h2>
                <Show when={data().household} fallback={
                  <>
                    <p class="muted">{t("Gehört zu keinem Haushalt.")}</p>
                    <Show when={can("members.write")}>
                      <a class="btn" href={`/households?member=${encodeURIComponent(id())}`}>{t("Haushalt erfassen")}</a>{" "}
                      <a class="btn" href="/households">{t("Zu einem Haushalt hinzufügen")}</a>
                    </Show>
                  </>
                }>
                  {(h) => (
                    <>
                      <p><a href={`/households/${h().id}`}>{h().name}</a></p>
                      <ul class="plain small">
                        <For each={h().members}>
                          {(m) => <li><Show when={m.id !== id()} fallback={m.name}><a href={`/members/${m.id}`}>{m.name}</a></Show>
                            <Show when={m.id === h().contact}> <span class="badge">{t("Kontaktperson")}</span></Show></li>}
                        </For>
                      </ul>
                      <Show when={h().contact !== id() && has("invoices")}>
                        <p class="muted small">{t("Die Mitgliederbeiträge gehen an %(name)s.", { name: h().contact_name })}</p>
                      </Show>
                    </>
                  )}
                </Show>
              </section>
            </Show>
            <Show when={has("inventory")}>
              <section class="card" id="member-loans">
                <h2>{t("Inventar")}</h2>
                <Show when={data().loans.length} fallback={<p class="muted">{t("Hat nichts ausgeliehen.")}</p>}>
                  <MyLoans loans={data().loans} link />
                </Show>
                <Show when={can("inventory.manage")}><a class="btn" href="/inventory?show=available">{t("Etwas ausleihen")}</a></Show>
              </section>
            </Show>
            <Show when={has("donations") && can("finance.read")}>
              <section class="card">
                <h2>{t("Spenden")}</h2>
                <a class="btn" href={`/donations/donors/${encodeURIComponent(id())}`}>{t("Spenden und Bestätigungen")}</a>
              </section>
            </Show>
            <Show when={can("users.manage")}>
              <section class="card">
                <h2>{t("Login")}</h2>
                <Show when={invite()}>
                  <div class="flash ok">{t("Einladungslink (14 Tage gültig, nur einmal sichtbar):")}<br />
                    <input class="copy" readonly value={invite()} onFocus={(e) => e.currentTarget.select()} /></div>
                </Show>
                <Show when={data().login} fallback={
                  <form onSubmit={createLogin}>
                    <label class="field"><span>{t("Benutzername")}</span>
                      <input name="username" required pattern="[a-z0-9][a-z0-9._\-]{1,39}" defaultValue={suggestUsername(data().member)} /></label>
                    <fieldset class="roles"><legend>{t("Zusätzliche Rollen")}</legend>
                      <For each={Object.entries(meta().roles).filter(([k]) => k !== "member")}>
                        {([k, l]) => <label class="check"><input type="checkbox" name="roles" value={k} /> {l}</label>}
                      </For>
                    </fieldset>
                    <Show when={meta().mail && data().member.email}>
                      <label class="check"><input type="checkbox" name="send_mail" checked /> {t("Einladung per E-Mail senden")}</label>
                    </Show>
                    <button class="btn primary" disabled={creatingLogin()}>{t("Login erstellen")}</button>
                  </form>
                }>
                  {(login) => (
                    <>
                      <p>
                        <span innerHTML={tHtml("Benutzername <strong>%(name)s</strong>", { name: login().username })} /> · {rolesLabel(login().roles, meta().roles)}
                        <Show when={!login().active}> <span class="badge s-storniert">{t("deaktiviert")}</span></Show>
                        <Show when={!login().has_password}> <span class="badge">{t("Einladung offen")}</span></Show>
                      </p>
                      <form class="inline" onSubmit={createLogin}>
                        <Show when={meta().mail && data().member.email}>
                          <label class="check"><input type="checkbox" name="send_mail" checked /> {t("per E-Mail")}</label>{" "}
                        </Show>
                        <button class="btn" disabled={creatingLogin()}>{t("Neuen Einladungs-/Rücksetzlink erstellen")}</button>
                      </form>{" "}
                      <a class="btn" href="/admin/users">{t("Rollen bearbeiten")}</a>
                    </>
                  )}
                </Show>
              </section>
            </Show>

            <Show when={can("finance.read") && has("invoices")}>
              <section class="card">
                <h2>{t("Rechnungen")}</h2>
                <Show when={data().invoices.length} fallback={<p class="muted">{t("Keine Rechnungen.")}</p>}>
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
                <Show when={can("finance.write")}>
                  <details>
                    <summary>{t("Einzelrechnung stellen")}</summary>
                    <form class="form-grid" onSubmit={invoice}>
                      <label class="field wide"><span>{t("Text")}</span><input name="text" required placeholder={t("z.B. Anmeldung Vereinsreise")} /></label>
                      <label class="field"><span>{t("Betrag")}</span><input name="amount" inputmode="decimal" required /></label>
                      <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={today()} /></label>
                      <label class="field"><span>{t("Zahlbar bis")}</span><input type="date" name="due" /></label>
                      <div class="actions wide"><button class="btn" disabled={invoicing()}>{t("Rechnung erstellen")}</button></div>
                    </form>
                  </details>
                </Show>
              </section>
            </Show>

            <section class="card">
              <h2>{t("Änderungsprotokoll")}</h2>
              <ul class="plain small history">
                <For each={data().history}>
                  {(h) => <li><span class="mono">{String(h.date).slice(0, 16).replace("T", " ")}</span> {h.subject} <span class="muted">– {h.author}</span></li>}
                </For>
              </ul>
            </section>

            <Show when={data().purgeable && can("members.write")}>
              <section class="card">
                <h2>{t("Personendaten löschen")}</h2>
                <p class="muted small">{t("Die Aufbewahrungsfrist ist abgelaufen. Die Personendaten können gelöscht werden; Buchungen bleiben gemäss Art. 958f OR erhalten.")}</p>
                <form onSubmit={purge} data-confirm={t("Personendaten von %(name)s endgültig löschen?", { name: data().member.name })}>
                  <button class="btn danger" disabled={purging()}>{t("Personendaten löschen")}</button>
                </form>
              </section>
            </Show>
            <ModuleMemberSections slot="memberEdit" memberId={data().member.id} />
          </div>
        </Show>
      </div>
    </>
  );
}
