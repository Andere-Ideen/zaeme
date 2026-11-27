// Module "documents": the list with filters and the upload form, the document page with its versions,
// and the statutes link in the settings.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { clearFlash } from "../src/flash";
import { assemblyDocUrl, fileSize, fileUrl, filterDocs, STATUTES_LINK, type AssemblyDoc, type Doc } from "../src/modules/documents/documents";
import { cleanup, fill, META, mount, settle } from "./helpers";

const doc = (id: string, title: string, more: Partial<Doc> = {}): Doc => ({
  id, title, kind: "statutes", kind_label: "Statuten", date: "2025-03-20", visibility: "members", archived: null,
  version: 1, name: `${title}.pdf`, size: 2048, uploaded: "2026-11-25T10:00:00", statutes: false, ...more,
});
const statutes = doc("DOK0001", "Statuten", { version: 2, statutes: true });
const rules = doc("DOK0002", "Reglement Instrumentenausleihe", { kind: "regulation", kind_label: "Reglement", date: "2024-01-10" });
const minutes = doc("DOK0003", "Protokoll Vorstand", { kind: "minutes", kind_label: "Protokoll", visibility: "board" });
const old = doc("DOK0004", "Altes Reglement", { kind: "regulation", kind_label: "Reglement", archived: "2026-01-01" });
const KINDS = { statutes: "Statuten", regulation: "Reglement", minutes: "Protokoll", report: "Jahresbericht", other: "Weiteres" };
const VIS = { board: "nur Vorstand", members: "alle Mitglieder" };
const LIST = { rows: [statutes, rules, minutes, old], kinds: KINDS, visibilities: VIS, statutes: "DOK0001", assembly: [] as AssemblyDoc[] };
const gaDoc = (kind: string, label: string, more: Partial<AssemblyDoc> = {}): AssemblyDoc => ({
  assembly: "A2026-01", title: "Generalversammlung 2026", kind, label, date: "2026-03-01",
  name: `A2026-01-${kind === "minutes" ? "protokoll" : "einladung"}.md`, draft: false, ...more,
});
const VERSIONS = [
  { n: 2, name: "Statuten 2025.pdf", size: 2044, date: "2025-03-20", uploaded: "2026-11-25T10:00:00", by: "Anna Muster", note: "Revision" },
  { n: 1, name: "Statuten 2020.pdf", size: 1932, date: "2020-03-15", uploaded: "2026-11-20T10:00:00", by: "anna", note: "" },
];
const view = (d: Doc) => ({ document: d, versions: VERSIONS, history: [], kinds: KINDS, visibilities: VIS });
const BOARD = { modules: ["documents"], permissions: ["documents.manage"], roles: ["board"] };
const MEMBER = { modules: ["documents"], permissions: [], roles: [] };

beforeEach(() => {
  adoptLang("de");
  flush();
  vi.stubGlobal("confirm", () => true);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  clearFlash();
});

describe("documents helpers", () => {
  it("filter by text, kind and state; archived documents only on their own", () => {
    const rows = [statutes, rules, minutes, old];
    expect(filterDocs(rows).map((d) => d.id)).toEqual(["DOK0001", "DOK0002", "DOK0003"]);
    expect(filterDocs(rows, "instrument").map((d) => d.id)).toEqual(["DOK0002"]);
    expect(filterDocs(rows, "protokoll vorstand").map((d) => d.id)).toEqual(["DOK0003"]);
    expect(filterDocs(rows, "", "regulation").map((d) => d.id)).toEqual(["DOK0002"]);
    expect(filterDocs(rows, "", "", "archived").map((d) => d.id)).toEqual(["DOK0004"]);
  });
  it("format sizes and file links", () => {
    expect([fileSize(900), fileSize(2048), fileSize(3 * 1024 * 1024)]).toEqual(["900 B", "2.0 KB", "3.0 MB"]);
    expect(fileUrl("DOK0001")).toBe("/api/documents/DOK0001/file");
    expect(fileUrl("DOK0001", 1)).toBe("/api/documents/DOK0001/versions/1");
  });
});

