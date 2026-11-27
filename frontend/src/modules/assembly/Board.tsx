// The board's part of the assembly page: details, agenda, invitation, attendance, decisions,
// minutes, cancelling. Every form is an uncontrolled HTML form read with FormData.
import { createSignal, For, Show, untrack } from "solid-js";
import { api, formData, url } from "../../api";
import { flash } from "../../flash";
import { date, today } from "../../format";
import { t } from "../../i18n";
import { useSubmit } from "../../components/ui";
import { AnswerBadge } from "../groups/ui";
import {
  agendaFromForm, basicsFromForm, computedResult, count, daysBetween, ELECTED, move, RESULTS,
  type AgendaItem, type Detail,
} from "./assembly";
import { BasicsFields } from "./ui";

type Done = () => void;
const at = (d: Detail) => ({ assembly_id: d.assembly.id });

/** Change title, date, place, notes (also after the invitation: the page then asks to invite again). */
export function BasicsCard(props: { data: Detail; done: Done }) {
  const [save, saving] = useSubmit(async (form) => {
    const res = await api.put("/api/assemblies/{assembly_id}", basicsFromForm(new FormData(form)), at(props.data));
    flash(res.message, res.assembly.changed_since_invitation ? "warn" : "ok");
    props.done();
  });
  return (
    <details>
      <summary>{t("Angaben ändern")}</summary>
      <form id="basics" onSubmit={save}>
        <BasicsFields kinds={props.data.kinds ?? {}} assembly={props.data.assembly} />
        <div class="actions"><button class="btn primary" disabled={saving()}>{t("Speichern")}</button></div>
      </form>
    </details>
  );
}

interface Row { key: number; item: Pick<AgendaItem, "id" | "title" | "text" | "kind" | "own_majority"> }

/** The agenda: items with title, kind (information, vote, election), majority and text. */
export function AgendaEditor(props: { data: Detail; done: Done }) {
  let next = 0;
  const [rows, setRows] = createSignal<Row[]>(untrack(() => props.data.assembly.agenda.map((item) => ({ key: next++, item }))));
  const add = () => setRows((r) => [...r, { key: next++, item: { id: "", title: "", text: "", kind: "vote", own_majority: "" } }]);
  const remove = (key: number) => setRows((r) => r.filter((x) => x.key !== key));
  const shift = (key: number, by: -1 | 1) => setRows((r) => move(r, r.findIndex((x) => x.key === key), by));
  const rules = () => props.data.majorities ?? {};
  const [save, saving] = useSubmit(async (form) => {
    const res = await api.put("/api/assemblies/{assembly_id}/agenda", { items: agendaFromForm(new FormData(form)) }, at(props.data));
    flash(res.message, res.assembly.changed_since_invitation ? "warn" : "ok");
    props.done();
  });
  return (
    <form id="agenda" onSubmit={save}>
      <ol class="agenda-edit">
        <For each={rows()}>
          {(row, i) => (
            <li>
              <input type="hidden" name="item_id" value={row.item.id} />
              <div class="agenda-row">
                <input name="item_title" required maxlength={200} defaultValue={row.item.title} aria-label={t("Traktandum")}
                  placeholder={t("Traktandum")} />
                <select name="item_kind" aria-label={t("Art")}>
                  <For each={Object.entries(props.data.item_kinds ?? {})}>{([k, l]) => <option value={k} defaultSelected={row.item.kind === k}>{l}</option>}</For>
                </select>
                <select name="item_majority" aria-label={t("Mehr")}>
                  <option value="">{t("Mehr wie in den Einstellungen")}</option>
                  <For each={Object.entries(rules())}>{([k, l]) => <option value={k} defaultSelected={row.item.own_majority === k}>{l}</option>}</For>
                </select>
                <span class="buttons">
                  <button type="button" class="btn small" title={t("Nach oben")} aria-label={t("Nach oben")} disabled={i() === 0} onClick={() => shift(row.key, -1)}>↑</button>
                  <button type="button" class="btn small" title={t("Nach unten")} aria-label={t("Nach unten")} disabled={i() === rows().length - 1} onClick={() => shift(row.key, 1)}>↓</button>
                  <button type="button" class="btn small" title={t("Traktandum entfernen")} aria-label={t("Traktandum entfernen")} onClick={() => remove(row.key)}>×</button>
                </span>
              </div>
              <textarea name="item_text" rows={2} maxlength={5000} defaultValue={row.item.text}
                placeholder={t("Antrag oder Erläuterung (optional), z.B. der Wortlaut einer Statutenänderung")} />
            </li>
          )}
        </For>
      </ol>
      <div class="actions">
        <button type="button" class="btn" onClick={add}>{t("+ Traktandum")}</button>
        <button class="btn primary" disabled={saving()}>{t("Traktanden speichern")}</button>
      </div>
      <p class="muted small">{t("Beschliessen kann die Versammlung nur über Traktanden, die in der Einladung standen (Art. 67 Abs. 3 ZGB). Wahlen und Abstimmungen gehören deshalb einzeln auf die Liste.")}</p>
    </form>
  );
}

