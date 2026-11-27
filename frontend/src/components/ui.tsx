// Small building blocks shared by the pages.
import { createSignal, For, Show } from "solid-js";
import { useLocation, useSearchParams } from "@solidjs/router";
import { isNegative, money, statusClass } from "../format";
import { flashError, messages } from "../flash";
import { LANGUAGES, lang, setLang, t } from "../i18n";
import type { Category, Field } from "../session";
import { choices, inputType, PREFIX, type CustomField } from "../memberFields";

export function Amount(props: { value: string | number | null | undefined }) {
  return <span class={{ num: true, neg: isNegative(props.value) }}>{money(props.value)}</span>;
}

export function StatusBadge(props: { status: string; label: string }) {
  return <span class={["badge", statusClass(props.status)]}>{props.label}</span>;
}

export function Flashes() {
  const loc = useLocation();
  return (
    <For each={messages().filter((m) => m.path === loc.pathname)}>
      {(m) => <div class={["flash", m.kind === "ok" ? "" : m.kind]} role="status">{m.text}</div>}
    </For>
  );
}

export function LangSwitch() {
  return (
    <span class="langs">
      <For each={Object.entries(LANGUAGES)}>
        {([code, name]) => (
          <a href={`?lang=${code}`} hreflang={code} lang={code} title={name} class={{ on: lang() === code }}
             onClick={(e) => { e.preventDefault(); setLang(code); }}>
            {code.toUpperCase()}
          </a>
        )}
      </For>
    </span>
  );
}

/* Selects. An uncontrolled select in a form (read with FormData on submit) marks its initial choice
 * with `defaultSelected`, never a reactive `selected=`: Solid writes a bound `selected` again whenever
 * another binding of the same template changes (e.g. a busy state after a failed save), which would
 * put back the old choice over the user's. A reactive `selected=` is only right on a
 * controlled select whose onChange commits the choice at once (the URL filters below, FyPicker).
 * tests/selects.test.tsx checks every <option> in src/ for this. */

/** For the selects of a filter form whose choice lives in the URL: apply it right away, so the
 * select is controlled by the URL (and its reactive `selected=` never overrides a pending choice). */
export function applyFilter(e: Event & { currentTarget: HTMLSelectElement }) {
  e.currentTarget.form?.requestSubmit();
}

/** Fiscal-year select that writes ?fy= into the URL (the page's data reads it). */
export function FyPicker(props: { fys: string[]; fy: string }) {
  const [, setSearch] = useSearchParams();
  return (
    <span class="fy-picker">
      <label>{t("Geschäftsjahr")}
        <select onChange={(e) => setSearch({ fy: e.currentTarget.value })}>
          <For each={props.fys}>{(f) => <option selected={f === props.fy}>{f}</option>}</For>
        </select>
      </label>
    </span>
  );
}

export interface AccountRef { name: string; display: string; label?: string }

export function AccountSelect(props: { name: string; accounts: AccountRef[]; selected?: string | null; empty?: string; required?: boolean }) {
  return (
    <select name={props.name} required={props.required ?? true}>
      {/* explicitly the default: otherwise the browser preselects whichever option is inserted first */}
      <Show when={props.empty}><option value="" defaultSelected={!props.selected}>{props.empty}</option></Show>
      <For each={props.accounts}>
        {(a) => <option value={a.name} defaultSelected={a.name === props.selected}>{a.display}</option>}
      </For>
    </select>
  );
}

/** One member field (the field list and its types come from /api/meta). */
export function MemberField(props: {
  field: Field; value: unknown; categories: Category[]; statuses: Record<string, string>; readonly?: boolean;
  languages?: Record<string, string>;
}) {
  const value = () => (props.value === null || props.value === undefined ? "" : String(props.value));
  const f = () => props.field;
  return (
    <label class={{ field: true, wide: f().type === "textarea" }}>
      <span>{f().label}</span>
      {f().type === "textarea" ? (
        <textarea name={f().key} rows={3} readonly={props.readonly} defaultValue={value()} />
      ) : f().type === "category" ? (
        <select name={f().key} disabled={props.readonly}>
          <For each={props.categories}>
            {(c) => <option value={c.key} defaultSelected={value() === c.key}>{c.label} ({money(c.fee)})</option>}
          </For>
        </select>
      ) : f().type === "status" ? (
        <select name={f().key} disabled={props.readonly}>
          <For each={Object.entries(props.statuses)}>
            {([k, l]) => <option value={k} defaultSelected={(value() || "active") === k}>{l}</option>}
          </For>
        </select>
      ) : f().type === "language" ? (
        <select name={f().key} disabled={props.readonly}>
          <option value="">{t("Vereinssprache")}</option>
          <For each={Object.entries(props.languages ?? {})}>
            {([k, l]) => <option value={k} defaultSelected={value() === k}>{l}</option>}
          </For>
        </select>
      ) : f().type === "flag" ? (
        <select name={f().key} disabled={props.readonly}>
          <option value="">{t("Nein")}</option>
          <option value="1" defaultSelected={value() === "true"}>{t("Ja")}</option>
        </select>
      ) : (
        <input type={f().type} name={f().key} defaultValue={value()} readonly={props.readonly}
               required={f().key === "first_name" || f().key === "last_name"} />
      )}
    </label>
  );
}

