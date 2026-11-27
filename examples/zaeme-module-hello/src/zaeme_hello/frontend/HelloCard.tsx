// The dashboard card (each member sees the greeting and says they read it) and the help card.
import { refresh, Show } from "solid-js";
import { flash, useAction, useData } from "zaeme";
import { api } from "./api";
import { t } from "./i18n";

export function HelloCard() {
  const data = useData(() => api.get("/api/hello/dashboard"));
  const [read, busy] = useAction(async () => {
    flash((await api.post("/api/hello/read")).message);
    refresh(data);
  });
  return (
    <Show when={data().greeting}>
      <section class="card">
        <h2>{t("Gruss des Vorstands")}</h2>
        <p>{data().greeting}</p>
        <Show when={data().readers != null}>
          <p class="muted small">{t("%(n)s Mitglieder haben ihn gelesen.", { n: data().readers })}</p>
        </Show>
        <Show when={!data().read} fallback={<p class="muted small">{t("Gelesen.")}</p>}>
          <button class="btn" type="button" disabled={busy()} onClick={() => read()}>{t("Gelesen")}</button>
        </Show>
      </section>
    </Show>
  );
}

export function HelloHelp() {
  return <p>{t("Der Vorstand schreibt den Gruss unter «Gruss»; er steht bis zum gewählten Datum auf der Startseite.")}</p>;
}