/** Invite all members with a vote: e-mail where there is an address, letters for the others. */
export function InviteCard(props: { data: Detail; done: Done }) {
  const a = () => props.data.assembly;
  const left = () => daysBetween(today(), a().notice_deadline);
  const invited = () => (props.data.invitations ?? []).length > 0;
  const [invite, inviting] = useSubmit(async (form) => {
    const res = await api.post("/api/assemblies/{assembly_id}/invite", { email: formData(form).email === "on" }, at(props.data));
    flash(res.message);
    props.done();
  });
  return (
    <section class="card">
      <h2>{t("Einladung")}</h2>
      <Show when={invited()}>
        <ul class="plain small">
          <For each={props.data.invitations}>
            {(i) => <li>{date(i.date.slice(0, 10))}: {t("%(emails)s per E-Mail, %(letters)s Briefe", { emails: i.emailed, letters: i.letters })} <span class="muted">({i.by})</span></li>}
          </For>
        </ul>
      </Show>
      <Show when={a().changed_since_invitation}>
        <div class="flash warn">{t("Seit der letzten Einladung wurden Angaben oder Traktanden geändert. Bitte nochmals einladen, damit alle den aktuellen Stand haben.")}</div>
      </Show>
      <Show when={a().status === "planned" || a().status === "invited"}>
        <p class={{ small: true, warn: left() < 0 }}>
          {left() >= 0
            ? t("Einladen bis spätestens %(date)s (%(n)s Tage vor der Versammlung, laut Einstellungen); noch %(left)s Tage.", { date: date(a().notice_deadline), n: a().notice_days, left: left() })
            : t("Die Einladungsfrist (%(n)s Tage) ist abgelaufen. Für eine gültige Einladung bitte ein späteres Datum wählen.", { n: a().notice_days })}
        </p>
        <Show when={!a().held}>
          <form id="invite" onSubmit={invite} data-confirm={invited() ? t("Alle Mitglieder nochmals einladen?") : t("Alle stimmberechtigten Mitglieder jetzt einladen?")}>
            <Show when={props.data.mail}>
              <label class="check"><input type="checkbox" name="email" checked /> {t("Per E-Mail an alle mit Adresse, Briefe für die anderen")}</label>
            </Show>
            <div class="actions"><button class="btn primary" disabled={inviting() || !a().agenda.length}>{invited() ? t("Nochmals einladen") : t("Mitglieder einladen")}</button></div>
          </form>
        </Show>
      </Show>
      <div class="actions">
        <a class="btn small" href={url("/api/assemblies/{assembly_id}/invitation.pdf", at(props.data))} target="_blank" rel="noopener">{t("Muster der Einladung (PDF)")}</a>
        <Show when={invited()}>
          <a class="btn small" href={url("/api/assemblies/{assembly_id}/letters.pdf", at(props.data))} target="_blank" rel="noopener">{t("Briefe für Mitglieder ohne E-Mail")}</a>
          <a class="btn small" href={url("/api/assemblies/{assembly_id}/letters.pdf", { ...at(props.data), all: 1 })} target="_blank" rel="noopener">{t("Briefe für alle")}</a>
          <a class="btn small" href={url("/api/assemblies/{assembly_id}/attendance.pdf", at(props.data))} target="_blank" rel="noopener">{t("Präsenzliste zum Unterschreiben (PDF)")}</a>
        </Show>
      </div>
    </section>
  );
}

