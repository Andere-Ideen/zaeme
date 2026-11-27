import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { clearFlash } from "../src/flash";
import { employmentBody, jobCheck, lineAmount, linesFrom, thisMonth, warningClass } from "../src/modules/employment/employment";
import { acc, cleanup, fill, META, mount, settle } from "./helpers";

const BANK = acc("Assets:1020-Bank", "1020 Bank", "Assets", "money");
const TREASURER = { modules: ["employment"], permissions: ["employment.read", "employment.write", "finance.read", "finance.write"] };
const AUDITOR = { modules: ["employment"], permissions: ["employment.read", "finance.read"], roles: ["auditor"] };
const warn = (key: string, level = "warn", text = key) => ({ key, level, text });
const result = (over: Record<string, unknown> = {}) => ({
  gross: "400.00", expenses: "0.00", ahv_wage: "400.00", catch_up: "0.00", alv_wage: "400.00", uvg_wage: "400.00",
  allowance: "0.00", small_wage: false, young: false, pensioner: false,
  employee: { ahv: "21.20", alv: "4.40", nbu: "0.00", bvg: "0.00", withholding: "0.00" },
  employer: { ahv: "21.20", alv: "4.40", fak: "4.80", admin: "1.25", bu: "0.40", nbu: "0.00", bvg: "0.00" },
  employee_total: "25.60", employer_total: "32.05", net: "374.40", payout: "374.40", ...over,
});
const draftRow = (id: string, over: Record<string, unknown> = {}) => ({
  id, employment: "E0001", person_name: "Hans Taktstock", period_from: "2026-03-01", period_to: "2026-03-31",
  date: "2026-03-25", gross: "400.00", payout: "374.40", warnings: [], blocked: false, ...over,
});
const LINE_TYPES = [
  { key: "wage", label: "Lohn", field: "1", fields: ["1"], wage: true },
  { key: "expense", label: "Spesen", field: "13.1.1", fields: ["13.1.1"], wage: false },
];
const draft = (over: Record<string, unknown> = {}) => ({
  draft: {
    id: "a1b2c3d4e5f6", employment: "E0001", person: "P0001", person_name: "Hans Taktstock", function: "Dirigent",
    period_from: "2026-03-01", period_to: "2026-03-31", date: "2026-03-25",
    lines: [{ type: "wage", type_label: "Lohn", text: "Dirigent, 03.2026", units: "1", rate: "400.00", amount: "400.00", field: "1", locked: false }],
    result: result(), rates: { ahv_employee: "5.3", alv_employee: "1.1" }, warnings: [warn("no_ahv_number", "warn", "Die AHV-Nummer fehlt")],
    blocked: false, year_to_date: { gross: "1200.00", ahv_wage: "1200.00" }, replaces: null, corrects: null, catch_up_employer: false, ...over,
  },
  line_types: LINE_TYPES,
});
const PAYSLIPS = {
  year: null, payslips: [], money_accounts: [BANK], debtor_accounts: [{ iban: "CH52 0900 0000 2500 1234 5", account: BANK.name }],
  payable_count: 0, payable_sum: "0.00", payable_without_iban: [], pain001_problem: null, statuses: {},
};

let GET: Record<string, unknown> = {};
beforeEach(() => {
  adoptLang("de");
  flush();
  GET = { "/api/meta": META };
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  clearFlash();
});

describe("employment helpers", () => {
  it("answer the check «is this a job?»", () => {
    expect(jobCheck("", "")).toBe("");
    expect(jobCheck("yes", "")).toBe("expenses");
    expect(jobCheck("no", "")).toBe("");
    expect(jobCheck("no", "yes")).toBe("invoice");
    expect(jobCheck("no", "no")).toBe("job");
  });
  it("read the payslip lines and compute a preview", () => {
    const fd = new FormData();
    fd.set("type_l0", "wage"); fd.set("text_l0", "Proben"); fd.set("units_l0", "4"); fd.set("rate_l0", "180");
    fd.set("type_n1", "expense"); fd.set("text_n1", ""); fd.set("amount_n1", "");   // an empty added row
    fd.set("type_n2", "expense"); fd.set("text_n2", "Bahn"); fd.set("amount_n2", "38.40");
    expect(linesFrom(fd, ["l0", "n1", "n2"])).toEqual([
      { type: "wage", text: "Proben", units: "4", rate: "180", amount: "", field: "", locked: false },
      { type: "expense", text: "Bahn", units: "", rate: "", amount: "38.40", field: "", locked: false },
    ]);
    expect(lineAmount("4", "180")).toBe("720.00");
    expect(lineAmount("2.5", "28,40")).toBe("71.00");
    expect(lineAmount("", "28")).toBe("");
    expect(lineAmount("1.005", "1")).toBe("1.01");          // half up on the exact value, not 1.00 as a float gives
    expect(lineAmount("3", "1'234.15")).toBe("3702.45");
    expect(lineAmount("-1.5", "0.03")).toBe("-0.05");
    expect(lineAmount("abc", "2")).toBe("");
    expect(thisMonth(new Date(2027, 2, 5))).toBe("2027-03");
    expect(warningClass(warn("x", "error"))).toBe("flash error");
    expect(warningClass(warn("x", "info"))).toBe("flash");
  });
  it("read the employment form with its checkboxes", () => {
    const fd = new FormData();
    fd.set("function", " Dirigent "); fd.set("pay_type", "monthly"); fd.set("rate", "400"); fd.set("withholding", "on");
    const body = employmentBody(fd);
    expect(body.function).toBe("Dirigent");
    expect(body.withholding).toBe(true);
    expect(body.waives_allowance).toBe(false);
    expect(body.new_person).toBeNull();
  });
});

