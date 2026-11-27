// "Forgot password" only where the link can be mailed: e-mail on and a public address
// (`password_reset` of /api/session; the server never builds the link from the Host header).
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { adoptLang } from "../src/i18n";
import { cleanup, fill, mount, settle } from "./helpers";

beforeEach(() => {
  adoptLang("de");
  flush();
});
afterEach(cleanup);

const forgotLink = (el: HTMLElement) => el.querySelector("a[href='/forgot']");

describe("forgot password", () => {
  it("is offered on the login page while the instance can mail the link", async () => {
    const { el } = await mount("/", { get: {}, anonymous: true, modules: ["mail"] });
    expect(el.querySelector("input[name=password]")).not.toBeNull();
    expect(forgotLink(el)?.textContent).toBe("Passwort vergessen?");
  });

  it("is hidden without a public address or without e-mail", async () => {
    const { el } = await mount("/", { get: {}, anonymous: true, modules: ["mail"], passwordReset: false });
    expect(el.querySelector("input[name=password]")).not.toBeNull();
    expect(forgotLink(el)).toBeNull();
  });

  it("the page asks for the login and sends the request", async () => {
    const { el, writes } = await mount("/forgot", { get: {}, anonymous: true, modules: ["mail"],
      write: () => ({ message: "Falls es dazu ein Login gibt, ist ein Link unterwegs." }) });
    const form = el.querySelector<HTMLFormElement>("form")!;
    fill(form, "login", "dario");
    form.requestSubmit();
    await settle();
    expect(writes()).toMatchObject([{ method: "POST", url: "/api/auth/forgot", body: { login: "dario" } }]);
    expect(el.textContent).toContain("ist ein Link unterwegs");
  });

  it("the page sends people to the board when the link can't be mailed", async () => {
    // e-mail is on, but the instance has no public address (ZAEME_BASE_URL)
    const { el } = await mount("/forgot", { get: {}, anonymous: true, modules: ["mail"], passwordReset: false });
    expect(el.querySelector("form")).toBeNull();
    expect(el.textContent).toContain("Bitte wende dich an den Vorstand");
  });
});
