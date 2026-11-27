// Module "twint": the codes page, the codes on a group's and an event's page, the public event page,
// the payout form; and the supporter levels of the donations module.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { levelsFrom } from "../src/modules/donations/donations";
import { payoutLines } from "../src/modules/twint/twint";
import { qrSource, withCurrent, type Code } from "../src/modules/twint/ui";
import { acc, cleanup, fill, mount, settle } from "./helpers";

const code = (id: string, name: string, more: Partial<Code> = {}): Code => ({
  id, name, link: "https://pay.example/x", has_image: false, image_type: null, group: null, group_name: null,
  event: null, event_title: null, account: "Income:3100-Spenden", account_label: "3100 Spenden", project: null,
  project_label: null, note: "", archived: null, can_edit: true, ...more,
});
const LIST = {
  rows: [code("T0001", "Spenden"), code("T0002", "Sticker", { link: "", has_image: true, image_type: "png", archived: "2026-10-01" })],
  can_manage: true, can_add: true, groups: [{ key: "fest", label: "Fest" }], events: [],
  income_accounts: [acc("Income:3100-Spenden", "3100 Spenden", "Income")], projects: [{ key: "konzert", label: "Konzert", active: true }],
};
const TREASURER = { modules: ["twint"], permissions: ["finance.read", "finance.write", "twint.manage"] };

