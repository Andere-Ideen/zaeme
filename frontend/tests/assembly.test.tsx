import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { createRouter, memoryHistory } from "@solidjs/router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Layout from "../src/components/Layout";
import { adoptLang } from "../src/i18n";
import {
  agendaFromForm, basicsFromForm, computedResult, count, daysBetween, move, type AgendaItem, type Assembly, type Detail,
} from "../src/modules/assembly/assembly";
import { routes } from "../src/routes";
import { setSession } from "../src/session";

describe("assembly helpers", () => {
  it("compute the result like the server", () => {
    expect(computedResult("present", 10, 5, 6, 21)).toBe("rejected");   // Art. 67 ZGB: abstentions count against
    expect(computedResult("present", 11, 5, 5, 21)).toBe("accepted");
    expect(computedResult("present", 3, 2, 0, 0)).toBe("accepted");     // no attendance: the votes are the base
    expect(computedResult("cast", 10, 5, 6, 21)).toBe("accepted");
    expect(computedResult("cast", 5, 5, 0, 10)).toBe("rejected");
    expect(computedResult("two_thirds", 10, 5, 0, 15)).toBe("accepted");
    expect(computedResult("two_thirds", 9, 5, 0, 14)).toBe("rejected");
    expect(computedResult("two_thirds", 0, 0, 3, 3)).toBe("rejected");
  });
  it("read counts, days and form rows", () => {
    expect(count("")).toBeNull();
    expect(count(" 12 ")).toBe(12);
    expect(count("1.5")).toBeNaN();
    expect(count("-1")).toBeNaN();
    expect(daysBetween("2026-11-24", "2026-12-14")).toBe(20);
    expect(daysBetween("2026-03-28", "2026-03-30")).toBe(2);           // over the change to summer time
    expect(daysBetween("2026-12-14", "2026-11-24")).toBe(-20);
    const fd = new FormData();
    for (const [id, title, kind, rule, text] of [["t1", "Begrüssung", "info", "", ""], ["", "Statuten", "vote", "two_thirds", "Art. 3"], ["", " ", "vote", "", ""]]) {
      fd.append("item_id", id); fd.append("item_title", title); fd.append("item_kind", kind); fd.append("item_majority", rule); fd.append("item_text", text);
    }
    expect(agendaFromForm(fd)).toEqual([
      { id: "t1", title: "Begrüssung", kind: "info", majority: "", text: "" },
      { id: "", title: "Statuten", kind: "vote", majority: "two_thirds", text: "Art. 3" },
    ]);
    const basics = new FormData();
    for (const [k, v] of [["title", " GV "], ["kind", "ordinary"], ["day", "2027-03-20"], ["start_time", "19:30"], ["end_time", ""], ["location", "Krone"], ["note", "Apéro"]]) basics.append(k, v);
    expect(basicsFromForm(basics)).toEqual({ title: "GV", kind: "ordinary", start: "2027-03-20T19:30", end: null, location: "Krone", note: "Apéro" });
    expect(move([1, 2, 3], 0, 1)).toEqual([2, 1, 3]);
    expect(move([1, 2, 3], 0, -1)).toEqual([1, 2, 3]);
  });
});

const item = (id: string, kind: string, over: Partial<AgendaItem> = {}): AgendaItem => ({
  id, title: `Traktandum ${id}`, text: "", kind, kind_label: kind, majority: kind === "info" ? "" : "present",
  majority_label: kind === "info" ? "" : "Mehrheit der anwesenden Mitglieder (Art. 67 ZGB)", own_majority: "", announced: true,
  decision: null, ...over,
});

const assembly = (over: Partial<Assembly> = {}): Assembly => ({
  id: "A2027-01", title: "Generalversammlung 2027", kind: "ordinary", kind_label: "Ordentliche Generalversammlung",
  status: "invited", status_label: "eingeladen", start: "2027-03-20T19:30", end: null, when: "20.03.2027, 19:30",
  location: "Restaurant Krone", note: "Apéro", sequence: 1, invited: "2027-02-01T10:00:00+01:00", changed_since_invitation: false,
  notice_days: 20, notice_deadline: "2027-02-28", held: false, has_minutes: false, minutes_approved: null,
  agenda: [item("t1", "info"), item("t3", "vote"), item("t8", "election")], ...over,
});

const detail = (over: Partial<Detail> = {}): Detail => ({
  assembly: assembly(), my_reply: null, can_reply: true, can_manage: false, minutes: null,
  counts: { voters: 6, yes: 2, no: 1, present: 0, guests: 0 }, ...over,
});

