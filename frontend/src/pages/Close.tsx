import { For, refresh, Show } from "solid-js";
import { api, fields, query } from "../api";
import { useData } from "../data";
import { flash } from "../flash";
import { date } from "../format";
import { t, tHtml } from "../i18n";
import { useTitle } from "../title";
import { useSubmit } from "../components/ui";

export default function Close() {
  useTitle(() => t("Jahresabschluss"));
  const data = useData(() => api.get("/api/finance/close"));
  const [onSubmit, busy] = useSubmit(async (form) => {
    const res = await api.post("/api/finance/close", fields(form, "confirm"));
    flash(res.message);
    form.reset();
    refresh(data);
  });
  return (
    <div class="card narrow-wide">
      <h1>{t("Jahresabschluss %(label)s", { label: data().label })}</h1>
      <p class="muted">{date(data().start)} – {date(data().end)}
        <Show when={data().closed_through}> · {t("bisher abgeschlossen bis %(date)s", { date: date(data().closed_through) })}</Show></p>
      <ul class="checks">
        <For each={data().checks}>
          {(c) => (
            <li class={c.ok ? "ok" : "bad"}><span>{c.ok ? "✓" : "✗"}</span> {c.label}
              <Show when={c.detail}> <span class="muted small">– {c.detail}</span></Show></li>
          )}
        </For>
      </ul>
      <p innerHTML={tHtml("Nach dem Abschluss sind Buchungen bis %(date)s gesperrt (Korrekturen nur noch im Folgejahr). Der Stand wird mit dem git-Tag <code>%(tag)s</code> fixiert – so ist jederzeit nachweisbar, dass die abgeschlossenen Bücher nicht mehr verändert wurden (GeBüV Art. 3).",
        { date: date(data().end), tag: `abschluss-${data().label.replace("/", "-")}` })} />
      <form onSubmit={onSubmit}>
        <label class="field"><span>{t("Zur Bestätigung «%(label)s» eingeben", { label: data().label })}</span>
          <input name="confirm" required autocomplete="off" /></label>
        <div class="actions">
          <button class="btn danger" disabled={data().blocked || busy()}>{t("Geschäftsjahr %(label)s abschliessen", { label: data().label })}</button>
          <a class="btn" href={`/reports${query({ fy: data().label })}`}>{t("Jahresrechnung ansehen")}</a>
        </div>
      </form>
    </div>
  );
}
