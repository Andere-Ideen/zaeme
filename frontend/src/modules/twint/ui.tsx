// TWINT codes: the card with the QR code, the form, and the codes on a group's or an event's page.
import { createSignal, For, refresh, Show } from "solid-js";
import { api, url, type Model } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { t } from "../../i18n";
import { AccountSelect, useSubmit } from "../../components/ui";

export type Code = Model<"TwintCode">;
export type CodeList = Model<"TwintList">;

/** Where the QR code of a code comes from: Zäme draws it from the payment link, else TWINT's own sticker. */
export function qrSource(code: { id: string; link: string; has_image: boolean; image_type: string | null }, publicPage = false): string | null {
  const p = { code_id: code.id };
  if (code.link) return publicPage ? url("/api/public/twint/{code_id}/qr.svg", p) : url("/api/twint/{code_id}/qr.svg", p);
  if (code.has_image && code.image_type !== "pdf") {
    return publicPage ? url("/api/public/twint/{code_id}/image", p) : url("/api/twint/{code_id}/image", p);
  }
  return null;
}

/** One code: its QR code, the link to pay on the phone, the poster to print. */
export function CodeCard(props: { code: Code | Model<"TwintPublicCode">; publicPage?: boolean; children?: unknown }) {
  const src = () => qrSource(props.code, props.publicPage);
  return (
    <div class="twint-code">
      <Show when={src()} fallback={<p class="muted small">{t("Der Code ist ein PDF von TWINT: zum Ausdrucken herunterladen.")}</p>}>
        <img class="twint-qr" src={src()!} alt={t("TWINT-QR-Code: %(name)s", { name: props.code.name })} width="180" height="180" />
      </Show>
      <div>
        <strong>{props.code.name}</strong>
        <Show when={props.code.link}>
          <p><a class="btn small" href={props.code.link} target="_blank" rel="noopener noreferrer">{t("Mit TWINT bezahlen")}</a></p>
        </Show>
        <Show when={!props.publicPage}>
          <p><a class="btn small" href={url("/api/twint/{code_id}/poster.pdf", { code_id: props.code.id })} download>{t("Zum Ausdrucken (PDF)")}</a></p>
        </Show>
        {props.children as never}
      </div>
    </div>
  );
}

/** The choices plus the code's current one when it is not among them. */
export function withCurrent(list: { key: string; label: string }[], key?: string | null, label?: string | null) {
  return key && !list.some((x) => x.key === key) ? [...list, { key, label: label || key }] : list;
}

