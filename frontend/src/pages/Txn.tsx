import { refresh, Show, For } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, fields, query } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { date, money, today } from "../format";
import { t } from "../i18n";
import { can } from "../session";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";
import { projectChoices } from "../projects";

const IMAGE = /\.(png|jpe?g|webp)$/i;

export default function Txn(props: { params: { id?: string } }) {
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/finance/transactions/{txn_id}", { txn_id: props.params.id ?? "" }));
  useTitle(() => `${t("Beleg")} ${props.params.id}`);
  const doc = () => `/api/finance/transactions/${encodeURIComponent(props.params.id ?? "")}/document`;
  const [reverse, reversing] = useSubmit(async (form) => {
    const res = await api.post("/api/finance/transactions/{txn_id}/reverse", fields(form, "date", "reason"), { txn_id: props.params.id ?? "" });
    const target = `/finance/txn/${res.id}`;
    flash(res.message, "ok", target);
    navigate(target);
    refresh(data);
  });
  const [move, moving] = useSubmit(async (form) => {
    const res = await api.post("/api/finance/transactions/{txn_id}/project", fields(form, "project", "reason"), { txn_id: props.params.id ?? "" });
    const target = `/finance/txn/${res.id}`;
    flash(res.message, "ok", target);
    navigate(target);
    refresh(data);
  });
  const canMove = () => can("finance.write") && data().movable && (data().projects.length > 0 || !!data().txn.project);
  return (
    <>
      <div class="pagehead">
        <h1>{t("Beleg")} <span class="mono">{data().txn.id}</span></h1>
        <a class="btn" href="/finance/journal">{t("← Journal")}</a>
      </div>
      <div class="grid two">
        <section class="card">
          <dl class="kv">
            <dt>{t("Datum")}</dt><dd>{date(data().txn.date)}</dd>
            <dt>{t("Text")}</dt><dd>{data().txn.narration}</dd>
            <Show when={data().txn.payee}><dt>{t("Partner")}</dt><dd>{data().txn.payee}</dd></Show>
            <Show when={data().txn.project}>
              <dt>{t("Projekt")}</dt><dd><a href={`/finance/journal${query({ project: data().txn.project })}`}>{data().project_label}</a></dd>
            </Show>
            <Show when={data().txn.meta.replaces}><dt>{t("Ersetzt")}</dt><dd><a href={`/finance/txn/${data().txn.meta.replaces}`}>{data().txn.meta.replaces}</a></dd></Show>
            <Show when={data().txn.meta.invoice}><dt>{t("Rechnung")}</dt><dd><a href={`/invoices/${data().txn.meta.invoice}`}>{data().txn.meta.invoice}</a></dd></Show>
            <Show when={data().txn.meta.member && can("members.read")}>
              <dt>{t("Mitglied")}</dt><dd><a href={`/members/${data().txn.meta.member}`}>{data().txn.meta.member}</a></dd>
            </Show>
            <Show when={data().txn.meta.reverses}><dt>{t("Storniert")}</dt><dd><a href={`/finance/txn/${data().txn.meta.reverses}`}>{data().txn.meta.reverses}</a></dd></Show>
            <Show when={data().txn.reversed_by}><dt>{t("Storno durch")}</dt><dd><a href={`/finance/txn/${data().txn.reversed_by}`}>{data().txn.reversed_by}</a></dd></Show>
            <Show when={data().txn.meta.user}><dt>{t("Erfasst von")}</dt><dd>{data().txn.meta.user}</dd></Show>
            <Show when={data().txn.source}><dt>{t("Quelle")}</dt><dd class="mono small">{data().txn.source}</dd></Show>
          </dl>
          <table>
            <thead><tr><th>{t("Konto")}</th><th class="r">{t("Soll")}</th><th class="r">{t("Haben")}</th></tr></thead>
            <tbody>
              <For each={data().txn.postings}>
                {(p) => (
                  <tr><td>{p.label}</td>
                    <td class="r num">{Number(p.amount) > 0 ? money(p.amount) : ""}</td>
                    <td class="r num">{Number(p.amount) < 0 ? money(-Number(p.amount)) : ""}</td></tr>
                )}
              </For>
            </tbody>
          </table>
        </section>
        <div>
          <Show when={data().txn.document}>
            <section class="card">
              <h2>{t("Beleg-Dokument")}</h2>
              <p class="mono small">{data().txn.document}</p>
              <Show when={IMAGE.test(data().txn.document ?? "")}><img class="receipt" src={doc()} alt={t("Beleg")} /></Show>
              <div class="actions">
                <a class="btn" href={doc()} target="_blank" rel="noopener">{t("Öffnen")}</a>
                <a class="btn" href={`${doc()}?download=1`} download>{t("Herunterladen")}</a>
              </div>
            </section>
          </Show>
          <Show when={canMove()}>
            <section class="card">
              <h2>{t("Projekt ändern")}</h2>
              <p class="muted small">{t("Die Buchung wird storniert und mit dem neuen Projekt gleich wieder gebucht (zwei neue Belege, ein Eintrag in der Geschichte).")}</p>
              <form onSubmit={move}>
                <label class="field"><span>{t("Neues Projekt")}</span>
                  <select name="project"><option value="">{t("kein Projekt")}</option>
                    <For each={projectChoices(data().projects, data().txn.project, data().project_label)}>
                      {(p) => <option value={p.key} defaultSelected={p.key === data().txn.project}>{p.label}</option>}
                    </For></select></label>
                <label class="field"><span>{t("Grund")}</span><input name="reason" placeholder={t("z.B. falsches Projekt")} /></label>
                <button class="btn" disabled={moving()}>{t("Projekt ändern")}</button>
              </form>
            </section>
          </Show>
          <Show when={can("finance.write") && !data().txn.reversed_by && data().txn.kind !== "storno"}>
            <section class="card">
              <h2>{t("Stornieren")}</h2>
              <p class="muted small">{t("Buchungen werden nicht gelöscht. Ein Storno bucht die Gegenbuchung; danach kann korrekt neu gebucht werden.")}</p>
              <form onSubmit={reverse} data-confirm={t("Buchung %(id)s wirklich stornieren?", { id: data().txn.id })}>
                <label class="field"><span>{t("Grund")}</span><input name="reason" placeholder={t("z.B. falscher Betrag")} /></label>
                <label class="field"><span>{t("Storno-Datum")}</span><input type="date" name="date" defaultValue={today()} /></label>
                <button class="btn danger" disabled={reversing()}>{t("Stornieren")}</button>
              </form>
            </section>
          </Show>
        </div>
      </div>
    </>
  );
}
