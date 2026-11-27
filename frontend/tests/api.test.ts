import { afterEach, describe, expect, expectTypeOf, it, vi } from "vitest";
import { api, ApiError, checked, fields, formData, type Model, type Payload, query, type Reply, setCsrf, setUnauthorizedHandler, url } from "../src/api";

function respond(status: number, body: unknown) {
  return vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } }));
}

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("sends the CSRF token on writes, not on reads", async () => {
    const fetch = respond(200, { ok: true });
    vi.stubGlobal("fetch", fetch);
    setCsrf("tok");
    await api.get("/api/session");
    await api.post("/api/members", { first_name: "Anna" });
    const [, read] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    const [, write] = fetch.mock.calls[1] as unknown as [string, RequestInit];
    expect((read.headers as Record<string, string>)["X-CSRF-Token"]).toBeUndefined();
    expect((write.headers as Record<string, string>)["X-CSRF-Token"]).toBe("tok");
    expect(write.body).toBe('{"first_name":"Anna"}');
  });
  it("turns error responses into ApiError with the server's message", async () => {
    vi.stubGlobal("fetch", respond(422, { message: "Betrag muss grösser als 0 sein", fields: ["amount"] }));
    const err = await api.post("/api/finance/bookings", new FormData()).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(err.message).toBe("Betrag muss grösser als 0 sein");
    expect(err.fields).toEqual(["amount"]);
  });
  it("reports a lost session, except for the login call itself", async () => {
    const lost = vi.fn();
    setUnauthorizedHandler(lost);
    vi.stubGlobal("fetch", respond(401, { message: "Bitte anmelden." }));
    await api.get("/api/dashboard").catch(() => {});
    await api.post("/api/auth/login", { username: "anna", password: "x" }).catch(() => {});
    expect(lost).toHaveBeenCalledTimes(1);
  });
  it("builds query strings without empty values", () => {
    expect(query({ fy: "2026", account: "", q: undefined })).toBe("?fy=2026");
    expect(query({})).toBe("");
  });
  it("reads form fields", () => {
    document.body.innerHTML = `<form><input name="a" value="1"><input type="checkbox" name="c" checked><input type="checkbox" name="d"></form>`;
    const form = document.querySelector("form")!;
    expect(formData(form)).toEqual({ a: "1", c: "on" });
    // the named fields for a typed body: "" for a field the form lacks; checkboxes as booleans
    expect(fields(form, "a", "b")).toEqual({ a: "1", b: "" });
    expect([checked(form, "c"), checked(form, "d")]).toEqual([true, false]);
  });
});

describe("typed routes", () => {
  it("fills the placeholders (encoded) and sends the rest as query string", async () => {
    expect(url("/api/invoices/{number}", { number: "R2026/1" })).toBe("/api/invoices/R2026%2F1");
    expect(url("/api/groups/{key}/meetings/{meeting_id}", { key: "chor", meeting_id: "m1", x: "" })).toBe("/api/groups/chor/meetings/m1");
    expect(url("/api/finance/journal", { fy: "2026", account: null })).toBe("/api/finance/journal?fy=2026");
    const fetch = respond(201, { id: "2026-0007", message: "ok" });
    vi.stubGlobal("fetch", fetch);
    const res = await api.post("/api/invoices/{number}/payments", { money: "Assets:1020" }, { number: "R2026-0001" });
    expect((fetch.mock.calls[0] as unknown as [string])[0]).toBe("/api/invoices/R2026-0001/payments");
    expect(res.id).toBe("2026-0007");
  });
  it("gives each route the type of its answer, from the backend's models", () => {
    expectTypeOf<Reply<"get", "/api/invoices/{number}">>().toEqualTypeOf<Model<"InvoiceView">>();
    expectTypeOf<Reply<"post", "/api/finance/bookings">>().toEqualTypeOf<Model<"IdMessage">>();
    // money is a string, never a number
    expectTypeOf<Model<"Invoice">["open"]>().toEqualTypeOf<string>();
    expectTypeOf<Model<"Txn">["postings"][number]["amount"]>().toEqualTypeOf<string>();
    // optional parts of an answer are optional in the type, too
    expectTypeOf<Model<"Dashboard">["finance"]>().toEqualTypeOf<Model<"DashboardFinance"> | null | undefined>();
  });
  it("rejects unknown routes, missing placeholders and unknown fields at compile time", () => {
    vi.stubGlobal("fetch", respond(200, {}));
    // @ts-expect-error not a route of the API
    void api.get("/api/nonsense");
    // @ts-expect-error the {number} placeholder is missing
    void api.get("/api/invoices/{number}");
    const check = async () => {
      const inv = await api.get("/api/invoices/{number}", { number: "R1" });
      // @ts-expect-error a field the backend does not send
      return inv.invoice.amount_open;
    };
    expect(typeof check).toBe("function");
  });
});

describe("typed request bodies", () => {
  it("gives each write route the type of its request model", () => {
    expectTypeOf<Payload<"post", "/api/auth/login">>().toEqualTypeOf<Model<"Login">>();
    expectTypeOf<Payload<"post", "/api/invoices/{number}/payments">>().toEqualTypeOf<Model<"Payment">>();
    expectTypeOf<Payload<"put", "/api/members/{member_id}">>().toEqualTypeOf<Model<"MemberIn">>();
    // a file upload takes the form's FormData, a route without a body nothing
    expectTypeOf<Payload<"post", "/api/finance/bookings">>().toEqualTypeOf<FormData>();
    expectTypeOf<Payload<"post", "/api/auth/logout">>().toBeNever();
  });
  it("sends the body as JSON and the placeholders in the path", async () => {
    const fetch = respond(201, { id: "2026-0007", message: "ok" });
    vi.stubGlobal("fetch", fetch);
    await api.post("/api/invoices/{number}/payments", { money: "Assets:1020", amount: "50.00" }, { number: "R2026-0001" });
    await api.post("/api/expenses/{claim_id}/withdraw", {}, { claim_id: "S2026-0001" });
    await api.post("/api/auth/logout");
    const sent = fetch.mock.calls.map((c) => c as unknown as [string, RequestInit]);
    expect(sent.map(([u]) => u)).toEqual(["/api/invoices/R2026-0001/payments", "/api/expenses/S2026-0001/withdraw", "/api/auth/logout"]);
    expect(JSON.parse(String(sent[0][1].body))).toEqual({ money: "Assets:1020", amount: "50.00" });
    expect(sent[1][1].body).toBe("{}");
  });
  it("rejects wrong bodies at compile time", () => {
    vi.stubGlobal("fetch", respond(200, {}));
    // @ts-expect-error the required field money is missing
    void api.post("/api/invoices/{number}/payments", { amount: "5.00" }, { number: "R1" });
    // @ts-expect-error a field the request model does not have
    void api.post("/api/auth/login", { username: "a", password: "b", remember: true });
    // @ts-expect-error a number where the model wants a string
    void api.post("/api/finance/accounts", { root: "Income", number: 3450, label: "x" });
    // @ts-expect-error a JSON route does not take FormData
    void api.post("/api/auth/login", new FormData());
    // @ts-expect-error a route without a body takes none
    void api.post("/api/expenses/{claim_id}/withdraw", { reason: "x" }, { claim_id: "S1" });
    // @ts-expect-error the body is required
    void api.post("/api/auth/login");
    // custom member fields come as extra keys custom.<key>
    void api.put("/api/members/{member_id}", { first_name: "Anna", "custom.instrument": "Horn" }, { member_id: "M1" });
    expect(true).toBe(true);
  });
});
