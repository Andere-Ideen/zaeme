import { For, Show } from "solid-js";
import { useNavigate, useSearchParams } from "@solidjs/router";
import { api } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { today } from "../format";
import { lang, t, tHtml } from "../i18n";
import { getMeta } from "../session";
import { useTitle } from "../title";
import { AccountSelect, useSubmit } from "../components/ui";

export default function Book() {
  useTitle(() => t("Buchung erfassen"));
  const navigate = useNavigate();
  const [search] = useSearchParams<{ kind: string }>();
  const kind = () => (["income", "expense", "transfer"].includes(search.kind ?? "") ? search.kind! : "income");
  const data = useData(() => api.get("/api/finance/accounts"));
  const meta = useData(() => getMeta(lang()));
  const byRoot = (root: string) => data().accounts.filter((a) => a.root === root);
  const money = () => data().accounts.filter((a) => data().money.includes(a.name));
  const choose = () => t("Bitte wählen…");
  const placeholder = () => ({ income: t("z.B. Kollekte Sommerfest"), expense: t("z.B. Miete Vereinslokal Mai"), transfer: t("z.B. Bareinzahlung auf Bank") })[kind()];

  const [onSubmit, busy] = useSubmit(async (form, submitter) => {
    const fd = new FormData(form);
    fd.set("kind", kind());
    const file = fd.get("document");
    if (file instanceof File && !file.name) fd.delete("document");
    const res = await api.post("/api/finance/bookings", fd);
    if (submitter?.getAttribute("value") === "again") {
      flash(res.message);
      form.reset();
      (form.elements.namedItem("amount") as HTMLInputElement)?.focus();
    } else {
      const target = `/finance/txn/${res.id}`;
      flash(res.message, "ok", target);
      navigate(target);
    }
  });
  return (
    <>
      <h1>{t("Buchung erfassen")}</h1>
      <nav class="tabs">
        <a href="/finance/book?kind=income" class={{ on: kind() === "income" }}>{t("Einnahme")}</a>
        <a href="/finance/book?kind=expense" class={{ on: kind() === "expense" }}>{t("Ausgabe")}</a>
        <a href="/finance/book?kind=transfer" class={{ on: kind() === "transfer" }}>{t("Umbuchung (Soll/Haben)")}</a>
      </nav>
      <section class="card narrow-wide">
        <form class="form-grid" onSubmit={onSubmit}>
          <label class="field"><span>{t("Datum")}</span><input type="date" name="date" defaultValue={today()} required /></label>
          <label class="field"><span>{t("Betrag (%(currency)s)", { currency: meta().currency })}</span>
            <input name="amount" inputmode="decimal" placeholder="0.00" required autofocus /></label>
          <label class="field wide"><span>{t("Text")}</span><input name="text" required placeholder={placeholder()} /></label>
          <Show when={kind() === "income"}>
            <label class="field"><span>{t("Eingang auf")}</span><AccountSelect name="money" accounts={money()} /></label>
            <label class="field"><span>{t("Art der Einnahme")}</span><AccountSelect name="category" accounts={byRoot("Income")} empty={choose()} /></label>
          </Show>
          <Show when={kind() === "expense"}>
            <label class="field"><span>{t("Bezahlt von")}</span><AccountSelect name="money" accounts={money()} /></label>
            <label class="field"><span>{t("Art der Ausgabe")}</span><AccountSelect name="category" accounts={byRoot("Expenses")} empty={choose()} /></label>
          </Show>
          <Show when={kind() === "transfer"}>
            <label class="field"><span>{t("Soll (Zugang / Aufwand)")}</span><AccountSelect name="debit" accounts={data().accounts} empty={choose()} /></label>
            <label class="field"><span>{t("Haben (Abgang / Ertrag)")}</span><AccountSelect name="credit" accounts={data().accounts} empty={choose()} /></label>
          </Show>
          <Show when={data().projects.length}>
            <label class="field"><span>{t("Projekt (optional)")}</span>
              <select name="project"><option value="">{t("kein Projekt")}</option>
                <For each={data().projects}>{(p) => <option value={p.key}>{p.label}</option>}</For></select></label>
          </Show>
          <label class="field"><span>{t("Partner (optional)")}</span><input name="payee" placeholder={t("z.B. Gemeinde, Lieferant")} /></label>
          <label class="field"><span>{t("Beleg (PDF/Bild, optional)")}</span>
            <input type="file" name="document" accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.xml,.csv" /></label>
          <div class="actions wide">
            <button class="btn primary" disabled={busy()}>{t("Buchen")}</button>
            <button class="btn" name="again" value="again" disabled={busy()}>{t("Buchen & nächste")}</button>
          </div>
        </form>
      </section>
      <p class="muted small" innerHTML={tHtml("Jede Buchung erhält eine fortlaufende Belegnummer. Belege sind 10 Jahre aufzubewahren (Art. 958f OR) – hochgeladene Dateien werden im Datenverzeichnis unter <code>documents/</code> versioniert.")} />
    </>
  );
}
