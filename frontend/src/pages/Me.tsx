import { For, refresh, Show } from "solid-js";
import { api, formData, type Model } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { date, money } from "../format";
import { lang, t } from "../i18n";
import { getMeta, has, user } from "../session";
import { useTitle } from "../title";
import { ModuleMemberSections } from "../components/ModuleSlots";
import { CustomFieldInput, MemberField, rolesLabel, StatusBadge, useSubmit } from "../components/ui";
import { receiptLabel, receiptUrl } from "../modules/donations/donations";
import { MyLoans } from "../modules/inventory/Loans";
import { DocLinks } from "../modules/documents/DocLinks";
import { MyPayslips } from "../modules/employment/Mine";
import { OidcLink } from "../modules/oidc/MeLink";

export default function Me() {
  useTitle(() => t("Meine Daten"));
  const data = useData(() => api.get("/api/me"));
  const meta = useData(() => getMeta(lang()));
  const groups = useData(() => (has("groups") ? api.get("/api/groups") : Promise.reject()).catch(() => ({ groups: [] })));
  const mine = () => groups().groups.filter((g) => g.member || g.leader);
  const [onSubmit, busy] = useSubmit(async (form) => {
    const res = await api.put("/api/me", formData(form));
    flash(res.message);
    refresh(data);
  });
  return (
    <>
      <h1>{t("Meine Daten")}</h1>
      <div class="grid two">
        <section class="card">
          <h2>{t("Kontaktdaten")}</h2>
          <form class="form-grid" onSubmit={onSubmit}>
            <For each={meta().self_fields}>
              {(f) => <MemberField field={f} value={data().member[f.key]} categories={meta().categories} statuses={meta().statuses} languages={meta().languages} />}
            </For>
            <For each={meta().custom_fields.filter((f) => f.member_editable)}>
              {(f) => <CustomFieldInput field={f} value={data().member.custom?.[f.key]} />}
            </For>
            <div class="actions wide"><button class="btn primary" disabled={busy()}>{t("Speichern")}</button></div>
          </form>
        </section>
        <div>
          <section class="card">
            <h2>{t("Mitgliedschaft")}</h2>
            <dl class="kv">
              <dt>{t("Mitglied-Nr.")}</dt><dd>{data().member.id}</dd>
              <dt>{t("Kategorie")}</dt><dd>{data().member.category_label}</dd>
              <dt>{t("Status")}</dt><dd>{data().member.status_label}</dd>
              <dt>{t("Eintritt")}</dt><dd>{date(data().member.joined)}</dd>
              <Show when={data().member.left}><dt>{t("Austritt")}</dt><dd>{date(data().member.left)}</dd></Show>
              <Show when={data().member.function}><dt>{t("Funktion")}</dt><dd>{data().member.function}</dd></Show>
              <Show when={data().household}>
                {(h) => <><dt>{t("Haushalt")}</dt><dd>{h().name}<Show when={h().contact !== data().member.id}>
                  <br /><span class="muted small">{t("Die Mitgliederbeiträge gehen an %(name)s.", { name: h().contact_name })}</span></Show></dd></>}
              </Show>
              <For each={meta().custom_fields.filter((f) => f.member_visible && !f.member_editable && data().member.custom?.[f.key])}>
                {(f) => <><dt>{f.label}</dt><dd>{f.type === "date" ? date(data().member.custom?.[f.key]) : data().member.custom?.[f.key]}</dd></>}
              </For>
              <dt>{t("Login")}</dt><dd>{user()?.username} · {rolesLabel(user()?.roles ?? [], meta().roles)}</dd>
            </dl>
            <p class="muted small">{t("Kategorie, Status und Daten der Mitgliedschaft kann nur der Vorstand ändern.")}</p>
            <div class="actions">
              <a class="btn" href="/me/password">{t("Passwort ändern")}</a>
              <a class="btn" href="/api/me/export.json" download>{t("Meine Daten exportieren")}</a>
              <Show when={["active", "applicant"].includes(data().member.status ?? "")}>
                <a class="btn danger-outline" href="/me/resign">{t("Austritt erklären")}</a>
              </Show>
            </div>
          </section>
          <Show when={has("groups")}>
          <section class="card">
            <h2>{t("Meine Gruppen")}</h2>
            <Show when={mine().length} fallback={<p class="muted">{t("Du bist noch in keiner Gruppe.")}</p>}>
              <ul class="plain">
                <For each={mine()}>
                  {(g) => <li><a href={`/groups/${encodeURIComponent(g.key)}`}>{g.name}</a><Show when={g.leader}> <span class="badge">{t("Leitung")}</span></Show></li>}
                </For>
              </ul>
            </Show>
            <a class="btn" href="/dates">{t("Meine Termine")}</a>
            <Show when={has("addressbooks")}>
              {" "}<a class="btn" href="/address-books">{t("Adressbücher und wer meine Kontaktdaten sieht")}</a>
            </Show>
          </section>
          </Show>
          <Show when={has("invoices")}>
          <section class="card">
            <h2>{t("Meine Rechnungen")}</h2>
            <Show when={data().invoices.length} fallback={
              <Show when={!data().household_invoices.length}><p class="muted">{t("Noch keine Rechnungen.")}</p></Show>}>
              <InvoiceTable invoices={data().invoices} head />
            </Show>
            <Show when={data().household_invoices.length}>
              <h3>{t("Rechnungen an deinen Haushalt")}</h3>
              <HouseholdInvoices invoices={data().household_invoices} />
            </Show>
          </section>
          </Show>
          <Show when={has("inventory") && data().loans.length}>
          <section class="card" id="my-loans">
            <h2>{t("Bei mir ausgeliehen")}</h2>
            <MyLoans loans={data().loans} />
            <p class="muted small">{t("Fragen zur Ausleihe oder zur Rückgabe beantwortet der Vorstand.")}</p>
          </section>
          </Show>
          <Show when={has("documents") && data().documents.length}>
          <section class="card" id="my-documents">
            <h2>{t("Dokumente des Vereins")}</h2>
            <DocLinks docs={data().documents} />
            <a class="btn" href="/documents">{t("Alle Dokumente")}</a>
          </section>
          </Show>
          <Show when={has("donations") && data().donations.length}>
          <section class="card">
            <h2>{t("Meine Spenden")}</h2>
            <table>
              <tbody>
                <For each={data().donations}>
                  {(y) => (
                    <tr><td>{y.year}</td><td class="r num">{money(y.total)}</td>
                      <td class="r"><a class="btn small" href={receiptUrl(data().member.id, y.year)} target="_blank" rel="noopener">{receiptLabel(y.receipt)}</a></td></tr>
                  )}
                </For>
              </tbody>
            </table>
            <p class="muted small">{t("Herzlichen Dank! Die Spendenbestätigung brauchst du für die Steuererklärung.")}</p>
          </section>
          </Show>
          <Show when={has("employment")}><MyPayslips /></Show>
          <Show when={has("oidc")}><OidcLink /></Show>
          <ModuleMemberSections slot="me" memberId={data().member.id} />
        </div>
      </div>
    </>
  );
}