/** The form of a code. `fixed`: the group or event it belongs to (on that page). */
export function CodeForm(props: {
  code?: Code; list: CodeList; fixed?: { group?: string; event?: string }; onSaved: () => void; onCancel?: () => void;
}) {
  const c = () => props.code;
  // the code's own group and event stay choosable, also when past or not in the lists (else a save would drop them)
  const groups = () => withCurrent(props.list.groups, c()?.group, c()?.group_name);
  const events = () => withCurrent(props.list.events, c()?.event, c()?.event_title);
  // a project closed since stays the code's own (the list has the active ones only)
  const projects = () => withCurrent(props.list.projects, c()?.project, c()?.project_label);
  const [save, busy] = useSubmit(async (form) => {
    const fd = new FormData(form);
    const res = c() ? await api.put("/api/twint/{code_id}", fd, { code_id: c()!.id }) : await api.post("/api/twint", fd);
    flash(res.message);
    if (!c()) form.reset();
    props.onSaved();
  });
  return (
    <form class="form-grid" onSubmit={save}>
      <label class="field wide"><span>{t("Name")}</span>
        <input name="name" required maxlength={120} defaultValue={c()?.name ?? ""} placeholder={t("z.B. Kuchenverkauf Sommerfest")} /></label>
      <label class="field wide"><span>{t("Zahlungslink von TWINT (https://…)")}</span>
        <input name="link" type="url" maxlength={500} defaultValue={c()?.link ?? ""} placeholder="https://" /></label>
      <label class="field wide"><span>{c()?.has_image ? t("Anderes Bild des QR-Codes (optional)") : t("Oder: der QR-Code von TWINT als Bild oder PDF")}</span>
        <input type="file" name="image" accept=".png,.jpg,.jpeg,.webp,.pdf,image/png,image/jpeg,image/webp,application/pdf" /></label>
      <Show when={props.fixed} fallback={<>
        <Show when={groups().length}>
          <label class="field"><span>{t("Gruppe (optional)")}</span>
            <select name="group"><option value="">{t("keine")}</option>
              <For each={groups()}>{(g) => <option value={g.key} defaultSelected={c()?.group === g.key}>{g.label}</option>}</For>
            </select></label>
        </Show>
        <Show when={events().length}>
          <label class="field"><span>{t("Anlass (optional)")}</span>
            <select name="event"><option value="">{t("keiner")}</option>
              <For each={events()}>{(e) => <option value={e.key} defaultSelected={c()?.event === e.key}>{e.label}</option>}</For>
            </select></label>
        </Show>
      </>}>
        <input type="hidden" name="group" value={props.fixed?.group ?? c()?.group ?? ""} />
        <input type="hidden" name="event" value={props.fixed?.event ?? c()?.event ?? ""} />
      </Show>
      <Show when={props.list.can_manage}>
        <label class="field"><span>{t("Ertragskonto")}</span>
          <AccountSelect name="account" accounts={props.list.income_accounts} selected={c()?.account} empty={t("vorgeschlagen")} required={false} /></label>
        <Show when={projects().length}>
          <label class="field"><span>{t("Projekt (optional)")}</span>
            <select name="project"><option value="">{t("kein Projekt")}</option>
              <For each={projects()}>{(p) => <option value={p.key} defaultSelected={c()?.project === p.key}>{p.label}</option>}</For>
            </select></label>
        </Show>
      </Show>
      <label class="field wide"><span>{t("Bemerkung (intern)")}</span>
        <input name="note" maxlength={500} defaultValue={c()?.note ?? ""} /></label>
      <Show when={c()}>
        <label class="check wide"><input type="checkbox" name="archived" value="true" defaultChecked={!!c()?.archived} /> {t("Nicht mehr verwendet (archiviert)")}</label>
      </Show>
      <div class="actions wide">
        <button class="btn primary" disabled={busy()}>{c() ? t("Speichern") : t("TWINT-Code hinzufügen")}</button>
        <Show when={props.onCancel}><button type="button" class="btn" onClick={() => props.onCancel?.()}>{t("Abbrechen")}</button></Show>
      </div>
    </form>
  );
}

/** The TWINT codes on a group's or an event's page; its leaders add one there. */
export function Attached(props: { group?: string; event?: string }) {
  const data = useData(() => api.get("/api/twint/attached", { group: props.group ?? "", event: props.event ?? "" }));
  const [adding, setAdding] = createSignal(false);
  const [editing, setEditing] = createSignal("");
  return (
    <Show when={data().rows.length || data().can_add}>
      <section class="card">
        <h2>{t("Mit TWINT bezahlen")}</h2>
        <For each={data().rows}>{(c) => (
          <Show when={editing() === c.id} fallback={
            <CodeCard code={c}>
              <Show when={c.can_edit}><button type="button" class="btn small" onClick={() => setEditing(c.id)}>{t("Bearbeiten")}</button></Show>
            </CodeCard>}>
            <CodeForm code={c} list={data()} fixed={{ group: props.group || c.group || "", event: props.event || c.event || "" }}
              onSaved={() => { setEditing(""); refresh(data); }} onCancel={() => setEditing("")} />
          </Show>
        )}</For>
        <Show when={data().can_add}>
          <Show when={adding()} fallback={<button type="button" class="btn small" onClick={() => setAdding(true)}>{t("TWINT-Code hinzufügen")}</button>}>
            <p class="muted small">{t("Den Code oder Zahlungslink gibt es kostenlos im TWINT-Portal (oder beim TWINT-Angebot für Vereine). Kassier/in legt fest, auf welches Konto die Zahlungen gebucht werden.")}</p>
            <CodeForm list={data()} fixed={{ group: props.group, event: props.event }} onSaved={() => { setAdding(false); refresh(data); }} onCancel={() => setAdding(false)} />
          </Show>
        </Show>
      </section>
    </Show>
  );
}
