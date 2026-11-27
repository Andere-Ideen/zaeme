import { createSignal, For, refresh, Show } from "solid-js";
import { useNavigate, useParams } from "@solidjs/router";
import { api, url, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money, today } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { AccountSelect, StatusBadge, useAction, useSubmit } from "../../components/ui";
import { lineAmount, linesFrom } from "./employment";
import { Warnings } from "./Employments";

type Result = Model<"PayslipResult">;

/** The computation: gross, each deduction, net, payout, and the association's contributions. */
export function Computation(props: { result: Result; rates: Record<string, string>; ytd: Record<string, string> }) {
  const r = () => props.result;
  const pct = (key: string) => (props.rates[key] ? `${props.rates[key]} %` : "");
  const rows = () => [
    [t("AHV/IV/EO"), r().employee.ahv, pct("ahv_employee")], [t("ALV"), r().employee.alv, pct("alv_employee")],
    [t("Nichtberufsunfall (NBU)"), r().employee.nbu, pct("nbu")], [t("Berufliche Vorsorge (BVG)"), r().employee.bvg, ""],
  ].filter(([, v]) => Number(v));
  const er = () => [
    [t("AHV/IV/EO"), r().employer.ahv], [t("ALV"), r().employer.alv], [t("FAK"), r().employer.fak],
    [t("Verwaltungskosten"), r().employer.admin], [t("Berufsunfall (BU)"), r().employer.bu],
    [t("Nichtberufsunfall (NBU)"), r().employer.nbu], [t("BVG"), r().employer.bvg],
  ].filter(([, v]) => Number(v));
  return (
    <table class="computation">
      <tbody>
        <tr><th>{t("Bruttolohn")}</th><td /><td class="r num">{money(r().gross)}</td></tr>
        <tr class="muted small"><td>{t("AHV-pflichtig")}</td><td>{Number(r().catch_up) ? t("mit Nachzahlung %(amount)s", { amount: money(r().catch_up) }) : ""}</td>
          <td class="r num">{money(r().ahv_wage)}</td></tr>
        <For each={rows()}>{([label, value, rate]) => <tr><td>{label}</td><td class="muted small">{rate}</td><td class="r num">−{money(value)}</td></tr>}</For>
        <tr><th>{t("Nettolohn")}</th><td /><td class="r num">{money(r().net)}</td></tr>
        <Show when={Number(r().employee.withholding)}><tr><td>{t("Quellensteuer")}</td><td /><td class="r num">−{money(r().employee.withholding)}</td></tr></Show>
        <Show when={Number(r().expenses)}><tr><td>{t("Spesen")}</td><td /><td class="r num">{money(r().expenses)}</td></tr></Show>
        <tr><th>{t("Auszahlung")}</th><td /><th class="r num">{money(r().payout)}</th></tr>
        <tr class="muted small"><td colspan={2}>{t("Seit Jahresbeginn: brutto %(gross)s, AHV-pflichtig %(ahv)s", { gross: money(props.ytd.gross), ahv: money(props.ytd.ahv_wage) })}</td><td /></tr>
        <tr><th colspan={3}>{t("Beiträge des Vereins")}</th></tr>
        <For each={er()}>{([label, value]) => <tr class="small"><td>{label}</td><td /><td class="r num">{money(value)}</td></tr>}</For>
        <tr class="small"><td>{t("Total")}</td><td /><td class="r num">{money(r().employer_total)}</td></tr>
      </tbody>
    </table>
  );
}