/** Who is present (members with a vote) and how many guests came. */
export function AttendanceCard(props: { data: Detail; done: Done }) {
  const [save, saving] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = await api.put("/api/assemblies/{assembly_id}/attendance",
      { present: fd.getAll("present").map(String), guests: count(fd.get("guests")) || 0 }, at(props.data));
    flash(res.message);
    props.done();
  });
  return (
    <section class="card">
      <h2>{t("Präsenz")}</h2>
      <form id="attendance" onSubmit={save}>
        <table class="tight">
          <thead><tr><th>{t("Anwesend")}</th><th>{t("Name")}</th><th>{t("Antwort")}</th></tr></thead>
          <tbody>
            <For each={props.data.attendees}>
              {(p) => (
                <tr>
                  <td class="c"><input type="checkbox" name="present" value={p.member_id} defaultChecked={p.present} aria-label={p.name} /></td>
                  <td>{p.name}</td>
                  <td><Show when={p.answer}><AnswerBadge answer={p.answer} /></Show> <span class="small muted">{p.note}</span></td>
                </tr>
              )}
            </For>
          </tbody>
        </table>
        <label class="field"><span>{t("Gäste (ohne Stimmrecht)")}</span>
          <input type="number" name="guests" min="0" defaultValue={props.data.counts.guests} /></label>
        <div class="actions"><button class="btn primary" disabled={saving()}>{t("Präsenz speichern")}</button></div>
      </form>
    </section>
  );
}

/** The decision on one agenda item: counted votes (or just the result), wording, note. */
export function DecisionForm(props: { data: Detail; item: AgendaItem; done: Done }) {
  const it = () => props.item;
  const d = () => it().decision;
  const labels = () => (it().kind === "election" ? ELECTED : RESULTS);
  const [hint, setHint] = createSignal("");
  const recompute = (form: HTMLFormElement) => {
    const fd = new FormData(form);
    const [y, n, ab] = [count(fd.get("yes")), count(fd.get("no")), count(fd.get("abstain"))];
    if (y === null && n === null && ab === null) return setHint("");
    if ([y, n, ab].some((v) => Number.isNaN(v))) return setHint("");
    const r = computedResult(it().majority, y ?? 0, n ?? 0, ab ?? 0, props.data.counts.present);
    setHint(t(labels()[r]));
  };
  // the stored result is preselected when the votes don't simply give it (no counts, or overridden,
  // e.g. a casting vote): "nach den Stimmen" would post "" and the server would recompute it
  const stored = () => {
    const x = d();
    if (!x) return "";
    if (x.yes === null) return x.result;
    const r = computedResult(x.majority || it().majority, x.yes ?? 0, x.no ?? 0, x.abstain ?? 0, props.data.counts.present);
    return x.result === r ? "" : x.result;
  };
  const [save, saving] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const f = formData(form);
    const res = await api.post("/api/assemblies/{assembly_id}/decisions/{item_id}", {
      yes: count(fd.get("yes")), no: count(fd.get("no")), abstain: count(fd.get("abstain")),
      result: f.result ?? "", text: f.text ?? "", note: f.note ?? "",
    }, { ...at(props.data), item_id: it().id });
    flash(res.message);
    props.done();
  });
  const [clear, clearing] = useSubmit(async () => {
    const res = await api.del("/api/assemblies/{assembly_id}/decisions/{item_id}", { ...at(props.data), item_id: it().id });
    flash(res.message);
    props.done();
  });
  return (
    <details class="decision-form">
      <summary>{d() ? t("Beschluss ändern") : it().kind === "election" ? t("Wahl erfassen") : t("Abstimmung erfassen")}</summary>
      <form onSubmit={save} onInput={(e) => recompute(e.currentTarget)}>
        <Show when={it().kind === "election"} fallback={
          <label class="field"><span>{t("Beschluss (Wortlaut, optional)")}</span><textarea name="text" rows={2} defaultValue={d()?.text ?? ""} /></label>
        }>
          <label class="field"><span>{t("Gewählt (Name, Funktion)")}</span><textarea name="text" rows={2} required defaultValue={d()?.text ?? ""} /></label>
        </Show>
        <div class="votes">
          <label><span>{t("Ja")}</span><input type="number" min="0" name="yes" defaultValue={d()?.yes ?? ""} /></label>
          <label><span>{t("Nein")}</span><input type="number" min="0" name="no" defaultValue={d()?.no ?? ""} /></label>
          <label><span>{t("Enthaltungen")}</span><input type="number" min="0" name="abstain" defaultValue={d()?.abstain ?? ""} /></label>
          <label><span>{t("Ergebnis")}</span>
            <select name="result">
              <option value="">{hint() ? t("nach den Stimmen: %(result)s", { result: hint() }) : t("nach den Stimmen")}</option>
              <For each={Object.entries(labels())}>{([k, l]) => <option value={k} defaultSelected={stored() === k}>{t(l)}</option>}</For>
            </select></label>
        </div>
        <label class="field"><span>{t("Vermerk (z.B. Stichentscheid, einstimmig, mit Applaus)")}</span>
          <input name="note" maxlength={2000} defaultValue={d()?.note ?? ""} /></label>
        <p class="muted small">{t("Mehr: %(rule)s. Ohne gezählte Stimmen bitte das Ergebnis wählen.", { rule: it().majority_label })}</p>
        <div class="actions">
          <button class="btn primary" disabled={saving()}>{t("Beschluss speichern")}</button>
        </div>
      </form>
      <Show when={d()}>
        <form onSubmit={clear} data-confirm={t("Beschluss zu «%(title)s» entfernen?", { title: it().title })}>
          <button class="btn small danger-outline" disabled={clearing()}>{t("Beschluss entfernen")}</button>
        </form>
      </Show>
    </details>
  );
}

