import { For, Show } from "solid-js";
import { useNavigate } from "@solidjs/router";
import { api, formData } from "../../api";
import { useData } from "../../data";
import { flash } from "../../flash";
import { date } from "../../format";
import { t } from "../../i18n";
import { can } from "../../session";
import { useTitle } from "../../title";
import { useSubmit } from "../../components/ui";
import { donorBody, donorHref } from "./donations";
import { DonorFields } from "./Donor";

/** /donations/donors: the external donors (people and organisations who are not members); the treasurer adds new ones. */
export default function Donors() {
  useTitle(() => t("Spender/innen"));
  const navigate = useNavigate();
  const data = useData(() => api.get("/api/donations/donors"));
  const [create, creating] = useSubmit(async (form) => {
    const res = await api.post("/api/donations/donors", donorBody(formData(form)));
    flash(res.message, "ok", "/donations");   // shown on the page we go to
    navigate(`/donations?donor=${encodeURIComponent(res.donor.id)}`);
  });
  return (
    <>
      <div class="pagehead">
        <h1>{t("Externe Spender/innen")} <span class="muted">({data().rows.length})</span></h1>
        <a class="btn" href="/donations">{t("← Spenden")}</a>
      </div>
      <div class="grid two">
        <section class="card flush">
          <table class="list">
            <thead><tr><th>{t("Name")}</th><th>{t("Ort")}</th><th>{t("Letzte Spende")}</th></tr></thead>
            <tbody>
              <For each={data().rows} fallback={<tr><td colspan={3} class="muted">{t("Noch keine externen Spender/innen.")}</td></tr>}>
                {(d) => (
                  <tr>
                    <td><a href={donorHref(d.id)}>{d.name}</a></td>
                    <td>{[d.postcode, d.city].filter(Boolean).join(" ")}</td>
                    <td>{d.last_donation ? date(d.last_donation) : "–"}</td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
          <p class="muted small pad">{t("Mitglieder, die spenden, wählst du beim Buchen direkt aus; sie stehen nicht in dieser Liste.")}</p>
        </section>
        <Show when={can("finance.write")}>
          <section class="card">
            <h2>{t("Neue Spenderin, neuer Spender")}</h2>
            <form class="form-grid" onSubmit={create}>
              <DonorFields />
              <div class="actions wide"><button class="btn primary" disabled={creating()}>{t("Erfassen und Spende buchen")}</button></div>
            </form>
          </section>
        </Show>
      </div>
    </>
  );
}
