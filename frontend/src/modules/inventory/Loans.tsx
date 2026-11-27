import { For, Show } from "solid-js";
import type { Model } from "../../api";
import { date } from "../../format";
import { t } from "../../i18n";

/** Loans of one member: what they have now (no end date) and what they gave back. */
export function MyLoans(props: { loans: Model<"MemberLoan">[]; link?: boolean }) {
  return (
    <table class="loans">
      <tbody>
        <For each={props.loans}>
          {(l) => (
            <tr class={{ muted: !!l.until }}>
              <td><Show when={props.link} fallback={l.name}><a href={`/inventory/${l.item}`}>{l.name}</a></Show>
                <Show when={l.serial}> <span class="muted small">{l.serial}</span></Show></td>
              <td>{l.until ? t("%(since)s bis %(until)s", { since: date(l.since), until: date(l.until) }) : t("seit %(date)s", { date: date(l.since) })}</td>
              <td class="small">{l.note}</td>
            </tr>
          )}
        </For>
      </tbody>
    </table>
  );
}
