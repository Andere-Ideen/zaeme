import { For, Show } from "solid-js";
import { api } from "../api";
import { useData } from "../data";
import { date, money } from "../format";
import { lang, t } from "../i18n";
import { can, getMeta, has, user } from "../session";
import { useTitle } from "../title";
import { Amount, StatusBadge } from "../components/ui";
import { ModuleDashboard } from "../components/ModuleSlots";
import { MeetingBadge, When } from "../modules/groups/ui";
import { formatWhen, weekday } from "../modules/groups/meetings";
import { ANSWERS } from "../modules/assembly/assembly";
import { DocLinks } from "../modules/documents/DocLinks";
import { MyLoans } from "../modules/inventory/Loans";
import { EmploymentCard } from "../modules/employment/Mine";

export default function Dashboard() {
  useTitle(() => t("Übersicht"));
  const data = useData(() => api.get("/api/dashboard"));
  const meta = useData(() => getMeta(lang()));
  // the dates card must never break the dashboard
  const dates = useData(() => (has("groups") ? api.get("/api/meetings") : Promise.reject())
    .catch(() => ({ upcoming: [], polls: [] })));
  return (
    <>
      <h1>{t("Grüezi %(name)s", { name: data().me?.first_name || user()?.username })}</h1>
      <Show when={data().finance?.errors?.length}>
        <div class="flash error">
          {t("Die Buchhaltung meldet %(n)s Fehler (z.B. nach manueller Bearbeitung):", { n: data().finance?.errors.length })}{" "}
          <code>{data().finance?.errors[0]}</code>
        </div>
      </Show>
      <div class="grid">
        <section class="card">
          <h2>{t("Meine Mitgliedschaft")}</h2>
          <Show when={data().me} fallback={<p class="muted">{t("Kein Mitgliederdatensatz verknüpft.")}</p>}>
            {(me) => (
              <>
                <dl class="kv">
                  <dt>{t("Mitglied-Nr.")}</dt><dd>{me().id}</dd>
                  <dt>{t("Kategorie")}</dt><dd>{me().category_label}</dd>
                  <dt>{t("Status")}</dt>
                  <dd>{me().status_label}<Show when={me().left}> {t("per %(date)s", { date: date(me().left) })}</Show></dd>
                  <dt>{t("Mitglied seit")}</dt><dd>{date(me().joined)}</dd>
                </dl>
                <a class="btn" href="/me">{t("Meine Daten ansehen & ändern")}</a>
              </>
            )}
          </Show>
        </section>

        <Show when={has("invoices")}>
        <section class="card">
          <h2>{t("Offene Rechnungen")}</h2>
          <Show when={data().my_invoices.length || data().household_invoices?.length}
            fallback={<p class="muted">{t("Keine offenen Rechnungen – merci!")}</p>}>
            <ul class="plain">
              <For each={data().my_invoices}>
                {(i) => (
                  <li><a href={`/invoices/${i.number}`}>{i.text}</a>
                    <span class="num">{money(i.open)} {meta().currency}</span> <StatusBadge status={i.status} label={i.status_label} /></li>
                )}
              </For>
              <For each={data().household_invoices ?? []}>
                {(i) => (
                  <li class="household-invoice">{i.text} <span class="muted small">{t("an %(name)s (Haushalt)", { name: i.member_name })}</span>
                    <span class="num">{money(i.open)} {meta().currency}</span> <StatusBadge status={i.status} label={i.status_label} /></li>
                )}
              </For>
            </ul>
          </Show>
        </section>
        </Show>

        <Show when={has("groups")}>
        <section class="card">
          <h2>{t("Nächste Termine")}</h2>
          <Show when={dates().upcoming.length} fallback={<p class="muted">{t("Keine Termine geplant.")}</p>}>
            <ul class="plain">
              <For each={dates().upcoming.slice(0, 5)}>
                {(m) => (
                  <li><span class="when">{weekday(m.start, lang())} <When meeting={m} /></span>
                    <a href={`/groups/${encodeURIComponent(m.group.key)}/meetings/${encodeURIComponent(m.id)}`}>{m.title}</a>
                    <span class="muted small">{m.group.name}</span> <MeetingBadge status={m.status} /></li>
                )}
              </For>
            </ul>
          </Show>
          <Show when={dates().polls.length}>
            <p class="small"><a href="/dates">{t("%(n)s offene Terminumfragen", { n: dates().polls.length })}</a></p>
          </Show>
          <a class="btn" href="/dates">{t("Alle Termine")}</a>
        </section>
        </Show>

        <Show when={data().assembly}>
          {(ga) => (
            <section class="card">
              <h2>{t("Nächste Generalversammlung")}</h2>
              <p><a href={`/assembly/${encodeURIComponent(ga().id)}`}><strong>{ga().title}</strong></a><br />
                <span class="num">{weekday(ga().start, lang())} {formatWhen(ga().start, ga().end)}</span>
                <Show when={ga().location}><br /><span class="muted">{ga().location}</span></Show></p>
              <p>
                <Show when={ga().my_answer} fallback={<span class="muted">{t("Bitte melde dich an oder ab.")}</span>}>
                  <span class={["badge", `a-${ga().my_answer}`]}>{t(ANSWERS[ga().my_answer ?? ""] ?? "")}</span>
                </Show>
              </p>
              <a class="btn" href={`/assembly/${encodeURIComponent(ga().id)}`}>{t("Einladung und Traktanden")}</a>
            </section>
          )}
        </Show>

        <Show when={has("inventory") && data().my_loans?.length}>
          <section class="card" id="dash-my-loans">
            <h2>{t("Bei mir ausgeliehen")}</h2>
            <MyLoans loans={data().my_loans ?? []} />
            <a class="btn" href="/me#my-loans">{t("Meine Daten")}</a>
          </section>
        </Show>

        <Show when={has("documents") && data().documents?.length}>
          <section class="card" id="dash-documents">
            <h2>{t("Neue Dokumente")}</h2>
            <DocLinks docs={data().documents ?? []} />
            <a class="btn" href="/documents">{t("Alle Dokumente")}</a>
          </section>
        </Show>

        <Show when={data().expenses}>
          {(x) => (
            <section class="card" id="open-claims">
              <h2>{t("Offene Spesen")}</h2>
              <Show when={x().submitted_count} fallback={<p class="muted">{t("Keine Spesen zu prüfen.")}</p>}>
                <p>{t("Zu prüfen: %(n)s (%(total)s %(currency)s)", { n: x().submitted_count, total: money(x().submitted_sum), currency: meta().currency })}</p>
                <ul class="plain">
                  <For each={x().submitted}>
                    {(c) => (
                      <li><a href={`/finance/expenses/${encodeURIComponent(c.id)}`}>{c.text}</a> <span class="muted small">{c.member_name}</span>
                        <span class="num">{money(c.amount)} {meta().currency}</span></li>
                    )}
                  </For>
                </ul>
              </Show>
              <Show when={x().payable_count}>
                <p class="small"><a href="/finance/expenses?status=genehmigt">
                  {t("Genehmigt, noch nicht ausbezahlt: %(n)s (%(total)s %(currency)s)", { n: x().payable_count, total: money(x().payable_sum), currency: meta().currency })}</a></p>
              </Show>
              <a class="btn" href="/finance/expenses?status=eingereicht">{t("Alle Spesen")}</a>
            </section>
          )}
        </Show>

        <Show when={data().members}>
          {(m) => (
            <section class="card">
              <h2>{t("Mitglieder")}</h2>
              <div class="stats">
                <div><strong>{m().counts.active + m().counts.resigning}</strong><span>{t("aktuelle Mitglieder")}</span></div>
                <a href="/members?status=applicant"><strong>{m().counts.applicant}</strong><span>{t("Beitrittsgesuche")}</span></a>
                <div><strong>{m().counts.resigning}</strong><span>{t("Austritte erklärt")}</span></div>
              </div>
              <Show when={m().by_category.length}>
                <ul class="plain small">
                  <For each={m().by_category}>{(c) => <li>{c.label}: {c.count}</li>}</For>
                </ul>
              </Show>
              <Show when={m().resigning.length}>
                <h3>{t("Austritte")}</h3>
                <ul class="plain small">
                  <For each={m().resigning}>
                    {(r) => <li><a href={`/members/${r.id}`}>{r.name}</a> {t("per %(date)s", { date: date(r.left) })}</li>}
                  </For>
                </ul>
              </Show>
              <a class="btn" href="/members">{t("Mitgliederliste")}</a>
            </section>
          )}
        </Show>

        <Show when={data().inventory}>
          {(inv) => (
            <section class="card" id="dash-inventory">
              <h2>{t("Inventar")}</h2>
              <p>{t("Ausgeliehen: %(n)s von %(total)s Gegenständen", { n: inv().lent, total: inv().items })}</p>
              <Show when={inv().rows.length}>
                <ul class="plain small">
                  <For each={inv().rows}>
                    {(i) => (
                      <li><a href={`/inventory/${encodeURIComponent(i.id)}`}>{i.name}</a> <span class="muted">{i.holder?.name || i.holder?.id}</span>
                        {" "}<span class="muted">{t("seit %(date)s", { date: date(i.since) })}</span></li>
                    )}
                  </For>
                </ul>
              </Show>
              <a class="btn" href="/inventory">{t("Inventar")}</a>
            </section>
          )}
        </Show>

        <Show when={data().finance}>
          {(f) => (
            <section class="card">
              <h2>{t("Finanzen %(year)s", { year: f().fy })}</h2>
              <table class="tight">
                <tbody>
                  <For each={f().money}>
                    {(row) => <tr><td>{row.account.display}</td><td class="r"><Amount value={row.balance} /></td></tr>}
                  </For>
                  <tr class="sum"><td>{t("Ergebnis laufendes Jahr")}</td><td class="r"><Amount value={f().result} /></td></tr>
                  <Show when={has("invoices")}>
                    <tr><td>{t("Offene Forderungen (%(n)s)", { n: f().open_count })}</td><td class="r"><Amount value={f().open_total} /></td></tr>
                  </Show>
                </tbody>
              </table>
              <div class="actions">
                <Show when={can("finance.write")}><a class="btn primary" href="/finance/book">{t("Buchung erfassen")}</a></Show>
                <a class="btn" href="/reports">{t("Jahresrechnung")}</a>
              </div>
            </section>
          )}
        </Show>
        <Show when={has("employment")}><EmploymentCard /></Show>
        <ModuleDashboard />
      </div>
    </>
  );
}
