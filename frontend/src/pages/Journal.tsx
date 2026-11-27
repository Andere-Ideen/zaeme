import { For, Show } from "solid-js";
import { useSearchParams } from "@solidjs/router";
import { api, query } from "../api";
import { useData } from "../data";
import { date } from "../format";
import { t } from "../i18n";
import { useTitle } from "../title";
import { Amount, FyPicker } from "../components/ui";

export default function Journal() {
  const [search, setSearch] = useSearchParams<{ fy: string; account: string; project: string }>();
  const data = useData(() => api.get("/api/finance/journal", { fy: search.fy, account: search.account, project: search.project }));
  useTitle(() => (search.account ? search.account : search.project ? t("Projekt %(project)s", { project: search.project }) : t("Journal")));
  return (
    <>
      <div class="pagehead">
        <h1>
          {data().account ? t("Kontoblatt %(account)s", { account: data().account_label }) : t("Journal")}{" "}
          <Show when={data().project}> · {t("Projekt %(project)s", { project: data().project_label })}</Show>{" "}
          <span class="muted">{data().fy}</span>
        </h1>
        <div class="actions">
          <FyPicker fys={data().fys} fy={data().fy} />
          <select onChange={(e) => setSearch({ account: e.currentTarget.value || undefined })}>
            <option value="">{t("Alle Konten (Journal)")}</option>
            <For each={data().accounts}>{(a) => <option value={a.name} selected={a.name === data().account}>{a.display}</option>}</For>
          </select>
          <Show when={data().projects.length}>
            <select onChange={(e) => setSearch({ project: e.currentTarget.value || undefined })} aria-label={t("Projekt")}>
              <option value="">{t("Alle Projekte")}</option>
              <For each={data().projects}>{(p) => <option value={p.key} selected={p.key === data().project}>{p.label}</option>}</For>
            </select>
          </Show>
          <a class="btn" href={`/api/finance/journal${query({ fy: data().fy, account: data().account, project: data().project, format: "csv" })}`} download>CSV</a>
        </div>
      </div>
      <div class="card flush">
        <table class="list">
          <thead>
            <tr><th>{t("Beleg")}</th><th>{t("Datum")}</th><th>{t("Text")}</th><th>{t("Konten")}</th><th class="r">{t("Betrag")}</th>
              <Show when={data().opening != null}><th class="r">{t("Saldo")}</th></Show></tr>
          </thead>
          <tbody>
            <Show when={data().opening != null}>
              <tr class="muted"><td /><td /><td>{t("Saldovortrag")}</td><td /><td /><td class="r"><Amount value={data().opening} /></td></tr>
            </Show>
            <For each={data().rows} fallback={<tr><td colspan={6} class="muted">{t("Keine Buchungen.")}</td></tr>}>
              {(row) => (
                <tr class={{ struck: !!row.txn.reversed_by }}>
                  <td class="mono"><a href={`/finance/txn/${row.txn.id}`}>{row.txn.id}</a></td>
                  <td>{date(row.txn.date)}</td>
                  <td>{row.txn.narration}<Show when={row.txn.payee}> <span class="muted">· {row.txn.payee}</span></Show><Show when={row.txn.document}> 📎</Show>
                    <Show when={row.txn.project && !data().project}> <span class="badge">{data().projects.find((p) => p.key === row.txn.project)?.label ?? row.txn.project}</span></Show></td>
                  <td class="small">{row.txn.postings.filter((p) => !data().account || p.account !== data().account).map((p) => p.label).join(", ")}</td>
                  <td class="r"><Amount value={row.amount} /></td>
                  <Show when={data().opening != null}><td class="r"><Amount value={row.balance} /></td></Show>
                </tr>
              )}
            </For>
          </tbody>
        </table>
      </div>
    </>
  );
}