/** One custom member field (defined in the settings); the form name is custom.<key>. */
export function CustomFieldInput(props: { field: CustomField; value: string | undefined; readonly?: boolean }) {
  const f = () => props.field;
  const value = () => props.value ?? "";
  return (
    <label class="field">
      <span>{f().label}</span>
      {f().type === "choice" ? (
        <select name={PREFIX + f().key} disabled={props.readonly}>
          <option value="">–</option>
          <For each={choices(f(), value())}>{(o) => <option value={o} defaultSelected={value() === o}>{o}</option>}</For>
        </select>
      ) : (
        <input type={inputType(f(), value())} inputmode={f().type === "number" ? "decimal" : undefined}
               name={PREFIX + f().key} defaultValue={value()} readonly={props.readonly} maxlength={500} />
      )}
    </label>
  );
}

/**
 * Wrap a form's async submit handler: prevents the native submit, blocks double clicks, shows
 * the server's error message. Returns [onSubmit, busy]: bind `disabled={busy()}` on the form's
 * button. While the handler runs the form and the clicked button carry `aria-busy="true"` (the
 * CSS shows a busy cursor), so every form shows it is working even where the button isn't bound.
 */
export function useSubmit(handler: (form: HTMLFormElement, submitter: HTMLElement | null) => Promise<unknown>) {
  const [busy, setBusy] = createSignal(false);
  // a plain flag as well: a second click can come before the signal's new value is visible
  let running = false;
  const onSubmit = async (e: SubmitEvent) => {
    e.preventDefault();
    if (running) return;
    const form = e.currentTarget as HTMLFormElement;
    const submitter = e.submitter as HTMLElement | null;
    const confirmText = submitter?.dataset.confirm || form.dataset.confirm;
    if (confirmText && !window.confirm(confirmText)) return;
    running = true;
    setBusy(true);
    const marked = [form, submitter].filter((el): el is HTMLElement => !!el);
    marked.forEach((el) => el.setAttribute("aria-busy", "true"));
    try {
      await handler(form, submitter);
    } catch (err) {
      flashError(err);
      window.scrollTo({ top: 0 });
    } finally {
      marked.forEach((el) => el.removeAttribute("aria-busy"));
      running = false;
      setBusy(false);
    }
  };
  return [onSubmit, busy] as const;
}

/**
 * Run an action from a button (not a form) with the same busy, confirm and error handling.
 * `confirmText` (a string or a function of the arguments) asks first; Cancel does nothing.
 */
export function useAction<A extends unknown[]>(fn: (...args: A) => Promise<unknown>,
                                               confirmText?: string | ((...args: A) => string)) {
  const [busy, setBusy] = createSignal(false);
  let running = false;
  const run = async (...args: A) => {
    if (running) return;
    const ask = typeof confirmText === "function" ? confirmText(...args) : confirmText;
    if (ask && !window.confirm(ask)) return;
    running = true;
    setBusy(true);
    try {
      await fn(...args);
    } catch (err) {
      flashError(err);
    } finally {
      running = false;
      setBusy(false);
    }
  };
  return [run, busy] as const;
}

/** Group rows by account root, for the tables with section headers. */
export function groupByRoot<T>(rows: T[], root: (row: T) => string): { root: string; rows: T[] }[] {
  const out: { root: string; rows: T[] }[] = [];
  for (const r of rows) {
    const k = root(r);
    if (!out.length || out[out.length - 1].root !== k) out.push({ root: k, rows: [] });
    out[out.length - 1].rows.push(r);
  }
  return out;
}

/** Labels of roles, comma separated. */
export function rolesLabel(roles: string[], names: Record<string, string>): string {
  return roles.map((r) => names[r] ?? r).join(", ");
}
