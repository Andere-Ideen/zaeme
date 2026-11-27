import { For, refresh, Show } from "solid-js";
import { useParams } from "@solidjs/router";
import { api, url } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date, money } from "../../format";
import { t } from "../../i18n";
import { can, user } from "../../session";
import { useTitle } from "../../title";
import { AccountSelect, StatusBadge, useAction, useSubmit } from "../../components/ui";

/** One expense claim with its receipt; the treasurer approves (books it) or rejects it with a reason,
 * the member whose claim it is can withdraw it until then. */
export default function Claim() {
  const params = useParams<{ id: string }>();
  const data = useData(() => api.get("/api/expenses/{claim_id}", { claim_id: params.id }));
  const c = () => data().claim;
  const title = () => c().kind === "work" ? t("Arbeit %(id)s", { id: c().id }) : t("Spesen %(id)s", { id: c().id });
  useTitle(title);
  const receipt = () => url("/api/expenses/{claim_id}/receipt", { claim_id: c().id });
  const open = () => c().status === "eingereicht" && can("finance.write");
  const mine = () => c().status === "eingereicht" && !!c().member_id && c().member_id === user()?.member_id;
  const [withdraw, withdrawing] = useAction(async () => {
    flash((await api.post("/api/expenses/{claim_id}/withdraw", {}, { claim_id: c().id })).message);
    refresh(data);
  }, () => t("Spesen %(id)s zurückziehen? Sie werden dann nicht ausbezahlt.", { id: c().id }));
  const [approve, approving] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.post("/api/expenses/{claim_id}/approve", {
      account: String(fd.get("account") ?? ""), date: String(fd.get("date") ?? ""), project: String(fd.get("project") ?? ""),
    }, { claim_id: c().id });
    flash(res.message);
    refresh(data);
  });
  const [reject, rejecting] = useSubmit(async (form) => {
    const res = await api.post("/api/expenses/{claim_id}/reject", { reason: String(new FormData(form).get("reason") ?? "") }, { claim_id: c().id });
    flash(res.message);
    refresh(data);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{title()} <StatusBadge status={c().status} label={c().status_label} /></h1>
        <div class="actions">
          <Show when={mine()}><button type="button" class="btn" disabled={withdrawing()} onClick={() => withdraw()}>{t("Zurückziehen")}</button></Show>
          <Show when={can("finance.read")} fallback={<a class="btn" href="/expenses">{t("Meine Spesen")}</a>}>
            <a class="btn" href="/finance/expenses">{t("Alle Spesen")}</a></Show>
        </div>
      </div>
      <div class="grid two">
        <section class="card">
          <dl class="kv">
            <dt>{c().external ? t("Externe Person") : t("Mitglied")}</dt><dd>{c().member_name} ({c().member_id})</dd>
            <dt>{t("Art")}</dt><dd>{c().kind_label}</dd>
            <dt>{c().kind === "work" ? t("Datum der Arbeit") : t("Datum der Ausgabe")}</dt><dd>{date(c().date)}</dd>
            <Show when={c().hours}><dt>{t("Stunden")}</dt><dd class="num">{c().hours}</dd></Show>
            <Show when={c().rate}><dt>{t("Stundenansatz")}</dt><dd class="num">{money(c().rate ?? "")}</dd></Show>
            <dt>{t("Betrag")}</dt><dd class="num">{money(c().amount)}</dd>
            <Show when={c().kind === "work"}><dt>{t("Selbständig erwerbend")}</dt><dd>{c().self_employed ? t("ja") : t("nein")}</dd></Show>
            <dt>{t("Text")}</dt><dd>{c().text}</dd>
            <dt>{t("Eingereicht")}</dt><dd>{date(c().submitted.slice(0, 10))}</dd>
            <dt>{t("IBAN")}</dt><dd>{c().has_iban ? t("vorhanden") : t("fehlt – das Mitglied trägt sie unter «Meine Daten» ein")}</dd>
            <Show when={c().decided}><dt>{t("Entschieden")}</dt><dd>{date(c().decided?.slice(0, 10))} · {c().decided_by}
              <Show when={c().self_approved}> <span class="badge self-approved" title={t("Genehmigt vom Mitglied, dem die Spesen zustehen")}>{t("selbst genehmigt")}</span></Show></dd></Show>
            <Show when={c().withdrawn}><dt>{t("Zurückgezogen")}</dt><dd>{date(c().withdrawn?.slice(0, 10))}</dd></Show>
            <Show when={c().reason}><dt>{t("Grund")}</dt><dd>{c().reason}</dd></Show>
            <Show when={c().account_label}><dt>{t("Konto")}</dt><dd>{c().account_label}</dd></Show>
            <Show when={c().project_label}><dt>{t("Projekt")}</dt><dd>{c().project_label}</dd></Show>
            <Show when={c().txn_id}><dt>{t("Buchung")}</dt><dd><a class="mono" href={`/finance/txn/${c().txn_id}`}>{c().txn_id}</a></dd></Show>
            <Show when={c().payment_id}><dt>{t("Auszahlung")}</dt><dd><a class="mono" href={`/finance/txn/${c().payment_id}`}>{c().payment_id}</a>
              <Show when={c().self_paid}> <span class="badge self-paid" title={t("Ausbezahlt vom Mitglied, dem die Spesen zustehen")}>{t("selbst ausbezahlt")}</span></Show></dd></Show>
          </dl>
          <Show when={open()}>
            <h2>{t("Genehmigen und buchen")}</h2>
            <Show when={c().wage_hint}><div class="flash warn">{c().wage_hint}
              <Show when={c().work_year}> {t("Für Arbeit abgerechnet im Jahr %(year)s: %(amount)s.", { year: c().date.slice(0, 4), amount: money(c().work_year ?? "") })}</Show></div></Show>
            <form id="approve" class="form-grid" onSubmit={approve}>
              <label class="field"><span>{t("Aufwandkonto")}</span>
                <AccountSelect name="account" accounts={data().expense_accounts} empty={t("Bitte wählen…")} /></label>
              <label class="field"><span>{t("Buchungsdatum")}</span><input type="date" name="date" defaultValue={c().date} required /></label>
              <Show when={data().projects.length}>
                <label class="field"><span>{t("Projekt (optional)")}</span>
                  <select name="project"><option value="">{t("kein Projekt")}</option>
                    <For each={data().projects}>{(p) => <option value={p.key}>{p.label}</option>}</For></select></label>
              </Show>
              <div class="actions wide"><button class="btn primary" disabled={approving()}>{t("Genehmigen")}</button></div>
            </form>
            <p class="muted small">{t("Gebucht wird Aufwand an «Verbindlichkeiten» gegenüber dem Mitglied, mit der Quittung als Beleg. Die Auszahlung buchst du danach unter «Alle Spesen».")}</p>
            <h2>{t("Ablehnen")}</h2>
            <form id="reject" class="form-grid" onSubmit={reject} data-confirm={t("Spesen ablehnen?")}>
              <label class="field wide"><span>{t("Grund (das Mitglied sieht ihn)")}</span><input name="reason" required maxlength={500} /></label>
              <div class="actions wide"><button class="btn danger-outline" disabled={rejecting()}>{t("Ablehnen")}</button></div>
            </form>
          </Show>
        </section>
        <section class="card">
          <h2>{c().generated ? t("Arbeitsrapport") : c().kind === "work" ? t("Rechnung") : t("Quittung")}</h2>
          <Show when={c().receipt_image}>
            <a href={receipt()} target="_blank" rel="noopener"><img class="receipt" src={receipt()} alt={t("Quittung")} /></a>
          </Show>
          <div class="actions">
            <a class="btn" href={receipt()} target="_blank" rel="noopener">{t("Öffnen")}</a>
            <a class="btn" href={`${receipt()}?download=1`} download>{t("Herunterladen")}</a>
          </div>
          <p class="muted small">{c().receipt_name}</p>
        </section>
      </div>
    </>
  );
}