/** /employment/drafts/:id: the lines (editable), the computation with its warnings, book or discard. */
export function Draft() {
  const params = useParams<{ id: string }>();
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/employment/drafts/{draft_id}", { draft_id: params.id }));
  const d = () => data().draft;
  useTitle(() => t("Lohnabrechnung (Entwurf)"));
  let next = 0;
  const editable = () => d().lines.filter((l) => !l.locked);
  // a row per line: "l<index>" for the stored lines, "n<count>" for added ones (keys of the form fields)
  const [rows, setRows] = createSignal<string[] | null>(null);
  const ids = () => rows() ?? editable().map((__, i) => `l${i}`);
  const line = (id: string) => (id.startsWith("l") ? editable()[Number(id.slice(1))] : undefined);
  const write = () => can("employment.write");
  const [save, saving] = useSubmit(async (form, submitter) => {
    const fd = new FormData(form);
    const res = await api.put("/api/employment/drafts/{draft_id}", {
      period_from: String(fd.get("period_from") ?? ""), period_to: String(fd.get("period_to") ?? ""), date: String(fd.get("date") ?? ""),
      lines: linesFrom(fd, ids()), catch_up_employer: fd.has("catch_up_employer"),
    }, { draft_id: d().id });
    if (submitter?.getAttribute("value") === "book") {
      const booked = await api.post("/api/employment/drafts/book", { ids: [res.draft.id] });
      flash(booked.message, "ok", `/employment/payslips/${booked.numbers[0]}`);
      navigate(`/employment/payslips/${booked.numbers[0]}`);
      return;
    }
    flash(t("Gespeichert."));
    setRows(null);
    refresh(data);
  });
  const [discard, discarding] = useAction(async () => {
    const res = await api.del("/api/employment/drafts/{draft_id}", { draft_id: d().id });
    flash(res.message, "ok", "/employment/run");
    navigate("/employment/run");
  }, () => t("Diesen Entwurf verwerfen? Es wird nichts gebucht."));
  const [preview, setPreview] = createSignal<Record<string, string>>({});
  return (
    <>
      <div class="pagehead">
        <h1>{t("Lohnabrechnung (Entwurf)")} · {d().person_name}</h1>
        <div class="actions">
          <a class="btn" href={url("/api/employment/drafts/{draft_id}/pdf", { draft_id: d().id })} target="_blank" rel="noopener">{t("PDF (Entwurf)")}</a>
          <a class="btn" href="/employment/run">{t("← Lohnlauf")}</a>
        </div>
      </div>
      <Show when={d().replaces}><p class="muted">{t("Ersetzt %(number)s (storniert).", { number: d().replaces })}</p></Show>
      <Show when={d().corrects}><p class="muted">{t("Korrektur zu %(number)s: die alten Zeilen sind negativ übernommen, darunter die richtigen.", { number: d().corrects })}</p></Show>
      <Warnings warnings={d().warnings} />
      <div class="grid two">
        <section class="card">
          <form id="draft" class="form-grid" onSubmit={save}>
            <label class="field"><span>{t("Von")}</span><input type="date" name="period_from" defaultValue={d().period_from} required /></label>
            <label class="field"><span>{t("Bis")}</span><input type="date" name="period_to" defaultValue={d().period_to} required /></label>
            <label class="field"><span>{t("Auszahlung am")}</span><input type="date" name="date" defaultValue={d().date} required /></label>
            <table class="list wide lines">
              <thead><tr><th>{t("Art")}</th><th>{t("Text")}</th><th>{t("Anzahl")}</th><th>{t("Ansatz")}</th><th>{t("Betrag")}</th><th /></tr></thead>
              <tbody>
                <For each={d().lines.filter((l) => l.locked)}>
                  {(l) => <tr class="muted"><td>{l.type_label}</td><td>{l.text}</td><td>{l.units}</td><td>{money(l.rate)}</td><td class="r num">{money(l.amount)}</td><td /></tr>}
                </For>
                <For each={ids()}>
                  {(id) => {
                    const l = line(id);
                    return (
                      <tr>
                        <td><select name={`type_${id}`} aria-label={t("Art")}>
                          <For each={data().line_types}>{(lt) => <option value={lt.key} defaultSelected={(l?.type ?? "wage") === lt.key}>{lt.label}</option>}</For>
                        </select></td>
                        <td><input name={`text_${id}`} maxlength={200} defaultValue={l?.text ?? ""} aria-label={t("Text")} /></td>
                        <td><input name={`units_${id}`} inputmode="decimal" size={5} defaultValue={l?.units ?? ""} aria-label={t("Anzahl")}
                          onInput={(e) => setPreview({ ...preview(), [id]: lineAmount(e.currentTarget.value, (e.currentTarget.form?.elements.namedItem(`rate_${id}`) as HTMLInputElement)?.value ?? "") })} /></td>
                        <td><input name={`rate_${id}`} inputmode="decimal" size={7} defaultValue={l?.rate ?? ""} aria-label={t("Ansatz")}
                          onInput={(e) => setPreview({ ...preview(), [id]: lineAmount((e.currentTarget.form?.elements.namedItem(`units_${id}`) as HTMLInputElement)?.value ?? "", e.currentTarget.value) })} /></td>
                        <td><input name={`amount_${id}`} inputmode="decimal" size={8} defaultValue={l?.units && l?.rate ? "" : l?.amount ?? ""}
                          placeholder={preview()[id] || (l?.units && l?.rate ? l.amount : "0.00")} aria-label={t("Betrag")} /></td>
                        <td><button type="button" class="btn small" aria-label={t("Zeile entfernen")} onClick={() => setRows(ids().filter((x) => x !== id))}>✕</button></td>
                      </tr>
                    );
                  }}
                </For>
              </tbody>
            </table>
            <p class="muted small wide">{t("Mit Anzahl und Ansatz rechnet Zäme den Betrag; sonst den Betrag eingeben. Spesen sind kein Lohn und werden mit dem Nettolohn ausbezahlt.")}</p>
            <Show when={Number(d().result.catch_up)}>
              <label class="check wide"><input type="checkbox" name="catch_up_employer" defaultChecked={d().catch_up_employer} />
                {" "}{t("Der Verein übernimmt den Anteil der Person an der Nachzahlung")}</label>
            </Show>
            <Show when={write()}>
              <div class="actions wide">
                <button type="button" class="btn" onClick={() => setRows([...ids(), `n${next++}`])}>{t("Zeile hinzufügen")}</button>
                <button class="btn" name="save" value="save" disabled={saving()}>{t("Speichern und neu rechnen")}</button>
                <button class="btn primary" name="book" value="book" disabled={saving() || d().blocked}
                  data-confirm={t("Speichern und buchen? Danach lässt sich die Abrechnung nur noch mit einer Korrektur ändern.")}>{t("Speichern und buchen")}</button>
                <button type="button" class="btn danger-outline" disabled={discarding()} onClick={() => discard()}>{t("Verwerfen")}</button>
              </div>
            </Show>
          </form>
        </section>
        <section class="card">
          <h2>{t("Berechnung")}</h2>
          <Computation result={d().result} rates={d().rates} ytd={d().year_to_date} />
          <p class="muted small">{t("Die Berechnung zeigt den gespeicherten Stand; nach einer Änderung «Speichern und neu rechnen».")}</p>
        </section>
      </div>
    </>
  );
}