describe("documents pages", () => {
  it("list the documents for a member, without the upload form", async () => {
    const { el } = await mount("/documents", { ...MEMBER, get: { "/api/documents": { ...LIST, rows: [statutes, rules] } } });
    expect(el.querySelector("h1")?.textContent).toBe("Dokumente (2)");
    expect(el.querySelector(".mainnav")?.textContent).toContain("Dokumente");
    const rows = [...el.querySelectorAll("table.list tbody tr")].map((tr) => tr.textContent);
    expect(rows[0]).toContain("Statuten");
    expect(rows[0]).toContain("gültig");
    expect(el.querySelector('a[href="/api/documents/DOK0001/file"]')).not.toBeNull();
    expect(el.textContent).not.toContain("Dokument ablegen");
    expect(el.textContent).not.toContain("nur Vorstand");
  });
  it("let the board upload a document", async () => {
    const { el, writes } = await mount("/documents", { ...BOARD, get: { "/api/documents": LIST },
      write: () => [201, { document: doc("DOK0005", "Jahresbericht"), message: "Jahresbericht ist als DOK0005 abgelegt." }] });
    expect(el.querySelector("h1")?.textContent).toBe("Dokumente (3)");   // the archived one is not in the list
    expect(el.querySelector("tbody")?.textContent).toContain("nur Vorstand");
    const form = [...el.querySelectorAll<HTMLFormElement>("form.form-grid")][0];
    fill(form, "title", "Jahresbericht");
    fill(form, "kind", "report");
    fill(form, "visibility", "members");
    const file = form.elements.namedItem("file") as HTMLInputElement;
    expect(file.required).toBe(true);
    file.required = false;   // jsdom can't pick a file
    form.requestSubmit();
    await settle();
    const [w] = writes();
    expect(w).toMatchObject({ method: "POST", url: "/api/documents", headers: { "X-CSRF-Token": "tok" } });
    const body = w.body as FormData;
    expect([body.get("title"), body.get("kind"), body.get("visibility")]).toEqual(["Jahresbericht", "report", "members"]);
  });
  it("show the archived documents on request", async () => {
    const { el } = await mount("/documents?show=archived", { ...BOARD, get: { "/api/documents": LIST } });
    expect(el.querySelector("h1")?.textContent).toBe("Dokumente (1)");
    expect(el.querySelector("tbody")?.textContent).toContain("Altes Reglement");
  });
  it("show the versions of a document, read-only for members", async () => {
    const { el } = await mount("/documents/DOK0001", { ...MEMBER, get: { "/api/documents/DOK0001": view(statutes) } });
    expect(el.querySelector("h1")?.textContent).toContain("Statuten");
    expect(el.textContent).toContain("gültige Statuten");
    const links = [...el.querySelectorAll("table.list tbody a")].map((a) => a.getAttribute("href"));
    expect(links).toEqual(["/api/documents/DOK0001/versions/2", "/api/documents/DOK0001/versions/1"]);
    expect(el.textContent).toContain("Anna Muster");
    expect(el.querySelector("input[type=file]")).toBeNull();
    expect(el.textContent).not.toContain("Archivieren");
    expect(el.textContent).not.toContain("Änderungsprotokoll");   // the commits are for the board only
  });
  it("let the board upload a new version, change and archive the document", async () => {
    const { el, writes } = await mount("/documents/DOK0001", { ...BOARD, get: { "/api/documents/DOK0001": view(statutes) },
      write: (url) => (url.endsWith("/versions") ? [201, { document: statutes, message: "Fassung 3 ist hochgeladen" }]
        : { document: statutes, message: "Gespeichert." }) });
    const upload = el.querySelector<HTMLInputElement>("input[type=file]")!.form!;
    fill(upload, "note", "Revision GV 2026");
    (upload.elements.namedItem("file") as HTMLInputElement).required = false;
    upload.requestSubmit();
    await settle();
    expect(writes()[0]).toMatchObject({ method: "POST", url: "/api/documents/DOK0001/versions" });
    expect((writes()[0].body as FormData).get("note")).toBe("Revision GV 2026");
    const details = el.querySelector<HTMLInputElement>("input[name=title]")!.form!;
    fill(details, "title", "Statuten des Vereins");
    details.requestSubmit();
    await settle();
    expect(writes()[1]).toMatchObject({ method: "PUT", url: "/api/documents/DOK0001",
      body: { title: "Statuten des Vereins", kind: "statutes", date: "2025-03-20", visibility: "members" } });
    [...el.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent === "Archivieren")!.click();
    await settle();
    expect(writes()[2]).toMatchObject({ method: "PUT", url: "/api/documents/DOK0001", body: { archived: true } });
  });
});

describe("statutes link in the settings", () => {
  const SETTINGS = {
    name: "Musikverein Zäme", street: "", house_no: "", postcode: "", city: "", country: "CH", email: "", iban: "",
    fiscal_year_start_month: 1, resignation_notice_months: 6, member_retention_years: 5, commercial_register: false,
    envelope_window: "right", statutes_url: STATUTES_LINK, privacy_url: "", language: "de",
    reminders: { pay_days: 20, levels: [] }, categories: [{ key: "aktiv", label: "Aktiv", fee: "50.00", household: false }],
    member_fields: [], assembly_notice_days: 20, assembly_majority: "present", donation_exemption: "", donation_signer: "",
    majorities: {}, languages: { de: "Deutsch" }, qr_problem: null,
  };
  const ADMIN = { permissions: ["settings.manage"], roles: ["admin"] };
  const GET = { "/api/meta": META, "/api/admin/settings": SETTINGS };
  const put = (writes: () => { method: string; body: unknown }[]) =>
    writes().find((w) => w.method === "PUT")?.body as Record<string, unknown>;

  it("point to the current statutes, or to an address", async () => {
    const { el, writes } = await mount("/admin/settings", { ...ADMIN, modules: ["documents"], get: GET });
    const form = el.querySelector<HTMLFormElement>("form.grid.two")!;
    const box = form.elements.namedItem("statutes_document") as HTMLInputElement;
    expect(box.checked).toBe(true);
    expect((form.elements.namedItem("statutes_url") as HTMLInputElement).value).toBe("");
    form.requestSubmit();
    await settle();
    expect(put(writes).statutes_url).toBe(STATUTES_LINK);
    box.checked = false;
    fill(form, "statutes_url", "https://example.ch/statuten.pdf");
    form.requestSubmit();
    await settle();
    expect(writes().filter((w) => w.method === "PUT")[1].body).toMatchObject({ statutes_url: "https://example.ch/statuten.pdf" });
  });
  it("keep the link while the module is off", async () => {
    const { el, writes } = await mount("/admin/settings", { ...ADMIN, modules: [], get: GET });
    const form = el.querySelector<HTMLFormElement>("form.grid.two")!;
    expect(form.elements.namedItem("statutes_document")).toBeNull();
    form.requestSubmit();
    await settle();
    expect(put(writes).statutes_url).toBe(STATUTES_LINK);
  });
});

