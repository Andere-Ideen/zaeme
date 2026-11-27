import { createSignal, For, Show } from "solid-js";
import { api, checked, fields } from "../../api";
import { useData } from "../../data";
import { money } from "../../format";
import { lang, t, tHtml } from "../../i18n";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { Wordmark } from "../../components/Logo";

/** Public membership application; the board accepts or rejects it on the member's page. */
export default function Apply() {
  useTitle(() => t("Mitglied werden"));
  const form = useData(() => api.get("/api/apply"));
  const [done, setDone] = createSignal("");
  const [onSubmit, busy] = useSubmit(async (el) => {
    const res = await api.post("/api/apply", {
      ...fields(el, "token", "website", "first_name", "last_name", "street", "house_no", "postcode", "city", "email", "phone",
        "birthdate", "language", "category", "message"),
      consent_statutes: checked(el, "consent_statutes"), consent_privacy: checked(el, "consent_privacy"),
    });
    setDone(res.message);
  });
  return (
    <div class="card authcard applycard">
      <Wordmark />
      <h1>{t("Mitglied werden")}</h1>
      <p class="muted">{form().name}</p>
      <Show when={!done()} fallback={<p class="flash">{done()}</p>}>
        <Show when={form().open} fallback={<p>{t("Online-Anmeldungen sind zurzeit nicht möglich. Bitte wende dich direkt an den Vorstand.")}</p>}>
          <form class="form-grid" onSubmit={onSubmit}>
            <input type="hidden" name="token" value={form().token} />
            <label class="hp" aria-hidden="true">Website <input name="website" tabindex="-1" autocomplete="off" /></label>
            <label class="field"><span>{t("Vorname")} *</span><input name="first_name" required autocomplete="given-name" /></label>
            <label class="field"><span>{t("Nachname")} *</span><input name="last_name" required autocomplete="family-name" /></label>
            <label class="field"><span>{t("Strasse")} *</span><input name="street" required autocomplete="address-line1" /></label>
            <label class="field"><span>{t("Nr.")}</span><input name="house_no" /></label>
            <label class="field"><span>{t("PLZ")} *</span><input name="postcode" required autocomplete="postal-code" /></label>
            <label class="field"><span>{t("Ort")} *</span><input name="city" required autocomplete="address-level2" /></label>
            <label class="field"><span>{t("E-Mail")} *</span><input type="email" name="email" required autocomplete="email" /></label>
            <label class="field"><span>{t("Telefon")}</span><input type="tel" name="phone" autocomplete="tel" /></label>
            <label class="field"><span>{t("Geburtsdatum")}</span><input type="date" name="birthdate" autocomplete="bday" /></label>
            <label class="field"><span>{t("Sprache")}</span>
              <select name="language">
                <For each={Object.entries(form().languages)}>{([k, l]) => <option value={k} defaultSelected={k === lang()}>{l}</option>}</For>
              </select></label>
            <label class="field wide"><span>{t("Mitgliederkategorie")} *</span>
              <select name="category" required>
                <For each={form().categories}>
                  {(c) => <option value={c.key}>{c.label}{Number(c.fee) ? ` (${money(c.fee)} ${form().currency})` : ""}</option>}
                </For>
              </select></label>
            <label class="field wide"><span>{t("Nachricht an den Vorstand")}</span><textarea name="message" rows={3} maxlength={2000} /></label>
            <Show when={form().statutes_url}>
              <label class="check wide"><input type="checkbox" name="consent_statutes" required />{" "}
                <span innerHTML={tHtml("Ich habe die <a href=\"%(url)s\" target=\"_blank\" rel=\"noopener\">Statuten</a> gelesen und anerkenne sie.", { url: form().statutes_url })} /></label>
            </Show>
            <label class="check wide"><input type="checkbox" name="consent_privacy" required />{" "}
              <Show when={form().privacy_url} fallback={t("Ich bin einverstanden, dass der Verein meine Angaben für die Mitgliederverwaltung bearbeitet.")}>
                <span innerHTML={tHtml("Ich bin einverstanden, dass der Verein meine Angaben gemäss <a href=\"%(url)s\" target=\"_blank\" rel=\"noopener\">Datenschutzerklärung</a> bearbeitet.", { url: form().privacy_url })} />
              </Show></label>
            <div class="actions wide"><button class="btn primary" disabled={busy()}>{t("Antrag senden")}</button></div>
          </form>
        </Show>
      </Show>
      <p class="muted small"><a href="/">{t("Zur Anmeldung")}</a></p>
    </div>
  );
}