/** /employment/payslips/:number: a booked payslip with its status, PDF, correction and payment. */
export default function Payslip() {
  const params = useParams<{ number: string }>();
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/employment/payslips/{number}", { number: params.number }));
  const p = () => data().payslip;
  useTitle(() => t("Lohnabrechnung %(number)s", { number: p().number }));
  const [correct, correcting] = useSubmit(async (form) => {
    const res = await api.post("/api/employment/payslips/{number}/correct", { reason: String(new FormData(form).get("reason") ?? "") }, { number: p().number });
    flash(res.message, "ok", `/employment/drafts/${res.id}`);
    navigate(`/employment/drafts/${res.id}`);
  });
  const [pay, paying] = useSubmit(async (form) => {
    const fd = new FormData(form);
    flash((await api.post("/api/employment/payslips/pay", { numbers: [p().number], money: String(fd.get("money") ?? ""), date: String(fd.get("date") ?? "") })).message);
    refresh(data);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{t("Lohnabrechnung %(number)s", { number: p().number })} <StatusBadge status={p().status} label={p().status_label} /></h1>
        <div class="actions">
          <a class="btn" href={url("/api/employment/payslips/{number}/pdf", { number: p().number })} target="_blank" rel="noopener">{t("PDF")}</a>
          <a class="btn" href={p().own && !can("employment.read") ? "/me" : `/employment/${p().employment}`}>{t("← zurück")}</a>
        </div>
      </div>
      <Show when={can("employment.read")}><Warnings warnings={p().warnings.filter((w) => w.level !== "info")} /></Show>
      <div class="grid two">
        <section class="card">
          <dl class="kv">
            <dt>{t("Person")}</dt><dd>{p().person_name}</dd>
            <dt>{t("Funktion")}</dt><dd>{p().function}</dd>
            <dt>{t("Zeitraum")}</dt><dd>{date(p().period_from)} – {date(p().period_to)}</dd>
            <dt>{t("Auszahlung am")}</dt><dd>{date(p().date)}</dd>
            <Show when={p().replaces}><dt>{t("Ersetzt")}</dt><dd><a href={`/employment/payslips/${p().replaces}`}>{p().replaces}</a></dd></Show>
            <Show when={p().corrects}><dt>{t("Korrigiert")}</dt><dd><a href={`/employment/payslips/${p().corrects}`}>{p().corrects}</a></dd></Show>
            <Show when={p().txn_id && can("finance.read")}><dt>{t("Buchung")}</dt><dd><a href={`/finance/txn/${p().txn_id}`}>{p().txn_id}</a></dd></Show>
            <Show when={p().payment_id && can("finance.read")}><dt>{t("Auszahlung")}</dt><dd><a href={`/finance/txn/${p().payment_id}`}>{p().payment_id}</a></dd></Show>
          </dl>
          <table class="list">
            <tbody>
              <For each={p().lines}>{(l) => <tr><td>{l.text}</td><td class="muted small">{l.units && l.rate ? `${l.units} × ${money(l.rate)}` : l.type_label}</td><td class="r num">{money(l.amount)}</td></tr>}</For>
            </tbody>
          </table>
        </section>
        <div>
          <section class="card">
            <h2>{t("Berechnung")}</h2>
            <Computation result={p().result} rates={p().rates} ytd={p().year_to_date} />
          </section>
          <Show when={data().can_write && p().status === "gebucht"}>
            <section class="card">
              <h2>{t("Auszahlung buchen")}</h2>
              <form id="pay" class="form-grid" onSubmit={pay}>
                <label class="field"><span>{t("Bezahlt von")}</span><AccountSelect name="money" accounts={data().money_accounts} /></label>
                <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={today()} required /></label>
                <div class="actions wide"><button class="btn primary" disabled={paying()}>{t("Als bezahlt buchen")}</button></div>
              </form>
            </section>
          </Show>
          <Show when={data().can_write && (p().status === "gebucht" || p().status === "bezahlt")}>
            <section class="card">
              <h2>{t("Korrigieren")}</h2>
              <p class="small">{p().status === "gebucht"
                ? t("Noch nicht ausbezahlt: die Buchung wird storniert und ein neuer Entwurf mit denselben Zeilen erstellt.")
                : t("Schon ausbezahlt: es entsteht eine Korrekturabrechnung mit den alten Zeilen negativ und den richtigen; ausbezahlt wird die Differenz.")}</p>
              <form id="correct" class="form-grid" onSubmit={correct}>
                <label class="field wide"><span>{t("Grund")}</span><input name="reason" required maxlength={500} /></label>
                <div class="actions wide"><button class="btn" disabled={correcting()}>{t("Korrigieren")}</button></div>
              </form>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