describe("assembly documents, My data and the dashboard", () => {
  const ga = [gaDoc("minutes", "Protokoll", { date: "2026-04-10" }), gaDoc("invitation", "Einladung")];
  it("list the invitations and minutes of the general assemblies read-only", async () => {
    expect(assemblyDocUrl(ga[0])).toBe("/api/assemblies/A2026-01/documents/A2026-01-protokoll.md");
    const { el } = await mount("/documents", { modules: ["documents", "assembly"], permissions: [], roles: [],
      get: { "/api/documents": { ...LIST, rows: [statutes], assembly: ga } } });
    const card = el.querySelector("#assembly-documents")!;
    const rows = [...card.querySelectorAll("tbody tr")].map((tr) => tr.textContent);
    expect(rows[0]).toContain("Generalversammlung 2026");
    expect(rows[0]).toContain("Protokoll");
    expect(rows[1]).toContain("Einladung");
    expect(card.querySelector('a[href="/assembly/A2026-01"]')).not.toBeNull();
    expect(card.querySelector('a[href="/api/assemblies/A2026-01/documents/A2026-01-einladung.md"]')?.getAttribute("rel")).toBe("noopener");
    expect(card.querySelector("form, button")).toBeNull();      // read-only
    expect(card.textContent).not.toContain("Entwurf");
  });
  it("mark draft minutes for the board, and leave the card out while the assembly module is off", async () => {
    const draft = await mount("/documents", { modules: ["documents", "assembly"], ...{ permissions: ["documents.manage", "assembly.manage"], roles: ["board"] },
      get: { "/api/documents": { ...LIST, assembly: [gaDoc("minutes", "Protokoll", { draft: true })] } } });
    expect(draft.el.querySelector("#assembly-documents .badge.warn")?.textContent).toBe("Entwurf");
    draft.close();
    const off = await mount("/documents", { ...MEMBER, get: { "/api/documents": { ...LIST, assembly: ga } } });
    expect(off.el.querySelector("#assembly-documents")).toBeNull();
  });
  const dario = { id: "M0004", first_name: "Dario", last_name: "Beispiel", category_label: "Aktivmitglied", status_label: "Mitglied", joined: "2024-01-01" };
  const me = (documents: Doc[]) => ({ member: dario, invoices: [], household_invoices: [], household: null, donations: [], loans: [], documents });
  it("show the documents for all members on My data", async () => {
    const { el } = await mount("/me", { ...MEMBER, get: { "/api/meta": META, "/api/me": me([statutes, rules]) } });
    const card = el.querySelector("#my-documents")!;
    expect(card.textContent).toContain("Dokumente des Vereins");
    expect(card.querySelector('a[href="/documents/DOK0001"]')?.textContent).toBe("Statuten");
    expect(card.querySelector('a[href="/api/documents/DOK0002/file"]')).not.toBeNull();
    expect(card.textContent).toContain("Reglement · 10.01.2024");
  });
  it("leave them out of My data without documents or with the module off", async () => {
    const none = await mount("/me", { ...MEMBER, get: { "/api/meta": META, "/api/me": me([]) } });
    expect(none.el.querySelector("#my-documents")).toBeNull();
    none.close();
    const off = await mount("/me", { modules: [], permissions: [], roles: [], get: { "/api/meta": META, "/api/me": me([statutes]) } });
    expect(off.el.querySelector("#my-documents")).toBeNull();
  });
  it("show the newest documents on the dashboard", async () => {
    const { el } = await mount("/", { ...MEMBER, get: { "/api/meta": META, "/api/dashboard": { me: dario, my_invoices: [], documents: [rules, statutes] } } });
    const card = el.querySelector("#dash-documents")!;
    expect([...card.querySelectorAll("li > a:first-child")].map((a) => a.textContent)).toEqual(["Reglement Instrumentenausleihe", "Statuten"]);
    expect(card.querySelector('a[href="/documents"]')).not.toBeNull();
  });
});
