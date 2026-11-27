import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAction, useSubmit } from "../src/components/ui";
import { ApiError } from "../src/api";
import { clearFlash, messages } from "../src/flash";
import { settle } from "./helpers";

/** A promise the test resolves or rejects by hand, to look at the page while a request runs. */
function pending() {
  let resolve!: () => void, reject!: (e: unknown) => void;
  const promise = new Promise<void>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

function setup(handler: () => Promise<unknown>, confirmText?: string) {
  const el = document.createElement("div");
  document.body.append(el);
  const dispose = render(() => {
    const [onSubmit, busy] = useSubmit(handler);
    return (
      <form onSubmit={onSubmit} data-confirm={confirmText}>
        <button id="go" disabled={busy()}>Speichern</button>
      </form>
    );
  }, el);
  flush();
  const form = el.querySelector("form")!;
  const button = el.querySelector<HTMLButtonElement>("#go")!;
  return { el, form, button, close: () => { dispose(); el.remove(); } };
}

afterEach(() => {
  vi.unstubAllGlobals();
  clearFlash();
});

describe("useSubmit", () => {
  it("sends a form once however often it is submitted while the request runs", async () => {
    const req = pending();
    const handler = vi.fn(() => req.promise);
    const { form, button, close } = setup(handler);
    form.requestSubmit(button);
    form.requestSubmit(button);   // a double click: the second comes before the first answer
    await settle();
    form.requestSubmit(button);
    expect(handler).toHaveBeenCalledTimes(1);
    expect(button.disabled).toBe(true);
    expect(form.getAttribute("aria-busy")).toBe("true");
    expect(button.getAttribute("aria-busy")).toBe("true");
    req.resolve();
    await settle();
    expect(button.disabled).toBe(false);
    expect(form.hasAttribute("aria-busy")).toBe(false);
    expect(button.hasAttribute("aria-busy")).toBe(false);
    form.requestSubmit(button);
    expect(handler).toHaveBeenCalledTimes(2);
    close();
  });
  it("shows the server's message and frees the form after an error", async () => {
    vi.stubGlobal("scrollTo", () => {});
    const { form, button, close } = setup(async () => { throw new ApiError(422, "Betrag fehlt."); });
    form.requestSubmit(button);
    await settle();
    expect(messages().map((m) => [m.kind, m.text])).toEqual([["error", "Betrag fehlt."]]);
    expect(button.disabled).toBe(false);
    expect(form.hasAttribute("aria-busy")).toBe(false);
    close();
  });
  it("asks first when the form has data-confirm and does nothing on Cancel", async () => {
    const handler = vi.fn(async () => {});
    vi.stubGlobal("confirm", vi.fn(() => false));
    const { form, button, close } = setup(handler, "Wirklich?");
    form.requestSubmit(button);
    await settle();
    expect(window.confirm).toHaveBeenCalledWith("Wirklich?");
    expect(handler).not.toHaveBeenCalled();
    expect(button.disabled).toBe(false);
    close();
  });
});

describe("useAction", () => {
  it("runs once at a time, passes the arguments and asks with their text", async () => {
    const req = pending();
    const fn = vi.fn((_name: string) => req.promise);
    const confirm = vi.fn(() => true);
    vi.stubGlobal("confirm", confirm);
    let state!: readonly [(name: string) => Promise<void>, () => boolean];
    const dispose = render(() => {
      state = useAction(fn, (name) => `Zurücksetzen für ${name}?`);
      return null;
    }, document.createElement("div"));
    const [run, busy] = state;
    void run("carla");
    void run("carla");
    await settle();
    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith("carla");
    expect(confirm).toHaveBeenCalledWith("Zurücksetzen für carla?");
    expect(busy()).toBe(true);
    req.resolve();
    await settle();
    expect(busy()).toBe(false);
    confirm.mockReturnValue(false);
    await run("dario");
    expect(fn).toHaveBeenCalledTimes(1);
    dispose();
  });
});
