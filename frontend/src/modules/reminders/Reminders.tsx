import { createSignal, For, refresh, Show } from "solid-js";
import { api } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { lang, t } from "../../i18n";
import { can, getMeta } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";

/** Open invoices that are due for their next reminder level; send a batch and print the letters. */
export default function Reminders() {
  useTitle(() => t("Mahnungen"));
  const data = useData(() => api.get("/api/reminders"));
  const meta = useData(() => getMeta(lang()));
  // the letters to print: a link, not window.open() after the request (browsers block that popup)
  const [letters, setLetters] = createSignal("");
  const [send, sending] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/reminders", {
      numbers: fd.getAll("numbers").map(String), date: String(fd.get("date") ?? ""), email: fd.get("email") === "on",
    });
    flash(res.message);
    setLetters(res.to_print ? res.pdf : "");
    refresh(data);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{t("Mahnungen")}</h1>
        <nav class="tabs inline">
          <a href="/invoices?status=open">{t("Offen")}</a>
          <a href="/invoices?status=all">{t("Alle")}</a>
          <a href="/invoices/reminders" class="on">{t("Mahnungen")}</a>
        </nav>
      </div>
      <Show when={letters()}>
        <div class="flash" role="status">
          <a class="btn primary" href={letters()} target="_blank" rel="noopener">{t("Mahnbriefe öffnen (PDF)")}</a>
        </div>
      </Show>
      <div class="grid two-1">
        <section class="card flush">
          <form id="reminders" onSubmit={send}>
            <table class="list">
              <thead><tr><th></th><th>{t("Nr.")}</th><th>{t("Mitglied")}</th><th>{t("Fällig seit")}</th><th class="r">{t("Offen")}</th><th>{t("Stufe")}</th><th class="r">{t("Gebühr")}</th></tr></thead>
              <tbody>
                <For each={data().due} fallback={<tr><td colspan={7} class="muted">{t("Keine Rechnung ist fällig für eine Mahnung.")}</td></tr>}>
                  {(d) => (
                    <tr>
                      <td><input type="checkbox" name="numbers" value={d.invoice.number} checked aria-label={d.invoice.number} disabled={!can("finance.write")} /></td>
                      <td class="mono"><a href={`/invoices/${d.invoice.number}`}>{d.invoice.number}</a></td>
                      <td>{d.invoice.member_name || d.invoice.member_id}</td>
                      <td>{date(d.since)}</td>
                      <td class="r num">{money(d.invoice.open)}</td>
                      <td>{d.title}</td>
                      <td class="r num">{Number(d.fee) ? money(d.fee) : "–"}</td>
                    </tr>
                  )}
                </For>
              </tbody>
            </table>
          </form>
        </section>
        <div>
          <Show when={can("finance.write") && data().due.length}>
            <section class="card">
              <h2>{t("Mahnungen erstellen")}</h2>
              <p class="small muted">{t("Erstellt für die markierten Rechnungen die nächste Mahnstufe und bucht allfällige Mahngebühren. Danach kannst du die Briefe als PDF öffnen.")}</p>
              <label class="field"><span>{t("Datum")}</span><input type="date" name="date" form="reminders" defaultValue={today()} required /></label>
              <Show when={meta().mail}>
                <label class="check"><input type="checkbox" name="email" form="reminders" checked /> {t("Per E-Mail senden, wo eine Adresse bekannt ist")}</label>
              </Show>
              <button class="btn primary" form="reminders" disabled={sending()}>{t("Mahnungen erstellen")}</button>
            </section>
          </Show>
          <section class="card">
            <h2>{t("Mahnstufen")}</h2>
            <ol class="small">
              <For each={data().levels}>
                {(lv, i) => (
                  <li>{lv.title}: {i() === 0 ? t("%(n)s Tage nach Fälligkeit", { n: lv.after_days }) : t("%(n)s Tage nach der letzten Mahnung", { n: lv.after_days })}
                    <Show when={Number(lv.fee)}>, {t("Gebühr %(fee)s", { fee: money(lv.fee) })}</Show></li>
                )}
              </For>
            </ol>
            <p class="small muted">{t("Neue Zahlungsfrist: %(n)s Tage.", { n: data().pay_days })}{" "}
              <Show when={can("settings.manage")}><a href="/admin/settings">{t("Ändern")}</a></Show></p>
            <Show when={data().no_reminders.length}>
              <p class="small muted">{t("Keine Mahnungen an: %(names)s", { names: data().no_reminders.join(", ") })}</p>
            </Show>
          </section>
          <Show when={data().batches.length}>
            <section class="card">
              <h2>{t("Versandt")}</h2>
              <ul class="plain small">
                <For each={data().batches}>
                  {(b) => <li><a href={`/api/reminders/${b.batch}.pdf`} target="_blank" rel="noopener">{date(b.date)}</a> · {t("%(n)s Briefe", { n: b.count })} · {b.user}</li>}
                </For>
              </ul>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
