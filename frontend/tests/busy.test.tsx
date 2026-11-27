// Double clicks and busy states on the pages that write through the shared helpers (useSubmit / useAction).
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { clearFlash } from "../src/flash";
import { cleanup, META, mount, settle } from "./helpers";

/** An API answer the test sends by hand, to look at the page while the request runs. */
function later() {
  let answer!: (body: unknown) => void;
  const promise = new Promise<unknown>((res) => { answer = res; });
  return { promise, answer };
}

const user = (username: string, over: Record<string, unknown> = {}) => ({
  username, member_id: "M0003", roles: ["member"], active: true, created: null, has_password: true, invited: false,
  name: "Carla Revisorin", totp: false, ...over,
});

beforeEach(() => {
  adoptLang("de");
  flush();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  clearFlash();
});

describe("logins page", () => {
  const GET = () => ({
    "/api/meta": { ...META, roles: { member: "Mitglied", auditor: "Revisor·in" } },
    "/api/admin/users": { users: [user("carla", { totp: true })] },
  });
  it("saves the roles once and disables the button meanwhile", async () => {
    const req = later();
    const { el, writes, close } = await mount("/admin/users", { get: GET(), permissions: ["users.manage"], roles: ["admin"], write: () => req.promise });
    const save = el.querySelector<HTMLButtonElement>('button[form="u-0"]')!;
    el.querySelector<HTMLInputElement>('input[form="u-0"][value=auditor]')!.checked = true;
    save.click();
    save.click();
    await settle();
    expect(save.disabled).toBe(true);
    expect(writes()).toHaveLength(1);
    expect(writes()[0]).toMatchObject({ method: "PUT", url: "/api/admin/users/carla", body: { roles: ["auditor"], active: true } });
    req.answer({ message: "Gespeichert." });
    await settle();
    expect(save.disabled).toBe(false);
    close();
  });
  it("resets two-factor login only after asking, and once", async () => {
    const confirm = vi.fn((_text: string) => false);
    vi.stubGlobal("confirm", confirm);
    const { el, writes, close } = await mount("/admin/users", { get: GET(), permissions: ["users.manage"], roles: ["admin"] });
    const reset = [...el.querySelectorAll<HTMLButtonElement>("button.linkbtn")].find((b) => b.textContent === "2FA zurücksetzen")!;
    reset.click();
    await settle();
    expect(confirm.mock.calls[0][0]).toContain("carla");
    expect(writes()).toEqual([]);
    confirm.mockReturnValue(true);
    reset.click();
    reset.click();
    await settle();
    expect(writes()).toEqual([expect.objectContaining({ method: "POST", url: "/api/admin/users/carla/totp/reset" })]);
    close();
  });
  it("offers no reset of the own second factor: that goes off with a code", async () => {
    const { el, close } = await mount("/admin/users", { permissions: ["users.manage"], roles: ["admin"], get: {
      ...GET(), "/api/admin/users": { users: [user("beat", { totp: true }), user("carla", { totp: true })] } } });
    const resets = [...el.querySelectorAll<HTMLButtonElement>("button.linkbtn")].filter((b) => b.textContent === "2FA zurücksetzen");
    expect(resets).toHaveLength(1);
    expect(resets[0].closest("tr")!.textContent).toContain("carla");
    expect(el.querySelectorAll(".badge[title]")).toHaveLength(2);   // both still show 2FA
    close();
  });
});

describe("membership application", () => {
  it("is rejected once, and the accept button waits meanwhile", async () => {
    vi.stubGlobal("confirm", vi.fn(() => true));
    const req = later();
    const member = {
      id: "M0009", name: "Neu Mitglied", first_name: "Neu", last_name: "Mitglied", status: "applicant",
      application: { date: "2026-11-20", message: "Ich spiele Posaune.", duplicate_email: false }, custom: {},
    };
    const { el, writes, close } = await mount("/members/M0009", {
      get: { "/api/meta": META, "/api/members/M0009": { member, login: null, invoices: [], household: null, history: [], purgeable: false } },
      permissions: ["members.read", "members.write"], roles: ["board"], write: () => req.promise,
    });
    const buttons = [...el.querySelectorAll<HTMLButtonElement>("button")];
    const reject = buttons.find((b) => b.textContent === "Ablehnen")!;
    const accept = buttons.find((b) => b.textContent === "Antrag annehmen")!;
    reject.click();
    reject.click();
    await settle();
    expect(writes()).toEqual([expect.objectContaining({ method: "POST", url: "/api/members/M0009/application/reject" })]);
    expect(reject.disabled).toBe(true);
    expect(accept.disabled).toBe(true);
    req.answer({ message: "Antrag abgelehnt." });
    await settle();
    expect(el.querySelector("form.form-grid")).toBeNull();   // back on the member list
    close();
  });
});

describe("reminders", () => {
  it("offer the letters as a link after sending (a popup after the request would be blocked)", async () => {
    const open = vi.fn();
    vi.stubGlobal("open", open);
    const invoice = { number: "R2026-0002", member_id: "M0005", member_name: "Erika Jung", open: "20.00" };
    const { el, writes, close } = await mount("/invoices/reminders", {
      get: {
        "/api/meta": META,
        "/api/reminders": {
          due: [{ invoice, since: "2026-03-31", level: 1, title: "1. Mahnung", fee: "0.00" }],
          levels: [{ after_days: 10, fee: "0.00", title: "1. Mahnung", text: "" }], pay_days: 20, no_reminders: [], batches: [],
        },
      },
      modules: ["invoices", "reminders"], permissions: ["finance.read", "finance.write"],
      write: () => ({ message: "1 Mahnung erstellt.", to_print: 1, pdf: "/api/reminders/b1.pdf", emailed: 0 }),
    });
    el.querySelector<HTMLFormElement>("#reminders")!.requestSubmit();
    await settle();
    expect(writes()[0].body).toMatchObject({ numbers: ["R2026-0002"] });
    expect(open).not.toHaveBeenCalled();
    expect(el.querySelector('a[href="/api/reminders/b1.pdf"]')?.textContent).toBe("Mahnbriefe öffnen (PDF)");
    close();
  });
});
