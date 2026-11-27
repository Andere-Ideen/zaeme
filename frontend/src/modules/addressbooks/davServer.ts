// Module "addressbooks": helpers of the page "Kalender und Adressbücher" (the CalDAV/CardDAV
// server): the request bodies of its forms and short descriptions of the test and the sync.
import { checked, fields, type Model } from "../../api";
import { t } from "../../i18n";
import { stamp } from "./addressBooks";

export type Server = Model<"DavServer">;
export type Collection = Model<"DavCollection">;
export type GroupRow = Model<"DavGroup">;

/** The connection form: an empty password keeps the stored one (the server checks it's the same server). */
export function connectionBody(form: HTMLFormElement): Model<"DavIn"> {
  const f = fields(form, "url", "carddav_url", "username", "password", "current_password", "code");
  return { ...f, url: f.url.trim(), carddav_url: f.carddav_url.trim(), username: f.username.trim(),
    enabled: checked(form, "enabled"), auto_create: checked(form, "auto_create") };
}

/** The confirmation fields (own password, second factor) for removing the connection. */
export function reauthBody(form: HTMLFormElement): Model<"Reauth"> {
  return fields(form, "current_password", "code");
}

/** Per group the chosen address book and calendar ("" none, "new", or a collection's URL). */
export function mappingBody(form: HTMLFormElement, groups: GroupRow[]): Model<"MappingIn"> {
  const fd = new FormData(form);
  const pick = (name: string) => String(fd.get(name) ?? "");
  const addressbook: Record<string, string> = {};
  const calendar: Record<string, string> = {};
  for (const g of groups) {
    addressbook[g.key] = pick(`addressbook:${g.key}`);
    if (g.calendar_possible) calendar[g.key] = pick(`calendar:${g.key}`);
  }
  return { addressbook, calendar };
}

/** The choices of one select: none, create, the collections of that kind the test found, and the
 * current one when only Zäme knows it (created by Zäme). */
export function options(kind: string, collections: Collection[], current: string): { value: string; label: string }[] {
  const out = [{ value: "", label: t("– nicht abgleichen –") }, { value: "new", label: t("Neu anlegen") }];
  for (const c of collections) if (c.kind === kind) out.push({ value: c.href, label: c.name });
  if (current && current !== "new" && !out.some((o) => o.value === current)) {
    out.push({ value: current, label: t("von Zäme angelegt") });
  }
  return out;
}

/** "2 Kalender und 3 Adressbücher gefunden" and the like. */
export function found(collections: Collection[]): string {
  const cals = collections.filter((c) => c.kind === "calendar").length;
  const books = collections.filter((c) => c.kind === "addressbook").length;
  return t("Gefunden: %(cals)s Kalender, %(books)s Adressbücher", { cals, books });
}

/** One line for the status of a group's collection after the last sync. */
export function statusLine(s: Model<"DavStatus"> | null | undefined): string {
  if (!s) return "";
  if (!s.ok) return t("Fehler: %(error)s", { error: s.error });
  return t("%(n)s Einträge, %(when)s", { n: s.count, when: stamp(s.at) });
}
