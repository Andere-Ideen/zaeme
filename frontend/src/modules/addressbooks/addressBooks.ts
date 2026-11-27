// Module "addressbooks": helpers of the address book page (read the visibility form, describe a choice).
import type { Model } from "../../api";
import { date } from "../../format";
import { t } from "../../i18n";

export type Setting = Model<"AddressBookSetting">;
export type Book = Model<"BookRow">;

/** The request body of the visibility form: the chosen visibility and the ticked fields. */
export function settingBody(form: HTMLFormElement): Model<"SettingIn"> {
  const fd = new FormData(form);
  return { visibility: String(fd.get("visibility") ?? "board"), fields: fd.getAll("fields").map(String) };
}

/** "Meine Gruppen: E-Mail, Telefon" – the current choice in one line (labels from the server). */
export function describe(s: Setting, visibilities: Model<"KeyLabel">[], fields: Model<"KeyLabel">[]): string {
  const vis = visibilities.find((v) => v.key === s.visibility)?.label ?? s.visibility;
  if (s.visibility === "board") return vis;
  const names = fields.filter((f) => s.fields.includes(f.key)).map((f) => f.label);
  return `${vis}: ${names.join(", ")}`;
}

/** "3 Kontakte" / "1 Kontakt" / "keine Kontakte". */
export function countLabel(n: number): string {
  if (n === 0) return t("keine Kontakte");
  return n === 1 ? t("1 Kontakt") : t("%(n)s Kontakte", { n });
}

/** An ISO timestamp of the provider's last sync as "24.11.2026 18:05". */
export function stamp(value: string | null | undefined): string {
  if (!value) return "";
  const time = /T(\d{2}:\d{2})/.exec(value)?.[1];
  return time ? `${date(value)} ${time}` : date(value);
}
