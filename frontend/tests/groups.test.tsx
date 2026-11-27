import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

const meeting = {
  id: "20261124-d4e5f6", title: "Probe", location: "Saal", agenda: "Lieder", start: "2026-12-03T19:30", end: "2026-12-03T21:30",
  status: "planned", created_by: "M0002", sequence: 0,
};
const poll = {
  ...meeting, id: "20261124-aaaaaa", title: "Höck", status: "poll",
  options: [{ id: "o1", start: "2026-12-03T19:30", end: "" }, { id: "o2", start: "2026-12-10T19:30", end: "" }],
};
const API: Record<string, unknown> = {
  "/api/meta": { mail: true, roles: {}, statuses: {}, permissions: [], self_fields: [], board_fields: [], categories: [], invoice_statuses: {}, roots: {}, currency: "CHF", languages: {} },
  "/api/groups/chor": {
    group: { key: "chor", name: "Chor", description: "Wir singen", auto: false, members: [{ id: "M0003", name: "Carla" }], leaders: [{ id: "M0003", name: "Carla" }] },
    can_lead: true, can_manage: false, candidates: [{ id: "M0003", name: "Carla" }, { id: "M0004", name: "Dario" }],
    messages: [{ id: "20261124-a1b2c3", date: "2026-11-24T19:02:11+01:00", author: "M0003", author_name: "Carla", subject: "Erste Probe", body: "Hallo", mailed: 2, can_delete: true }],
    meetings: { upcoming: [meeting, poll], past: [] },
  },
  [`/api/groups/chor/meetings/${meeting.id}`]: {
    meeting, group: { key: "chor", name: "Chor" }, can_lead: true, can_answer: true,
    replies: [{ member_id: "M0003", name: "Carla", answer: "yes", note: "" }, { member_id: "M0004", name: "Dario", answer: "", note: "" }],
    counts: { yes: 1, no: 0, maybe: 0, open: 1 }, votes: [], my_reply: { answer: "yes", note: "" }, my_votes: [],
  },
  [`/api/groups/chor/meetings/${poll.id}`]: {
    meeting: poll, group: { key: "chor", name: "Chor" }, can_lead: true, can_answer: true, replies: [], counts: { yes: 0, no: 0, maybe: 0, open: 0 },
    votes: [{ member_id: "M0004", name: "Dario", options: ["o2"] }], my_reply: null, my_votes: [],
  },
  "/api/meetings": { upcoming: [{ ...meeting, group: { key: "chor", name: "Chor" }, my_reply: null }], polls: [], feed: false },
};

async function show(path: string) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) =>
    new Response(JSON.stringify(API[url.split("?")[0]] ?? {}), { headers: { "content-type": "application/json" } })));
  setSession({
    csrf: "x", language: "de", languages: { de: "Deutsch" }, version: "test", modules: ["groups"], association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
    user: { username: "carla", member_id: "M0003", roles: ["member"], name: "Carla", permissions: [] },
  });
  const Router = createRouter({ routes, history: memoryHistory(path) });
  const el = document.createElement("div");
  const dispose = render(() => <Router>{(p) => <Layout>{p.children}</Layout>}</Router>, el);
  for (let i = 0; i < 5; i++) {
    flush();
    await new Promise((r) => setTimeout(r, 0));
  }
  flush();
  return { el, dispose };
}

afterEach(() => vi.unstubAllGlobals());

describe("group pages", () => {
  it("shows a group with messages, meetings and the member picker for its leader", async () => {
    const { el, dispose } = await show("/groups/chor");
    expect(el.textContent).toContain("Erste Probe");
    expect(el.textContent).toContain("03.12.2026 19:30–21:30");
    expect(el.querySelectorAll("input[name=members]").length).toBe(2);
    expect(el.querySelector("input[name=leaders]")).toBeNull();
    expect(el.querySelector("input[name=email]")).not.toBeNull();
    dispose();
  });
  it("shows a meeting with answers and the attendance list", async () => {
    const { el, dispose } = await show(`/groups/chor/meetings/${meeting.id}`);
    expect(el.querySelector(".attendance")?.textContent).toContain("Dario");
    expect(el.querySelectorAll(".attendance td.signature").length).toBe(5);
    expect((el.querySelector("input[name=answer][value=yes]") as HTMLInputElement).checked).toBe(true);
    dispose();
  });
  it("shows a poll with my editable row and the decide buttons", async () => {
    const { el, dispose } = await show(`/groups/chor/meetings/${poll.id}`);
    expect(el.querySelectorAll("table.poll input[name=options]").length).toBe(2);
    expect(el.querySelectorAll("button[form=decide]").length).toBe(2);
    expect(el.querySelector(".attendance")).toBeNull();
    dispose();
  });
  it("lists my dates and offers the calendar feed", async () => {
    const { el, dispose } = await show("/dates");
    expect(el.textContent).toContain("Probe");
    expect(el.textContent).toContain("Kalender-Abo erstellen");
    dispose();
  });
});
