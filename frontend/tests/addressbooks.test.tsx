// Module "addressbooks": the address book page (visibility form, downloads, provider status), the
// list address on the group page, the menu entry and the helpers.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { countLabel, describe as describeSetting, settingBody, stamp } from "../src/modules/addressbooks/addressBooks";
import { cleanup, fill, mount, settle } from "./helpers";

const VIS = [{ key: "board", label: "Nur der Vorstand" }, { key: "groups", label: "Meine Gruppen" },
  { key: "members", label: "Alle Mitglieder" }];
const FIELDS = [{ key: "email", label: "E-Mail" }, { key: "phone", label: "Telefon" }, { key: "address", label: "Adresse" }];
const book = (key: string, name: string, count: number, full = false) =>
  ({ key, name, auto: key.startsWith("auto"), count, full, url: `/api/address-books/groups/${key}.vcf` });
const MEMBER = {
  setting: { visibility: "board", fields: ["email", "phone"] }, visibilities: VIS, fields: FIELDS,
  books: [book("auto-members", "Alle Mitglieder", 1), book("fest", "Festkomitee", 0)], provider: null,
};
const PROVIDER = { kind: "files", where: "/srv/provider", at: "2026-11-25T10:15:00", checked: "2026-11-25T11:00:00",
  result: "9 Adressbücher geschrieben", error: "", pending: false };

beforeEach(() => {
  adoptLang("de");
  flush();
  vi.stubGlobal("confirm", () => true);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("address book helpers", () => {
  it("read the form and describe a choice", () => {
    const form = document.createElement("form");
    form.innerHTML = `<input type="radio" name="visibility" value="board"><input type="radio" name="visibility" value="groups" checked>
      <input type="checkbox" name="fields" value="email" checked><input type="checkbox" name="fields" value="phone">
      <input type="checkbox" name="fields" value="address" checked>`;
    expect(settingBody(form)).toEqual({ visibility: "groups", fields: ["email", "address"] });
    expect(describeSetting({ visibility: "board", fields: ["email"] }, VIS, FIELDS)).toBe("Nur der Vorstand");
    expect(describeSetting({ visibility: "members", fields: ["phone", "email"] }, VIS, FIELDS)).toBe("Alle Mitglieder: E-Mail, Telefon");
    expect([countLabel(0), countLabel(1), countLabel(4)]).toEqual(["keine Kontakte", "1 Kontakt", "4 Kontakte"]);
    expect(stamp("2026-11-25T10:15:00")).toBe("25.11.2026 10:15");
  });
});

describe("address book page", () => {
  it("lets a member choose who sees their contact data", async () => {
    const { el, writes } = await mount("/address-books", { modules: ["groups", "addressbooks"], roles: ["member"],
      get: { "/api/address-books": MEMBER },
      write: () => ({ setting: { visibility: "groups", fields: ["email"] }, message: "Gespeichert." }) });
    expect(el.querySelector("h1")?.textContent).toBe("Adressbücher");
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).toContain("/address-books");
    const links = [...el.querySelectorAll<HTMLAnchorElement>("table.list a")].map((a) => a.getAttribute("href"));
    expect(links).toEqual(["/api/address-books/groups/auto-members.vcf", "/api/address-books/groups/fest.vcf"]);
    expect(el.querySelector("table.list")?.textContent).toContain("nur wer teilt");
    expect(el.textContent).toContain("Jetzt: Nur der Vorstand");
    expect(el.textContent).not.toContain("Abgleich mit dem Server");
    const form = [...el.querySelectorAll("form")].find((f) => f.querySelector("[name=visibility]"))!;
    form.querySelector<HTMLInputElement>("input[value=groups]")!.checked = true;
    form.querySelector<HTMLInputElement>("input[value=phone]")!.checked = false;
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "PUT", url: "/api/address-books/me", headers: { "X-CSRF-Token": "tok" },
      body: { visibility: "groups", fields: ["email"] } }]);
  });

  it("keeps the saved choice as the form's default, like the other forms", async () => {
    const { el, writes } = await mount("/address-books", { modules: ["groups", "addressbooks"], roles: ["member"],
      get: { "/api/address-books": MEMBER }, write: () => [422, { message: "Nicht gespeichert." }] });
    const form = [...el.querySelectorAll("form")].find((f) => f.querySelector("[name=visibility]"))!;
    const input = (v: string) => form.querySelector<HTMLInputElement>(`input[value=${v}]`)!;
    const chosen = () => ({ visibility: VIS.map((v) => v.key).filter((k) => input(k).checked),
      fields: FIELDS.map((f) => f.key).filter((k) => input(k).checked) });
    expect(chosen()).toEqual({ visibility: ["board"], fields: ["email", "phone"] });
    expect([input("board").defaultChecked, input("email").defaultChecked, input("address").defaultChecked])
      .toEqual([true, true, false]);
    input("members").checked = true;
    input("phone").checked = false;
    form.requestSubmit();
    await settle();
    expect(writes()).toHaveLength(1);
    expect(chosen()).toEqual({ visibility: ["members"], fields: ["email"] });   // a failed save keeps the choice
    form.reset();
    expect(chosen()).toEqual({ visibility: ["board"], fields: ["email", "phone"] });   // reset: back to the saved one
  });

  it("shows the board the full books and the provider, and asks for a sync", async () => {
    const { el, writes } = await mount("/address-books", { modules: ["groups", "addressbooks"], roles: ["admin"],
      permissions: ["members.read", "settings.manage"],
      get: { "/api/address-books": { ...MEMBER, setting: null, provider: PROVIDER,
        books: [{ ...book(DIRECTORY, "Alle Mitglieder (Vorstand)", 6, true), url: "/api/address-books/all.vcf" }] } },
      write: () => ({ message: "Der Abgleich läuft in den nächsten Minuten." }) });
    expect(el.querySelector("table.list")?.textContent).toContain("6 Kontakte");
    expect(el.querySelector("table.list")?.textContent).not.toContain("nur wer teilt");
    expect(el.textContent).toContain("Behandle die Dateien vertraulich");
    expect(el.textContent).not.toContain("Wer sieht meine Kontaktdaten?");
    expect(el.textContent).toContain("25.11.2026 10:15");
    expect(el.textContent).toContain("/srv/provider");
    [...el.querySelectorAll("button")].find((b) => b.textContent === "Jetzt abgleichen")!.click();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/address-books/sync" }]);
  });

  it("explains a switched-off module and has no menu entry", async () => {
    const { el } = await mount("/address-books", { modules: ["groups"], get: {} });
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).not.toContain("/address-books");
  });
});