export function InvoiceTable(props: { invoices: Model<"Invoice">[]; head?: boolean }) {
  return (
    <table>
      <Show when={props.head}>
        <thead><tr><th>{t("Datum")}</th><th>{t("Text")}</th><th class="r">{t("Betrag")}</th><th>{t("Status")}</th></tr></thead>
      </Show>
      <tbody>
        <For each={props.invoices}>
          {(i) => (
            <tr><td>{date(i.date)}</td><td><a href={`/invoices/${i.number}`}>{i.text}</a></td>
              <td class="r num">{money(i.amount)}</td><td><StatusBadge status={i.status} label={i.status_label} /></td></tr>
          )}
        </For>
      </tbody>
    </table>
  );
}

/** Household invoices that went to the contact and cover this member: read-only, without a link
 *  (the invoice, its QR code and PDF are the contact's). */
export function HouseholdInvoices(props: { invoices: Model<"Invoice">[] }) {
  return (
    <>
      <table class="household-invoices">
        <tbody>
          <For each={props.invoices}>
            {(i) => (
              <tr><td>{date(i.date)}</td><td>{i.text}<br /><span class="muted small">{t("an %(name)s", { name: i.member_name })}</span></td>
                <td class="r num">{money(i.amount)}</td><td><StatusBadge status={i.status} label={i.status_label} /></td></tr>
            )}
          </For>
        </tbody>
      </table>
      <p class="muted small">{t("Diese Rechnungen gehen an die Kontaktperson deines Haushalts und decken deinen Beitrag.")}</p>
    </>
  );
}