beforeEach(() => {
  adoptLang("de");
  flush();
  vi.stubGlobal("confirm", () => true);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("twint helpers", () => {
  it("draw the QR code from the link, else show TWINT's image (never a PDF)", () => {
    expect(qrSource(code("T0001", "a"))).toBe("/api/twint/T0001/qr.svg");
    expect(qrSource(code("T0001", "a"), true)).toBe("/api/public/twint/T0001/qr.svg");
    expect(qrSource(code("T0002", "b", { link: "", has_image: true, image_type: "png" }))).toBe("/api/twint/T0002/image");
    expect(qrSource(code("T0003", "c", { link: "", has_image: true, image_type: "pdf" }))).toBeNull();
  });
  it("keep a code's own group or event choosable when it is not in the list", () => {
    const list = [{ key: "fest", label: "Fest" }];
    expect(withCurrent(list, "fest", "Fest")).toBe(list);
    expect(withCurrent(list, "V1", "Sommerfest 2025")).toEqual([...list, { key: "V1", label: "Sommerfest 2025" }]);
    expect(withCurrent(list, null, null)).toBe(list);
  });
  it("read the payout form: only codes with an amount, fee 0 when empty", () => {
    const fd = new FormData();
    fd.set("gross_T0001", " 120.00 ");
    fd.set("fee_T0001", "1.56");
    fd.set("gross_T0002", "");
    fd.set("gross_T0003", "10");
    expect(payoutLines(fd, ["T0001", "T0002", "T0003"])).toEqual([
      { code: "T0001", gross: "120.00", fee: "1.56" }, { code: "T0003", gross: "10", fee: "0" }]);
  });
  it("read the supporter levels, dropping rows without a key", () => {
    const fd = new FormData();
    for (const [k, v] of Object.entries({ key_0: "freund", label_0: "Freund/in", amount_0: "100", months_0: "12", project_0: "",
      key_1: "", label_1: "", amount_1: "", months_1: "12", project_1: "" })) fd.set(k, v);
    expect(levelsFrom(fd)).toEqual([{ key: "freund", label: "Freund/in", amount: "100", months: 12, project: "" }]);
  });
});

describe("twint pages", () => {
  it("list the codes with their QR code and hide archived ones", async () => {
    const { el, close } = await mount("/twint", { ...TREASURER, get: { "/api/twint": LIST } });
    expect(el.querySelector("h1")?.textContent).toBe("TWINT");
    expect([...el.querySelectorAll("img.twint-qr")].map((i) => i.getAttribute("src"))).toEqual(["/api/twint/T0001/qr.svg"]);
    expect(el.textContent).toContain("3100 Spenden");
    expect(el.querySelector(".mainnav, nav")?.textContent ?? el.textContent).toContain("TWINT");
    const box = el.querySelector<HTMLInputElement>("label.check.small input[type=checkbox]")!;
    box.checked = true;
    box.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(el.querySelectorAll(".twint-code")).toHaveLength(2);
    close();
  });
  it("add a code with a link, a group, an account and a project (multipart)", async () => {
    const { el, writes, close } = await mount("/twint", { ...TREASURER, get: { "/api/twint": LIST },
      write: () => ({ code: code("T0003", "Neu"), message: "TWINT-Code Neu angelegt." }) });
    const form = [...el.querySelectorAll<HTMLFormElement>("form")].at(-1)!;
    fill(form, "name", "Kuchen");
    fill(form, "link", "https://pay.example/kuchen");
    fill(form, "group", "fest");
    fill(form, "account", "Income:3100-Spenden");
    fill(form, "project", "konzert");
    form.requestSubmit();
    await settle();
    const w = writes().find((x) => x.url === "/api/twint")!;
    expect(w.method).toBe("POST");
    const body = w.body as FormData;
    expect([body.get("name"), body.get("link"), body.get("group"), body.get("account"), body.get("project")])
      .toEqual(["Kuchen", "https://pay.example/kuchen", "fest", "Income:3100-Spenden", "konzert"]);
    close();
  });
  it("keep a code's project closed since in the form, and send it back unchanged", async () => {
    const old = code("T0001", "Konzert", { project: "konzert-2025", project_label: "Konzert 2025" });
    const { el, writes, close } = await mount("/twint", { ...TREASURER, get: { "/api/twint": { ...LIST, rows: [old] } },
      write: () => ({ code: old, message: "TWINT-Code Konzert gespeichert." }) });
    [...el.querySelectorAll<HTMLButtonElement>(".twint-code button")].find((b) => b.textContent === "Bearbeiten")!.click();
    await settle();
    const form = el.querySelector<HTMLFormElement>("form")!;
    const select = form.querySelector<HTMLSelectElement>("select[name=project]")!;
    expect([...select.options].map((o) => o.value)).toEqual(["", "konzert", "konzert-2025"]);
    expect(select.value).toBe("konzert-2025");
    form.requestSubmit();
    await settle();
    const w = writes().find((x) => x.url === "/api/twint/T0001")!;
    expect(w.method).toBe("PUT");
    expect((w.body as FormData).get("project")).toBe("konzert-2025");
    close();
  });
  it("book a payout: the lines as JSON with the statement", async () => {
    const { el, writes, close } = await mount("/finance/twint", { ...TREASURER, get: { "/api/twint/payouts": {
      rows: [], codes: [{ key: "T0001", label: "Spenden" }], clearing_account: null, clearing_balance: "0.00",
      total_gross: "0.00", total_fee: "0.00" } }, write: () => ({ ids: ["2026-0100"], message: "1 TWINT-Buchungen erfasst." }) });
    const form = el.querySelector<HTMLFormElement>("#payout")!;
    fill(form, "gross_T0001", "200.00");
    fill(form, "fee_T0001", "2.60");
    form.requestSubmit();
    await settle();
    const body = writes().find((x) => x.url === "/api/twint/payouts")!.body as FormData;
    expect(JSON.parse(String(body.get("lines")))).toEqual([{ code: "T0001", gross: "200.00", fee: "2.60" }]);
    expect(body.get("date")).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    close();
  });
  it("show an event's code on the public event page", async () => {
    const ev = { id: "20261201-abc123", title: "Sommerfest", start: "2026-12-01T18:00", end: null, location: "", description: "",
      places: 0, free: null, waitlist: false, status: "planned", open: true, signup_until: null };
    const { el, close } = await mount(`/signup/${ev.id}`, { modules: ["groups", "events", "twint"], anonymous: true, get: {
      [`/api/public/events/${ev.id}`]: { name: "Testverein", event: ev, privacy_url: "", max_people: 10, retention_days: 30, token: "x" },
      "/api/public/twint": { codes: [{ id: "T0001", name: "Kasse", link: "https://pay.example/x", has_image: false, image_type: null }] },
    } });
    expect(el.querySelector("img.twint-qr")?.getAttribute("src")).toBe("/api/public/twint/T0001/qr.svg");
    expect(el.querySelector('a[href="https://pay.example/x"]')?.textContent).toBe("Mit TWINT bezahlen");
    close();
  });
});

describe("supporters page", () => {
  it("list the supporters and save the levels", async () => {
    const { el, writes, close } = await mount("/donations/supporters", { modules: ["donations"], permissions: ["finance.read", "finance.write"],
      get: { "/api/donations/supporters": {
        levels: [{ key: "freund", label: "Freund/in", amount: "100.00", months: 12, project: null, project_label: null }],
        rows: [{ donor: "D0002", name: "Verein XYZ", organisation: "Verein XYZ", email: "", member: false,
          status: { level: "freund", label: "Freund/in", total: "150.00", until: "2027-10-01" } }],
        projects: [{ key: "jugend", label: "Arbeitsgruppe Jugend", active: true }] } },
      write: (u) => u.includes("levels") ? { levels: [], rows: [], projects: [] } : { message: "ok" } });
    expect(el.querySelector("tbody tr")?.textContent).toContain("Verein XYZ");
    expect(el.querySelector(".badge.supporter")?.textContent).toBe("Freund/in");
    el.querySelector<HTMLButtonElement>("#levels button[type=button]")!.click();
    await settle();
    const form = el.querySelector<HTMLFormElement>("#levels")!;
    fill(form, "key_1", "jugend");
    fill(form, "label_1", "Unterstützt Jugend");
    fill(form, "amount_1", "50");
    fill(form, "project_1", "jugend");
    form.requestSubmit();
    await settle();
    const w = writes().find((x) => x.url === "/api/donations/supporters/levels")!;
    expect(w.method).toBe("PUT");
    expect((w.body as { levels: unknown[] }).levels).toEqual([
      { key: "freund", label: "Freund/in", amount: "100.00", months: 12, project: "" },
      { key: "jugend", label: "Unterstützt Jugend", amount: "50", months: 12, project: "jugend" }]);
    close();
  });
});
