import { For, refresh, Show } from "solid-js";
import { api, fields } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { lang, t } from "../../i18n";
import { can, getMeta } from "../../session";
import { useBodyClass, useTitle } from "../../title";
import { AccountSelect, StatusBadge, useSubmit } from "../../components/ui";

export default function Invoice(props: { params: { number?: string } }) {
  useBodyClass("report");
  const no = () => encodeURIComponent(props.params.number ?? "");
  const data = useData(() => api.get("/api/invoices/{number}", { number: props.params.number ?? "" }));
  const meta = useData(() => getMeta(lang()));
  useTitle(() => t("Rechnung %(number)s", { number: props.params.number }));
  const inv = () => data().invoice;
  const c = () => data().creditor;
  const isOpen = () => Number(inv().open) > 0;
  const [pay, paying] = useSubmit(async (form) => {
    const res = await api.post("/api/invoices/{number}/payments", fields(form, "date", "amount", "money"), { number: props.params.number ?? "" });
    flash(res.message);
    refresh(data);
  });
  return (
    <>
      <div class="pagehead noprint">
        <h1>{t("Rechnung")} <span class="mono">{inv().number}</span> <StatusBadge status={inv().status} label={inv().status_label} /></h1>
        <div class="actions">
          <a class="btn primary" href={`/api/invoices/${no()}/pdf`} target="_blank" rel="noopener">{t("PDF")}</a>
          <Show when={data().original}>
            <a class="btn" href={`/api/invoices/${no()}/original.pdf`} target="_blank" rel="noopener"
              title={t("Die Rechnung, wie sie ausgestellt wurde (archiviert als Beleg)")}>{t("Original")}</a>
          </Show>
          <button class="btn" type="button" onClick={() => window.print()}>{t("Drucken")}</button>
        </div>
      </div>
      <div class="grid two-1">
        <article class="card sheet invoice">
          <header class="sheet-head">
            <div><strong>{c().name}</strong><br />{c().street} {c().house_no}<br />{c().postcode} {c().city}</div>
            <div class="addr">
              <Show when={data().member}>
                {(m) => <>{m().name}<br />{m().street} {m().house_no}<br />{m().postcode} {m().city}</>}
              </Show>
            </div>
          </header>
          <p class="r">{c().city}, {date(inv().date)}</p>
          <h2>{inv().text}</h2>
          <table class="report-table">
            <tbody>
              <tr><td>{inv().text} ({t("Mitglied %(id)s", { id: inv().member_id })})</td><td class="r num">{money(inv().base_amount)} {meta().currency}</td></tr>
              <For each={inv().charges}>
                {(ch) => <tr><td>{ch.text} ({date(ch.date)})</td><td class="r num">{money(ch.amount)}</td></tr>}
              </For>
              <Show when={Number(inv().paid)}><tr><td>{t("Bereits bezahlt")}</td><td class="r num">-{money(inv().paid)}</td></tr></Show>
              <tr class="total"><td>{t("Offener Betrag")}</td><td class="r num">{money(inv().open)} {meta().currency}</td></tr>
            </tbody>
          </table>
          <Show when={inv().due}><p>{t("Zahlbar bis %(date)s.", { date: date(inv().due) })}</p></Show>
          <p>{t("Herzlichen Dank für deine Unterstützung!")}</p>
          <Show when={isOpen()}>
            <Show when={!data().qr_problem} fallback={<div class="flash warn noprint">{data().qr_problem}</div>}>
              <img class="qrbill" src={`/api/invoices/${no()}/qr.svg?lang=${lang()}`} alt={t("QR-Zahlteil")} />
            </Show>
          </Show>
        </article>
        <div class="noprint">
          <section class="card">
            <dl class="kv">
              <dt>{t("Betrag")}</dt><dd class="num">{money(inv().amount)}</dd>
              <dt>{t("Bezahlt")}</dt><dd class="num">{money(inv().paid)}</dd>
              <dt>{t("Referenz")}</dt><dd class="mono small">{data().reference}</dd>
              <Show when={can("finance.read")}><dt>{t("Buchung")}</dt><dd><a href={`/finance/txn/${inv().txn_id}`}>{inv().txn_id}</a></dd></Show>
            </dl>
            <Show when={data().reminders.length}>
              <h3>{t("Mahnungen")}</h3>
              <ul class="plain small">
                <For each={data().reminders}>
                  {(r) => (
                    <li>{t("Stufe %(n)s", { n: r.level })} · {date(r.date)} · {t("Zahlbar bis %(date)s.", { date: date(r.due) })}
                      <Show when={r.original}>{" "}· <a href={`/api/invoices/${no()}/reminders/${r.level}.pdf`} target="_blank" rel="noopener"
                        title={t("Die Mahnung, wie sie versandt wurde (archiviert als Beleg)")}>{t("Original")}</a></Show></li>
                  )}
                </For>
              </ul>
            </Show>
            <Show when={data().mails.length}>
              <h3>{t("E-Mails")}</h3>
              <ul class="plain small">
                <For each={data().mails}>{(m) => <li>{m.sent.slice(0, 10)} · {m.subject}</li>}</For>
              </ul>
            </Show>
            <Show when={inv().payments.length && can("finance.read")}>
              <h3>{t("Zahlungen")}</h3>
              <ul class="plain small">
                <For each={inv().payments}>
                  {(p) => <li><a href={`/finance/txn/${p.id}`}>{p.id}</a> {date(p.date)} {money(p.amount)}<Show when={p.reversed_by}> ({t("storniert")})</Show></li>}
                </For>
              </ul>
            </Show>
          </section>
          <Show when={can("finance.write") && isOpen()}>
            <section class="card">
              <h2>{t("Zahlung erfassen")}</h2>
              <form onSubmit={pay}>
                <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={today()} required /></label>
                <label class="field"><span>{t("Betrag")}</span><input name="amount" inputmode="decimal" defaultValue={inv().open} /></label>
                <label class="field"><span>{t("Eingang auf")}</span>
                  <AccountSelect name="money" accounts={data().money}
                    selected={data().money.find((a) => a.number === "1020")?.name} /></label>
                <button class="btn primary" disabled={paying()}>{t("Zahlung buchen")}</button>
              </form>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
