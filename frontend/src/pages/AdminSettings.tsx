import { For, refresh, Show } from "solid-js";
import { api, fields, formData, type Model } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { hasAmount } from "../format";
import { N_, t } from "../i18n";
import { has, invalidateMeta, loadSession } from "../session";
import { useTitle } from "../title";
import { ModuleSettings } from "../components/ModuleSlots";
import { useSubmit } from "../components/ui";
import { accessOf, readFieldRows } from "../memberFields";
import { STATUTES_LINK } from "../modules/documents/documents";

const FIELD_TYPES = [["text", N_("Text")], ["number", N_("Zahl")], ["date", N_("Datum")], ["choice", N_("Auswahl")]];
const FIELD_ACCESS = [["board", N_("nur Vorstand")], ["visible", N_("sichtbar")], ["editable", N_("sichtbar und änderbar")]];

export default function AdminSettings() {
  useTitle(() => t("Einstellungen"));
  const cfg = useData(() => api.get("/api/admin/settings"));
  const [onSubmit, busy] = useSubmit(async (form) => {
    const f = formData(form);
    const fd = new FormData(form);
    const keys = fd.getAll("cat_key").map(String), labels = fd.getAll("cat_label").map(String), fees = fd.getAll("cat_fee").map(String);
    const perHousehold = new Set(fd.getAll("cat_household").map(String));
    const body: Model<"SettingsIn"> = {
      name: f.name, street: f.street, house_no: f.house_no, postcode: f.postcode, city: f.city, country: f.country,
      email: f.email, iban: f.iban, language: f.language,
      fiscal_year_start_month: Number(f.fiscal_year_start_month || 1),
      resignation_notice_months: Number(f.resignation_notice_months || 0),
      member_retention_years: Number(f.member_retention_years || 0),
      commercial_register: f.commercial_register === "on",
      envelope_window: f.envelope_window || "right",
      // module "documents": the link can point to the current statutes instead of an address
      // (while the module is off, a link there stays as it is unless an address is entered)
      statutes_url: (has("documents") ? f.statutes_document === "on" : !f.statutes_url && cfg().statutes_url === STATUTES_LINK)
        ? STATUTES_LINK : f.statutes_url ?? "",
      privacy_url: f.privacy_url ?? "",
      // without the reminders module the levels aren't on the page: send nothing, the stored ones stay
      reminders: !has("reminders") ? null : {
        pay_days: Number(f.rem_pay_days || 20),
        levels: fd.getAll("rem_after").map((after, i) => ({
          after_days: Number(after || 0), fee: String(fd.getAll("rem_fee")[i] || "0"), title: String(fd.getAll("rem_title")[i] || ""),
          // the letter text has no field here (yet): send back what is stored, saving must not drop it
          text: String(fd.getAll("rem_text")[i] || ""),
        })).filter((lv, i) => i === 0 || lv.after_days > 0 || hasAmount(lv.fee) || lv.title),
      },
      // the household column is only on the page while the module is on; otherwise the stored flags stay
      categories: keys.map((key, i) => ({ key, label: labels[i] ?? "", fee: fees[i] || "0",
        ...(has("households") ? { household: perHousehold.has(String(i)) } : {}) })).filter((c) => c.key.trim()),
      member_fields: readFieldRows(fd),
      // general assembly: only on the page while the module is on; otherwise the stored values stay
      ...(has("assembly") ? { assembly_notice_days: Number(f.assembly_notice_days || 0), assembly_majority: f.assembly_majority || "present" } : {}),
      // donation receipts: the same, only while the module is on
      ...(has("donations") ? { donation_exemption: f.donation_exemption ?? "", donation_signer: f.donation_signer ?? "" } : {}),
      // events: how long non-members' sign-ups are kept after the event (DSG)
      ...(has("events") ? { event_signup_retention_days: Number(f.event_signup_retention_days || 0) } : {}),
    };
    const res = await api.put("/api/admin/settings", body);
    invalidateMeta();
    await loadSession();
    flash(res.message);
    form.querySelectorAll<HTMLInputElement>("input[data-new]").forEach((el) => (el.type === "checkbox" ? (el.checked = false) : (el.value = "")));
    refresh(cfg);
  });
  return (
    <>
      <h1>{t("Einstellungen")}</h1>
      <Show when={cfg().qr_problem}><div class="flash warn">{cfg().qr_problem}</div></Show>
      <form class="grid two" onSubmit={onSubmit}>
        <section class="card form-grid">
          <h2 class="wide">{t("Verein")}</h2>
          <label class="field wide"><span>{t("Name")}</span><input name="name" defaultValue={cfg().name} required /></label>
          <label class="field"><span>{t("Strasse")}</span><input name="street" defaultValue={cfg().street} /></label>
          <label class="field"><span>{t("Nr.")}</span><input name="house_no" defaultValue={cfg().house_no} /></label>
          <label class="field"><span>{t("PLZ")}</span><input name="postcode" defaultValue={cfg().postcode} /></label>
          <label class="field"><span>{t("Ort")}</span><input name="city" defaultValue={cfg().city} /></label>
          <label class="field"><span>{t("Land")}</span><input name="country" defaultValue={cfg().country} maxlength={2} /></label>
          <label class="field"><span>{t("E-Mail")}</span><input type="email" name="email" defaultValue={cfg().email} /></label>
          <label class="field wide"><span>{t("IBAN / QR-IBAN (für QR-Rechnungen)")}</span>
            <input name="iban" defaultValue={cfg().iban} placeholder="CH.. .... .... .... .... ." /></label>
          <label class="field wide"><span>{t("Standardsprache (Anmeldeseite, neue Besucher)")}</span>
            <select name="language">
              <For each={Object.entries(cfg().languages)}>
                {([code, name]) => <option value={code} defaultSelected={(cfg().language || "de") === code}>{name}</option>}
              </For>
            </select></label>
          <label class="field wide"><span>{t("Adressfenster im Couvert (PDF-Briefe)")}</span>
            <select name="envelope_window">
              <option value="right" defaultSelected={(cfg().envelope_window || "right") === "right"}>{t("rechts")}</option>
              <option value="left" defaultSelected={cfg().envelope_window === "left"}>{t("links")}</option>
            </select></label>
          <h2 class="wide">{t("Statuten & Recht")}</h2>
          <label class="field"><span>{t("Geschäftsjahr beginnt im Monat")}</span>
            <input type="number" min="1" max="12" name="fiscal_year_start_month" defaultValue={cfg().fiscal_year_start_month} /></label>
          <label class="field"><span>{t("Austrittsfrist (Monate, max. 6)")}</span>
            <input type="number" min="0" max="6" name="resignation_notice_months" defaultValue={cfg().resignation_notice_months} /></label>
          <label class="field"><span>{t("Aufbewahrung Mitgliederdaten nach Austritt (Jahre)")}</span>
            <input type="number" min="0" name="member_retention_years" defaultValue={cfg().member_retention_years} /></label>
          <Show when={has("assembly")}>
            <label class="field"><span>{t("Einladungsfrist Generalversammlung (Tage)")}</span>
              <input type="number" min="0" max="180" name="assembly_notice_days" defaultValue={cfg().assembly_notice_days} /></label>
            <label class="field"><span>{t("Mehr für Beschlüsse der GV")}</span>
              <select name="assembly_majority">
                <For each={Object.entries(cfg().majorities)}>
                  {([k, l]) => <option value={k} defaultSelected={cfg().assembly_majority === k}>{l}</option>}
                </For>
              </select></label>
          </Show>
          <Show when={has("events")}>
            <label class="field"><span>{t("Anmeldungen von Nichtmitgliedern löschen nach (Tage nach dem Anlass)")}</span>
              <input type="number" min="0" max="365" name="event_signup_retention_days" defaultValue={cfg().event_signup_retention_days} /></label>
          </Show>
          <label class="field wide"><span>{t("Link zu den Statuten (https://…)")}</span>
            <input type="url" name="statutes_url" defaultValue={cfg().statutes_url === STATUTES_LINK ? "" : cfg().statutes_url} /></label>
          <Show when={has("documents")}>
            <label class="check wide"><input type="checkbox" name="statutes_document" defaultChecked={cfg().statutes_url === STATUTES_LINK} />{" "}
              {t("Statt eines Links die gültigen Statuten unter «Dokumente» verwenden (auch für die Online-Anmeldung)")}</label>
          </Show>
          <label class="field wide"><span>{t("Link zur Datenschutzerklärung (https://…)")}</span>
            <input type="url" name="privacy_url" defaultValue={cfg().privacy_url} /></label>
          <Show when={has("donations")}>
            <label class="field wide"><span>{t("Steuerbefreiung (Text auf der Spendenbestätigung)")}</span>
              <textarea name="donation_exemption" rows={3} maxlength={2000} defaultValue={cfg().donation_exemption}
                placeholder={t("z.B. Der Verein ist von der Steuerverwaltung des Kantons … wegen Gemeinnützigkeit von der Steuerpflicht befreit (Verfügung vom …).")} /></label>
            <label class="field wide"><span>{t("Unterschrift Spendenbestätigung (Name, Funktion)")}</span>
              <input name="donation_signer" maxlength={200} defaultValue={cfg().donation_signer} /></label>
          </Show>
          <Show when={has("applications")}>
            <p class="muted small wide">{t("Online-Anmeldung offen unter %(url)s", { url: `${location.origin}/apply` })}</p>
          </Show>
          <label class="check wide"><input type="checkbox" name="commercial_register" defaultChecked={!!cfg().commercial_register} />{" "}
            {t("Verein ist im Handelsregister eingetragen (Mitgliederverzeichnis nach Art. 61a ZGB, doppelte Buchhaltung)")}</label>
          <h2 class="wide">{t("Zusatzfelder für Mitglieder")}</h2>
          <div class="wide scroll-x">
            <table class="member-fields">
              <thead><tr><th>{t("Bezeichnung")}</th><th>{t("Typ")}</th><th>{t("Auswahl (durch Komma getrennt)")}</th><th>{t("Für das Mitglied")}</th></tr></thead>
              <tbody>
                <For each={[...cfg().member_fields, { key: "", label: "", type: "text", options: [], member_visible: false, member_editable: false }]}>
                  {(f) => (
                    <tr>
                      <td><input type="hidden" name="mf_key" value={f.key} />
                        <input name="mf_label" defaultValue={f.label} maxlength={80} placeholder={f.key ? "" : t("Neues Feld")} data-new={f.key ? undefined : ""} />
                        <Show when={f.key}><br /><span class="muted small mono">{f.key}</span></Show></td>
                      <td><select name="mf_type">
                        <For each={FIELD_TYPES}>{([k, l]) => <option value={k} defaultSelected={f.type === k}>{t(l)}</option>}</For>
                      </select></td>
                      <td><input name="mf_options" defaultValue={f.options.join(", ")} placeholder={t("nur für Auswahl")} /></td>
                      <td><select name="mf_access">
                        <For each={FIELD_ACCESS}>{([k, l]) => <option value={k} defaultSelected={accessOf(f) === k}>{t(l)}</option>}</For>
                      </select></td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
          </div>
          <p class="muted small wide">{t("Zum Beispiel Instrument, Lizenznummer oder T-Shirt-Grösse. Die Felder erscheinen im Mitgliederformular und im CSV-Export. Zum Entfernen die Bezeichnung leeren: gespeicherte Werte bleiben in den Mitgliederdaten und im Export erhalten.")}</p>
        </section>
        <section class="card">
          <h2>{t("Mitgliederkategorien & Beiträge")}</h2>
          <table>
            <thead><tr><th>{t("Kürzel")}</th><th>{t("Bezeichnung")}</th><th class="r">{t("Beitrag")}</th>
              <Show when={has("households")}><th title={t("Der Beitrag wird pro Haushalt einmal verrechnet, nicht pro Mitglied")}>{t("pro Haushalt")}</th></Show></tr></thead>
            <tbody>
              <For each={cfg().categories}>
                {(c, i) => (
                  <tr><td><input name="cat_key" defaultValue={c.key} size={8} /></td><td><input name="cat_label" defaultValue={c.label} /></td>
                    <td><input name="cat_fee" defaultValue={c.fee} size={8} class="r" /></td>
                    <Show when={has("households")}><td><input type="checkbox" name="cat_household" value={String(i())} defaultChecked={c.household}
                      aria-label={t("pro Haushalt")} /></td></Show></tr>
                )}
              </For>
              <tr><td><input name="cat_key" size={8} placeholder={t("neu")} data-new /></td><td><input name="cat_label" placeholder={t("Neue Kategorie")} data-new /></td>
                <td><input name="cat_fee" size={8} class="r" placeholder="0.00" data-new /></td>
                <Show when={has("households")}><td><input type="checkbox" name="cat_household" value={String(cfg().categories.length)}
                  aria-label={t("pro Haushalt")} data-new /></td></Show></tr>
            </tbody>
          </table>
          <p class="muted small">{t("Zum Entfernen einer Kategorie Kürzel leeren. Beiträge nur, wenn die Statuten sie vorsehen (Art. 71 ZGB).")}</p>
          <Show when={has("reminders")}>
          <h2>{t("Mahnstufen")}</h2>
          <table>
            <thead><tr><th>{t("Bezeichnung")}</th><th class="r">{t("Tage danach")}</th><th class="r">{t("Gebühr")}</th></tr></thead>
            <tbody>
              <For each={[...cfg().reminders.levels, { after_days: "", fee: "", title: "", text: "" }]}>
                {(lv, i) => (
                  <tr><td><input type="hidden" name="rem_text" value={lv.text ?? ""} />
                    <input name="rem_title" defaultValue={lv.title} placeholder={i() < cfg().reminders.levels.length ? t("Standard") : t("neue Stufe")} /></td>
                    <td><input name="rem_after" type="number" min="0" defaultValue={lv.after_days} size={4} class="r" /></td>
                    <td><input name="rem_fee" defaultValue={lv.fee} size={8} class="r" placeholder="0.00" /></td></tr>
                )}
              </For>
            </tbody>
          </table>
          <label class="field"><span>{t("Neue Zahlungsfrist nach einer Mahnung (Tage)")}</span>
            <input type="number" min="1" max="90" name="rem_pay_days" defaultValue={cfg().reminders.pay_days} /></label>
          <p class="muted small">{t("Stufe 1 zählt ab Fälligkeit der Rechnung, jede weitere ab der Frist der letzten Mahnung. Zum Entfernen Tage und Gebühr leeren. Mahngebühren nur, wenn Statuten oder Beitragsreglement sie vorsehen.")}</p>
          </Show>
          <div class="actions"><button class="btn primary" disabled={busy()}>{t("Einstellungen speichern")}</button></div>
        </section>
      </form>
      <Show when={has("mail")}><MailStatus /></Show>
      <ModuleSettings />
    </>
  );
}

/** SMTP comes from the server configuration; here the board sees whether it works and can send a test. */
function MailStatus() {
  const mail = useData(() => api.get("/api/admin/mail"));
  const [test, testing] = useSubmit(async (form) => {
    const res = await api.post("/api/admin/mail/test", fields(form, "to"));
    flash(res.message);
    refresh(mail);
  });
  return (
    <section class="card">
      <h2>{t("E-Mail-Versand")}</h2>
      <Show when={mail().enabled} fallback={
        <p class="muted">{t("Nicht eingerichtet. Wer den Server betreibt, trägt SMTP in der Konfiguration ein (ZAEME_SMTP__HOST, ZAEME_SMTP__USER, ZAEME_SMTP__PASSWORD). Bis dahin werden Rechnungen und Mahnungen gedruckt.")}</p>
      }>
        <dl class="kv">
          <dt>{t("Server")}</dt><dd>{mail().dry_run ? t("Testmodus (nur Dateien in .zaeme/outbox)") : `${mail().host}:${mail().port}`}</dd>
          <dt>{t("Absender")}</dt><dd>{mail().sender || "–"}</dd>
          <dt>{t("In der Warteschlange")}</dt><dd>{mail().queued}</dd>
        </dl>
        <Show when={mail().failed.length}>
          <div class="flash warn">{t("Fehlgeschlagen: %(n)s", { n: mail().failed.length })} – {mail().failed[0].error}</div>
        </Show>
        <form class="inline" onSubmit={test}>
          <input type="email" name="to" placeholder={t("an meine Adresse")} />{" "}
          <button class="btn" disabled={testing()}>{t("Test-E-Mail senden")}</button>
        </form>
        <Show when={mail().recent.length}>
          <h3>{t("Zuletzt versandt")}</h3>
          <ul class="plain small">
            <For each={mail().recent}>{(e) => <li>{(e.sent || e.ts).slice(0, 16).replace("T", " ")} · {e.member} · {e.subject}</li>}</For>
          </ul>
        </Show>
      </Show>
    </section>
  );
}
