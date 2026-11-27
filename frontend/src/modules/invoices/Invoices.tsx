import { For, refresh, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { lang, t, tHtml } from "../../i18n";
import { can, getMeta, has } from "../../session";
import { useTitle } from "../../title";
import { StatusBadge, useAction, useSubmit } from "../../components/ui";

export default function Invoices() {
  useTitle(() => t("Rechnungen"));
  const [search] = useSearchParams<{ status: string }>();
  const status = () => (search.status === "all" ? "all" : "open");
  const data = useData(() => api.get("/api/invoices", { status: status() }));
  const meta = useData(() => getMeta(lang()));
  const [run, running] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/invoices/fee-run", {
      period: String(fd.get("period") ?? ""), date: String(fd.get("date") ?? ""), due: String(fd.get("due") ?? ""),
      text: String(fd.get("text") ?? ""), categories: fd.getAll("categories").map(String),
    });
    flash(res.message);
    refresh(data);
  });
  const [sendMail, mailing] = useAction(async () => {
    flash((await api.post("/api/invoices/send", {})).message);
  }, () => t("Alle offenen Rechnungen per E-Mail senden?"));
  return (
    <>
      <div class="pagehead">
        <h1>{t("Rechnungen")}</h1>
        <nav class="tabs inline">
          <a href="/invoices?status=open" class={{ on: status() === "open" }}>{t("Offen")}</a>
          <a href="/invoices?status=all" class={{ on: status() === "all" }}>{t("Alle")}</a>
          <Show when={has("reminders")}><a href="/invoices/reminders">{t("Mahnungen")}</a></Show>
        </nav>
        <Show when={data().rows.some((i) => Number(i.open) > 0)}>
          <div class="actions">
            <Show when={meta().mail && can("finance.write")}>
              <button class="btn" type="button" disabled={mailing()} onClick={sendMail}
                title={t("Jede offene Rechnung als PDF an die E-Mail-Adresse des Mitglieds")}>{t("Offene Rechnungen per E-Mail senden")}</button>
            </Show>
            <a class="btn" href={meta().mail ? "/api/invoices/print.pdf?without_email=1" : "/api/invoices/print.pdf"} target="_blank" rel="noopener"
              title={t("Alle offenen Rechnungen als PDF, sortiert nach Postleitzahl, zum Drucken und Versenden")}>
              {meta().mail ? t("Rechnungen ohne E-Mail drucken (PDF)") : t("Offene Rechnungen drucken (PDF)")}</a>
          </div>
        </Show>
      </div>
      <Show when={!data().qr_ready}>
        <div class="flash warn" innerHTML={tHtml("Für QR-Rechnungen bitte Adresse und IBAN des Vereins in den <a href=\"%(url)s\">Einstellungen</a> erfassen.", { url: "/admin/settings" })} />
      </Show>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Nr.")}</th><th>{t("Datum")}</th><th>{t("Mitglied")}</th><th>{t("Text")}</th><th class="r">{t("Offen")}</th><th>{t("Status")}</th></tr></thead>
            <tbody>
              <For each={data().rows} fallback={<tr><td colspan={6} class="muted">{t("Keine Rechnungen.")}</td></tr>}>
                {(i) => (
                  <tr>
                    <td class="mono"><a href={`/invoices/${i.number}`}>{i.number}</a></td>
                    <td>{date(i.date)}</td>
                    <td>{i.member_name || i.member_id}</td>
                    <td>{i.text}</td>
                    <td class="r num">{money(i.open)}</td>
                    <td><StatusBadge status={i.status} label={i.status_label} /></td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <Show when={can("finance.write")}>
          <section class="card">
            <h2>{t("Mitgliederbeiträge verrechnen")}</h2>
            <p class="muted small">{t("Erstellt für alle aktuellen Mitglieder der gewählten Kategorien eine Rechnung (Forderung an Mitgliederbeiträge). Bereits verrechnete Mitglieder werden übersprungen.")}</p>
            <Show when={has("households")}>
              <p class="muted small">{t("Mitglieder eines Haushalts erhalten eine gemeinsame Rechnung an die Kontaktperson; ein Beitrag «pro Haushalt» zählt dabei nur einmal.")}</p>
            </Show>
            <form class="form-grid" onSubmit={run} data-confirm={t("Rechnungen jetzt erstellen?")}>
              <label class="field"><span>{t("Periode")}</span><input name="period" defaultValue={String(data().year)} required /></label>
              <label class="field"><span>{t("Rechnungsdatum")}</span><input type="date" name="date" defaultValue={today()} required /></label>
              <label class="field"><span>{t("Zahlbar bis")}</span><input type="date" name="due" /></label>
              <label class="field"><span>{t("Text")}</span><input name="text" placeholder={t("Mitgliederbeitrag %(period)s", { period: data().year })} /></label>
              <fieldset class="wide roles"><legend>{t("Kategorien")}</legend>
                <For each={meta().categories}>
                  {(c) => <label class="check"><input type="checkbox" name="categories" value={c.key} defaultChecked={Number(c.fee) > 0} /> {c.label} ({money(c.fee)}<Show when={has("households") && c.household}>{" "}{t("pro Haushalt")}</Show>)</label>}
                </For>
              </fieldset>
              <div class="actions wide"><button class="btn primary" disabled={running()}>{t("Rechnungen erstellen")}</button></div>
            </form>
          </section>
        </Show>
      </div>
    </>
  );
}