const DIRECTORY = "auto-directory";
const GROUP = {
  group: { key: "fest", name: "Festkomitee", description: "", auto: false, members: [], leaders: [], created: "2026-01-01",
    list_address: "fest" },
  can_lead: true, can_manage: true, messages: [], meetings: { upcoming: [], past: [] }, candidates: [],
  list_domain: "verein.example.ch",
};

describe("group page with address books", () => {
  it("links the group's address book and saves the list address", async () => {
    const { el, writes } = await mount("/groups/fest", { modules: ["groups", "addressbooks"], roles: ["board"],
      permissions: ["groups.manage"], get: { "/api/groups/fest": GROUP, "/api/meta": {} },
      write: () => ({ group: GROUP.group, message: "Gespeichert." }) });
    expect(el.querySelector<HTMLAnchorElement>("a[href='/api/address-books/groups/fest.vcf']")).not.toBeNull();
    expect(el.textContent).toContain("Verteiler: fest@verein.example.ch");
    const form = [...el.querySelectorAll("form")].find((f) => f.querySelector("[name=list_address]"))!;
    fill(form, "list_address", "fest-ok");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "PUT", url: "/api/groups/fest",
      body: { name: "Festkomitee", description: "", list_address: "fest-ok" } }]);
  });

  it("leaves the list address alone without the module", async () => {
    const { el, writes } = await mount("/groups/fest", { modules: ["groups"], roles: ["board"],
      permissions: ["groups.manage"], get: { "/api/groups/fest": GROUP, "/api/meta": {} } });
    expect(el.querySelector("[name=list_address]")).toBeNull();
    expect(el.textContent).not.toContain("Verteiler:");
    const form = [...el.querySelectorAll("form")].find((f) => f.querySelector("[name=description]"))!;
    form.requestSubmit();
    await settle();
    expect(writes()[0].body).toEqual({ name: "Festkomitee", description: "" });
  });
});
