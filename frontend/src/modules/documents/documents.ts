// Documents: the small bits of logic the pages share (tested in tests/documents.test.tsx).
import { url, type Model } from "../../api";
import { N_ } from "../../i18n";

export type Doc = Model<"DocumentOut">;
export type AssemblyDoc = Model<"AssemblyDocument">;
/** What the list shows: the documents in force, or the archived ones. */
export type Show = "" | "archived";

/** The statutes link of the settings that points to the current statutes (backend: settings.STATUTES_DOCUMENT). */
export const STATUTES_LINK = "/api/documents/statutes";

export const SHOW: [Show, string][] = [["", N_("Gültige Dokumente")], ["archived", N_("Archiviert")]];

/** The file types the API keeps, for the file picker. */
export const ACCEPT = ".pdf,.odt,.ods,.odp,.docx,.xlsx,.pptx,.doc,.xls,.txt,.md,.png,.jpg,.jpeg";

/** The documents matching a text (title, kind, file name), a kind and a state. */
export function filterDocs(rows: Doc[], q = "", kind = "", show: Show = ""): Doc[] {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  return rows.filter((d) => {
    if (show === "archived" ? !d.archived : d.archived) return false;
    if (kind && d.kind !== kind) return false;
    const text = [d.id, d.title, d.kind_label, d.name].join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
}

/** 1'234 bytes as "1.2 KB", for the file lists. */
export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

/** The link to a version's file (the current one without `n`). */
export function fileUrl(id: string, n?: number): string {
  return n === undefined ? url("/api/documents/{doc_id}/file", { doc_id: id })
    : url("/api/documents/{doc_id}/versions/{n}", { doc_id: id, n: String(n) });
}

/** The link to an assembly's invitation or minutes as kept under documents/<year>/assembly/. */
export function assemblyDocUrl(d: AssemblyDoc): string {
  return url("/api/assemblies/{assembly_id}/documents/{name}", { assembly_id: d.assembly, name: d.name });
}
