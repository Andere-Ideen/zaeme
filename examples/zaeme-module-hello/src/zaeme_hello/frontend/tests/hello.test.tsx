// The module's pages in Zäme's app against a fake API (mount() from zaeme/testing). Runs inside a
// Zäme checkout after `zaeme modules frontend --link` (vitest includes src/modules/external/*/tests).
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, META, mount, settle } from "zaeme/testing";
import hello from "../index";

afterEach(cleanup);

const dashboard = { me: { id: "M0004", first_name: "Dario", last_name: "B", name: "Dario B" }, my_invoices: [] };

describe("hello", () => {
  it("shows the greeting on the dashboard and records the reading", async () => {
    const { el, writes } = await mount("/", {
      get: { "/api/meta": META, "/api/dashboard": dashboard, "/api/hello/dashboard": { greeting: "Hoi zäme", read: false, readers: null } },
      external: [hello], modules: ["hello"], permissions: [],
    });
    expect(el.textContent).toContain("Hoi zäme");
    const button = [...el.querySelectorAll("button")].find((b) => b.textContent === "Gelesen")!;
    button.click();
    await new Promise((r) => setTimeout(r, 0));
    expect(writes().map((w) => [w.method, w.url])).toContainEqual(["POST", "/api/hello/read"]);
  });

  it("shows the board's page and menu entry only with the permission", async () => {
    const member = await mount("/", { get: { "/api/meta": META, "/api/dashboard": dashboard }, external: [hello], modules: ["hello"] });
    expect(member.el.querySelector(".mainnav")?.textContent).not.toContain("Gruss");
    member.close();
    const board = await mount("/hello", {
      get: { "/api/hello": { greeting: "Hoi", until: "", read: false } },
      external: [hello], modules: ["hello"], permissions: ["hello.manage"],
    });
    await settle();   // the page is a lazy chunk
    expect(board.el.querySelector("textarea")?.value).toBe("Hoi");
    expect(board.el.querySelector(".mainnav")?.textContent).toContain("Gruss");
  });
});