/** The minutes: written here (from a draft with attendance and decisions), then approved. */
export function MinutesCard(props: { data: Detail; done: Done }) {
  const a = () => props.data.assembly;
  const [save, saving] = useSubmit(async (form) => {
    const res = await api.put("/api/assemblies/{assembly_id}/minutes", { text: formData(form).text ?? "" }, at(props.data));
    flash(res.message);
    props.done();
  });
  const [approve, approving] = useSubmit(async (form) => {
    const res = await api.post("/api/assemblies/{assembly_id}/minutes/approve", { date: formData(form).date ?? "" }, at(props.data));
    flash(res.message);
    props.done();
  });
  return (
    <section class="card">
      <h2>{t("Protokoll")}</h2>
      <form id="minutes" onSubmit={save}>
        <Show when={!a().has_minutes}>
          <p class="muted small">{t("Ein Entwurf mit Präsenz und Beschlüssen ist vorbereitet. Ergänze Vorsitz, Protokollführung und die Diskussion.")}</p>
        </Show>
        {/* a new textarea after each save, so the stored text shows */}
        <For each={[`${a().has_minutes}-${props.data.minutes?.length ?? 0}`]}>
          {() => <textarea name="text" rows={18} class="minutes" defaultValue={props.data.minutes ?? props.data.minutes_draft ?? ""} />}
        </For>
        <div class="actions"><button class="btn primary" disabled={saving()}>{t("Protokoll speichern")}</button></div>
      </form>
      <Show when={a().has_minutes}>
        <form id="approve" class="form-grid" onSubmit={approve}
          data-confirm={t("Protokoll genehmigen? Danach ist die Versammlung abgeschlossen und kann nicht mehr geändert werden.")}>
          <label class="field"><span>{t("Genehmigt am")}</span><input type="date" name="date" defaultValue={today()} max={today()} required /></label>
          <div class="actions wide"><button class="btn" disabled={approving()}>{t("Protokoll genehmigen und Versammlung abschliessen")}</button></div>
        </form>
        <p class="muted small">{t("Das Protokoll liegt als Dokument im Datenarchiv (documents/<Jahr>/assembly/). Die Mitglieder sehen es, sobald es genehmigt ist.")}</p>
      </Show>
    </section>
  );
}

/** Cancel the assembly (only before any decision); members who were invited can be told by e-mail. */
export function CancelCard(props: { data: Detail; done: Done }) {
  const a = () => props.data.assembly;
  const [cancel, cancelling] = useSubmit(async (form) => {
    const res = await api.post("/api/assemblies/{assembly_id}/cancel", { email: formData(form).email === "on" }, at(props.data));
    flash(res.message);
    props.done();
  });
  return (
    <form id="cancel" onSubmit={cancel} data-confirm={t("Versammlung «%(title)s» absagen?", { title: a().title })}>
      <Show when={props.data.mail && a().status === "invited"}>
        <label class="check"><input type="checkbox" name="email" checked /> {t("Absage auch per E-Mail senden")}</label>
      </Show>
      <div class="actions"><button class="btn danger-outline" disabled={cancelling()}>{t("Versammlung absagen")}</button></div>
    </form>
  );
}