const board = (a: Partial<Assembly>, over: Partial<Detail> = {}): Detail => detail({
  assembly: assembly(a), can_manage: true, can_reply: false, mail: true,
  attendees: [{ member_id: "M0001", name: "Anna Muster", email: true, answer: "yes", note: "", present: false },
    { member_id: "M0004", name: "Dario Beispiel", email: true, answer: null, note: "", present: false }],
  invitations: [{ date: "2027-02-01T10:00:00+01:00", by: "anna", emailed: 5, letters: 1, notice_days: 20 }],
  kinds: { ordinary: "Ordentliche Generalversammlung", extraordinary: "Ausserordentliche Generalversammlung" },
  item_kinds: { info: "Information", vote: "Abstimmung", election: "Wahl" },
  majorities: { present: "Mehrheit der anwesenden Mitglieder (Art. 67 ZGB)", cast: "Mehrheit der abgegebenen Stimmen", two_thirds: "Zwei Drittel der abgegebenen Stimmen" },
  default_majority: "present", ...over,
});

let API: Record<string, unknown> = {};

async function show(path: string, modules: string[], permissions: string[], roles = ["member"]) {
  const fetch = vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.method && init.method !== "GET"
      ? { message: "Gespeichert.", assembly: assembly(), emailed: 5, letters: 1 } : API[url.split("?")[0]] ?? {};
    return new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal("confirm", () => true);
  vi.stubGlobal("scrollTo", () => {});   // the router scrolls after navigating; jsdom has no scrolling
  setSession({
    csrf: "x", language: "de", languages: { de: "Deutsch" }, version: "test", modules, association: { name: "Testverein", language: "de" }, password_reset: false, oidc: null,
    user: { username: "dario", member_id: "M0004", roles, name: "Dario", permissions },
  });
  const Router = createRouter({ routes, history: memoryHistory(path) });
  const el = document.createElement("div");
  const dispose = render(() => <Router>{(p) => <Layout>{p.children}</Layout>}</Router>, el);
  const settle = async () => {
    for (let i = 0; i < 5; i++) {
      flush();
      await new Promise((r) => setTimeout(r, 0));
    }
    flush();
  };
  await settle();
  return { el, dispose, fetch, settle };
}

const posted = (fetch: ReturnType<typeof vi.fn>, url: string, method = "POST") =>
  fetch.mock.calls.find(([u, i]) => u === url && i?.method === method)?.[1] as RequestInit | undefined;

beforeEach(() => {
  adoptLang("de");
  flush();
  API = {
    "/api/assemblies": {
      assemblies: [{ id: "A2027-01", title: "Generalversammlung 2027", kind_label: "Ordentliche Generalversammlung", status: "invited",
        status_label: "eingeladen", start: "2027-03-20T19:30", end: null, location: "Krone", my_answer: "yes" }],
      can_manage: false, notice_days: 20, kinds: { ordinary: "Ordentliche Generalversammlung" },
    },
    "/api/assemblies/A2027-01": detail(),
  };
});
afterEach(() => vi.unstubAllGlobals());