describe("employment pages", () => {
  it("the run page shows the drafts' warnings and books only those that can be booked", async () => {
    GET["/api/employment/drafts"] = { drafts: [
      draftRow("aaaaaaaa1111", { warnings: [warn("small_wage_crossed", "error", "Das ganze Jahr ist beitragspflichtig")] }),
      draftRow("bbbbbbbb2222", { person_name: "Paula", blocked: true, warnings: [warn("no_birthdate", "error", "Das Geburtsdatum fehlt")] }),
    ] };
    GET["/api/employment/payslips"] = PAYSLIPS;
    const { el, writes } = await mount("/employment/run", { get: GET, ...TREASURER, write: () => ({ numbers: ["L2026-0002"], message: "1 gebucht" }) });
    expect(el.textContent).toContain("Das ganze Jahr ist beitragspflichtig");
    expect(el.textContent).toContain("Das Geburtsdatum fehlt");
    const boxes = [...el.querySelectorAll<HTMLInputElement>("#book input[name=ids]")];
    expect(boxes.map((b) => [b.value, b.checked, b.disabled])).toEqual([["aaaaaaaa1111", true, false], ["bbbbbbbb2222", false, true]]);
    vi.stubGlobal("confirm", () => true);
    el.querySelector<HTMLFormElement>("#book")!.requestSubmit();
    await settle();
    const w = writes().find((x) => x.url === "/api/employment/drafts/book")!;
    expect(w.body).toEqual({ ids: ["aaaaaaaa1111"] });
    expect(w.headers["X-CSRF-Token"]).toBe("tok");
  });

  it("the auditor sees the run page without any button that writes", async () => {
    GET["/api/employment/drafts"] = { drafts: [draftRow("aaaaaaaa1111")] };
    GET["/api/employment/payslips"] = PAYSLIPS;
    const { el } = await mount("/employment/run", { get: GET, ...AUDITOR });
    expect(el.querySelector("#run")).toBeNull();
    expect(el.querySelector("#book input[name=ids]")).toBeNull();
    expect(el.querySelector("#social")).toBeNull();
  });

  it("the payslip editor keeps a draft's lines, adds one and books after saving", async () => {
    GET["/api/employment/drafts/a1b2c3d4e5f6"] = draft();
    const { el, writes } = await mount("/employment/drafts/a1b2c3d4e5f6", { get: GET, ...TREASURER,
      write: (url) => (url.endsWith("/book") ? { numbers: ["L2026-0003"], message: "gebucht" } : draft()) });
    expect(el.textContent).toContain("Die AHV-Nummer fehlt");
    expect(el.textContent).toContain("374.40");
    const form = el.querySelector<HTMLFormElement>("#draft")!;
    expect((form.elements.namedItem("units_l0") as HTMLInputElement).value).toBe("1");
    [...el.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent === "Zeile hinzufügen")!.click();
    await settle();
    const added = [...form.querySelectorAll<HTMLSelectElement>("select")].map((s) => s.name).find((n) => n.startsWith("type_n"))!;
    const id = added.slice(5);
    fill(form, `type_${id}`, "expense");
    fill(form, `text_${id}`, "Bahn");
    fill(form, `amount_${id}`, "38.40");
    vi.stubGlobal("confirm", () => true);
    form.requestSubmit(form.querySelector<HTMLButtonElement>("button[value=book]"));
    await settle();
    const [put, book] = writes();
    expect(put.method).toBe("PUT");
    expect((put.body as { lines: unknown[] }).lines).toEqual([
      { type: "wage", text: "Dirigent, 03.2026", units: "1", rate: "400.00", amount: "", field: "", locked: false },
      { type: "expense", text: "Bahn", units: "", rate: "", amount: "38.40", field: "", locked: false },
    ]);
    expect(book.url).toBe("/api/employment/drafts/book");
    expect(book.body).toEqual({ ids: ["a1b2c3d4e5f6"] });
  });

  it("a blocked draft cannot be booked", async () => {
    GET["/api/employment/drafts/a1b2c3d4e5f6"] = draft({ blocked: true, warnings: [warn("no_birthdate", "error", "Das Geburtsdatum fehlt")] });
    const { el } = await mount("/employment/drafts/a1b2c3d4e5f6", { get: GET, ...TREASURER });
    expect(el.querySelector<HTMLButtonElement>("button[value=book]")!.disabled).toBe(true);
    expect(el.querySelector(".flash.error")?.textContent).toContain("Geburtsdatum");
  });

  it("the new employment form appears only once the check says it is a job", async () => {
    GET["/api/employment"] = { year: 2026, employments: [], people: [], members: [{ id: "M0004", name: "Dario Beispiel" }], warnings: [],
      deadlines: [], drafts: 0, payable_count: 0, payable_sum: "0.00", pay_types: { monthly: "pro Monat", hourly: "pro Stunde" }, projects: [] };
    const { el, writes } = await mount("/employment/new", { get: GET, ...TREASURER, write: () => ({ id: "E0002", person: "M0004", message: "erfasst" }) });
    const radio = (name: string, value: string) => {
      const r = el.querySelector<HTMLInputElement>(`input[name=${name}][value=${value}]`)!;
      r.checked = true;
      r.dispatchEvent(new Event("change", { bubbles: true }));
    };
    expect(el.querySelector("#employment")).toBeNull();
    radio("costs", "yes");
    await settle();
    expect(el.querySelector("[data-answer=expenses]")).not.toBeNull();
    expect(el.querySelector("#employment")).toBeNull();
    radio("costs", "no");
    await settle();
    radio("self", "yes");
    await settle();
    expect(el.querySelector("[data-answer=invoice]")).not.toBeNull();
    radio("self", "no");
    await settle();
    const form = el.querySelector<HTMLFormElement>("#employment")!;
    fill(form, "person", "M0004");
    fill(form, "function", "Trainerin");
    fill(form, "rate", "300");
    form.requestSubmit();
    await settle();
    const w = writes()[0];
    expect(w.url).toBe("/api/employment");
    expect(w.body).toMatchObject({ person: "M0004", function: "Trainerin", pay_type: "monthly", rate: "300", new_person: null });
  });

  it("Meine Daten lists the employee's payslips with their PDF", async () => {
    GET["/api/me"] = { member: { id: "M0004", name: "Dario Beispiel", status_label: "aktiv", category_label: "Aktiv" }, invoices: [], household_invoices: [],
      household: null, donations: [], loans: [], documents: [] };
    GET["/api/employment/mine"] = { employments: [{ id: "E0002", function: "Trainer", start: "2026-01-01", end: null, certificate_years: [2026] }],
      payslips: [{ number: "L2026-0002", employment: "E0002", person: "M0004", person_name: "Dario", function: "Trainer", period_from: "2026-01-01",
        period_to: "2026-01-31", date: "2026-01-25", gross: "300.00", payout: "280.80", status: "bezahlt", status_label: "bezahlt", corrects: null, replaces: null }] };
    const { el } = await mount("/me", { get: GET, modules: ["employment"], permissions: [], roles: ["member"] });
    const section = el.querySelector("#my-payslips")!;
    expect(section.textContent).toContain("280.80");
    const links = [...section.querySelectorAll("a")].map((a) => a.getAttribute("href"));
    expect(links).toEqual(["/api/employment/payslips/L2026-0002/pdf", "/api/employment/E0002/certificate/2026/pdf"]);
  });

  it("Meine Daten has no payslip section without the module", async () => {
    GET["/api/me"] = { member: { id: "M0004", name: "Dario Beispiel", status_label: "aktiv", category_label: "Aktiv" }, invoices: [], household_invoices: [],
      household: null, donations: [], loans: [], documents: [] };
    const { el, loads } = await mount("/me", { get: GET, modules: [], permissions: [] });
    expect(el.querySelector("#my-payslips")).toBeNull();
    expect(loads("/api/employment/mine")).toBe(0);
  });
});