describe("assembly pages", () => {
  it("list the invitations for a member, with the menu entry", async () => {
    const { el, dispose } = await show("/assembly", ["assembly"], []);
    expect(el.querySelector("h1")?.textContent).toBe("Generalversammlung");
    expect(el.querySelector(".mainnav")?.textContent).toContain("GV");
    expect(el.querySelector("table.list tbody")?.textContent).toContain("Generalversammlung 2027");
    expect(el.querySelector("table.list tbody")?.textContent).toContain("Ich komme");
    expect(el.querySelector("#new-assembly")).toBeNull();
    dispose();
  });
  it("let a member sign up and see the agenda", async () => {
    const { el, dispose, fetch, settle } = await show("/assembly/A2027-01", ["assembly"], []);
    expect(el.querySelector("h1")?.textContent).toContain("Generalversammlung 2027");
    expect([...el.querySelectorAll("ol.agenda > li strong")].map((s) => s.textContent)).toEqual(["Traktandum t1", "Traktandum t3", "Traktandum t8"]);
    expect(el.querySelector("#agenda")).toBeNull();          // no editor, no board cards
    expect(el.querySelector("#invite")).toBeNull();
    const form = el.querySelector<HTMLFormElement>("#reply")!;
    form.querySelector<HTMLInputElement>("input[value=no]")!.checked = true;
    (form.elements.namedItem("note") as HTMLInputElement).value = "Ferien";
    form.requestSubmit();
    await settle();
    expect(JSON.parse(String(posted(fetch, "/api/assemblies/A2027-01/reply")?.body))).toEqual({ answer: "no", note: "Ferien" });
    dispose();
  });
  it("let the board plan a new assembly", async () => {
    (API["/api/assemblies"] as { can_manage: boolean }).can_manage = true;
    const { el, dispose, fetch, settle } = await show("/assembly", ["assembly"], ["assembly.manage"], ["board"]);
    const form = el.querySelector<HTMLFormElement>("#new-assembly")!;
    (form.elements.namedItem("title") as HTMLInputElement).value = "GV 2028";
    (form.elements.namedItem("day") as HTMLInputElement).value = "2028-03-17";
    (form.elements.namedItem("start_time") as HTMLInputElement).value = "19:30";
    form.requestSubmit();
    await settle();
    expect(JSON.parse(String(posted(fetch, "/api/assemblies")?.body))).toMatchObject({ title: "GV 2028", start: "2028-03-17T19:30", template: true });
    dispose();
  });
  it("let the board edit the agenda and invite before the day", async () => {
    API["/api/assemblies/A2027-01"] = board({ status: "planned", invited: null }, { invitations: [] });
    const { el, dispose, fetch, settle } = await show("/assembly/A2027-01", ["assembly"], ["assembly.manage"], ["board"]);
    const agenda = el.querySelector<HTMLFormElement>("#agenda")!;
    expect(agenda.querySelectorAll("li")).toHaveLength(3);
    agenda.querySelector<HTMLButtonElement>(".actions button[type=button]")!.click();   // + Traktandum
    await settle();
    const titles = agenda.querySelectorAll<HTMLInputElement>("input[name=item_title]");
    expect(titles).toHaveLength(4);
    titles[3].value = "Statutenänderung";
    agenda.requestSubmit();
    await settle();
    const items = JSON.parse(String(posted(fetch, "/api/assemblies/A2027-01/agenda", "PUT")?.body)).items;
    expect(items.map((i: { id: string; title: string }) => [i.id, i.title])).toEqual(
      [["t1", "Traktandum t1"], ["t3", "Traktandum t3"], ["t8", "Traktandum t8"], ["", "Statutenänderung"]]);
    expect(el.querySelector("#invite input[name=email]")).not.toBeNull();
    el.querySelector<HTMLFormElement>("#invite")!.requestSubmit();
    await settle();
    expect(JSON.parse(String(posted(fetch, "/api/assemblies/A2027-01/invite")?.body))).toEqual({ email: true });
    expect(el.querySelector("#attendance")).toBeNull();      // not before the day
    expect(el.querySelector('a[href="/api/assemblies/A2027-01/attendance.pdf"]')).toBeNull();   // not invited yet
    dispose();
  });
  it("offer the attendance list to print once the members are invited", async () => {
    API["/api/assemblies/A2027-01"] = board({});
    const { el, dispose } = await show("/assembly/A2027-01", ["assembly"], ["assembly.manage"], ["board"]);
    const link = el.querySelector<HTMLAnchorElement>('a[href="/api/assemblies/A2027-01/attendance.pdf"]');
    expect(link?.textContent).toBe("Präsenzliste zum Unterschreiben (PDF)");
    dispose();
  });
  it("let the board record attendance, a decision and the minutes on the day", async () => {
    API["/api/assemblies/A2027-01"] = board({ held: true }, { minutes_draft: "Protokoll: Generalversammlung 2027", counts: { voters: 6, yes: 2, no: 1, present: 3, guests: 1 } });
    const { el, dispose, fetch, settle } = await show("/assembly/A2027-01", ["assembly"], ["assembly.manage"], ["board"]);
    const att = el.querySelector<HTMLFormElement>("#attendance")!;
    att.querySelector<HTMLInputElement>("input[value=M0004]")!.checked = true;
    att.requestSubmit();
    await settle();
    expect(JSON.parse(String(posted(fetch, "/api/assemblies/A2027-01/attendance", "PUT")?.body))).toEqual({ present: ["M0004"], guests: 1 });
    const forms = el.querySelectorAll<HTMLFormElement>("details.decision-form form");
    expect(forms.length).toBeGreaterThanOrEqual(2);         // the vote and the election, not the info item
    const vote = forms[0];
    (vote.elements.namedItem("yes") as HTMLInputElement).value = "2";
    (vote.elements.namedItem("no") as HTMLInputElement).value = "1";
    vote.dispatchEvent(new Event("input", { bubbles: true }));
    await settle();
    expect(vote.querySelector("select[name=result] option")?.textContent).toBe("nach den Stimmen: angenommen");
    vote.requestSubmit();
    await settle();
    expect(JSON.parse(String(posted(fetch, "/api/assemblies/A2027-01/decisions/t3")?.body)))
      .toEqual({ yes: 2, no: 1, abstain: null, result: "", text: "", note: "" });
    const minutes = el.querySelector<HTMLFormElement>("#minutes")!;
    expect((minutes.elements.namedItem("text") as HTMLTextAreaElement).value).toBe("Protokoll: Generalversammlung 2027");
    minutes.requestSubmit();
    await settle();
    expect(JSON.parse(String(posted(fetch, "/api/assemblies/A2027-01/minutes", "PUT")?.body)).text).toContain("Protokoll:");
    dispose();
  });
  it("keep an overridden result when the board reopens a counted decision", async () => {   // a saved override (casting vote) must not fall back to what the votes give
    const decision = (yes: number, no: number, result: string, note: string) => ({ yes, no, abstain: 0, result, result_label: "",
      majority: "present", majority_label: "", text: "", note, line: "", recorded: "", recorded_by: "anna" });
    API["/api/assemblies/A2027-01"] = board({ held: true, agenda: [item("t3", "vote", { decision: decision(5, 5, "accepted", "Stichentscheid") }),
      item("t4", "vote", { decision: decision(6, 4, "accepted", "") })] }, { counts: { voters: 12, yes: 10, no: 0, present: 10, guests: 0 } });
    const { el, dispose, fetch, settle } = await show("/assembly/A2027-01", ["assembly"], ["assembly.manage"], ["board"]);
    const [tie, plain] = el.querySelectorAll<HTMLFormElement>("details.decision-form > form:first-of-type");
    expect((tie.elements.namedItem("result") as HTMLSelectElement).value).toBe("accepted");   // 5:5 gives "rejected"
    expect((plain.elements.namedItem("result") as HTMLSelectElement).value).toBe("");          // what the votes give
    tie.requestSubmit();
    await settle();
    expect(JSON.parse(String(posted(fetch, "/api/assemblies/A2027-01/decisions/t3")?.body)))
      .toEqual({ yes: 5, no: 5, abstain: 0, result: "accepted", text: "", note: "Stichentscheid" });
    dispose();
  });
  it("keep a chosen answer when the page data comes again", async () => {   // e.g. after a write: the form must not reset
    const warn = vi.spyOn(console, "warn");
    const { el, dispose, settle } = await show("/assembly/A2027-01", ["assembly"], []);
    const form = el.querySelector<HTMLFormElement>("#reply")!;
    form.querySelector<HTMLInputElement>("input[value=no]")!.checked = true;
    form.requestSubmit();                  // refreshes the page data, which has no reply yet
    await settle();
    expect(form.querySelector<HTMLInputElement>("input[value=no]")!.checked).toBe(true);
    expect(warn.mock.calls.flat().join(" ")).not.toContain("UNCOMMITTED_INPUT_OVERWRITTEN");
    warn.mockRestore();
    dispose();
  });
  it("show the decisions and the approved minutes to everyone", async () => {
    const decision = { yes: 20, no: 1, abstain: 2, result: "accepted", result_label: "gewählt", majority: "present", majority_label: "",
      text: "Anna Muster (Präsidentin)", note: "", line: "", recorded: "", recorded_by: "anna" };
    API["/api/assemblies/A2027-01"] = detail({
      can_reply: false, minutes: "Protokoll: Generalversammlung 2027\n\n1. Begrüssung",
      assembly: assembly({ status: "closed", status_label: "abgeschlossen", held: true, has_minutes: true, minutes_approved: "2027-03-27",
        agenda: [item("t8", "election", { decision })] }),
    });
    const { el, dispose } = await show("/assembly/A2027-01", ["assembly"], []);
    expect(el.querySelector("ol.agenda .decision")?.textContent).toContain("gewählt");
    expect(el.querySelector("ol.agenda .decision")?.textContent).toContain("Ja 20 · Nein 1 · Enthaltungen 2");
    expect(el.querySelector(".body.minutes")?.textContent).toContain("1. Begrüssung");
    expect(el.querySelector('a[href="/api/assemblies/A2027-01/minutes.pdf"]')).not.toBeNull();
    expect(el.querySelector("#reply")).toBeNull();
    dispose();
  });
  it("explain that the module is off", async () => {
    const { el, dispose } = await show("/assembly", [], []);
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect(el.querySelector(".mainnav")?.textContent).not.toContain("GV");
    dispose();
  });
});
