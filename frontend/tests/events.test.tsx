// Module "events": the events list and page, the public sign-up page, the helpers; meeting series of groups.
import { flush } from "solid-js";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptLang } from "../src/i18n";
import { eventBody, freeText, placesText, type Event } from "../src/modules/events/events";
import { meetingBody, parseDates, repeatText } from "../src/modules/groups/meetings";
import { cleanup, fill, mount } from "./helpers";

const counts = { confirmed: 6, waiting: 0, signups: 3, free: 34 };
const ev = (more: Partial<Event> = {}): Event => ({
  id: "20261201-abcdef", title: "Sommerfest", start: "2027-06-19T17:00", end: "2027-06-19T23:30",
  location: "Festplatz", description: "Grill und Musik", places: 40, waitlist: true, public: true, status: "planned",
  signup_until: null, open: true, group: null, counts, my_signup: null, can_manage: false, purged: null, ...more,
});
const LIST = { upcoming: [ev({ my_signup: { id: "s1", people: 2, status: "waiting", note: "" } })], past: [],
  can_create: false, can_manage_all: false, groups: [], retention_days: 30 };
const PUBLIC = { name: "Musikverein", privacy_url: "", max_people: 10, retention_days: 30, token: "form-token",
  event: { id: "20261201-abcdef", title: "Sommerfest", start: "2027-06-19T17:00", end: "2027-06-19T23:30",
    location: "Festplatz", description: "", places: 40, free: 3, waitlist: true, status: "planned", open: true, signup_until: null } };

beforeEach(() => {
  adoptLang("de");
  flush();
  vi.stubGlobal("confirm", () => true);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("event helpers", () => {
  it("read the event form and describe the places", () => {
    const fd = new FormData();
    for (const [k, v] of Object.entries({ title: " Konzert ", day: "2027-05-08", start_time: "20:00", end_time: "01:00",
      location: "Kirche", description: "Programm", places: "120", waitlist: "on", group: "", signup_day: "2027-05-06" })) fd.set(k, v);
    expect(eventBody(fd)).toEqual({ title: "Konzert", start: "2027-05-08T20:00", end: "2027-05-09T01:00", location: "Kirche",
      description: "Programm", places: 120, waitlist: true, public: false, group: "", signup_until: "2027-05-06T23:59" });
    expect(placesText(40, { confirmed: 6, free: 34 })).toBe("34 von 40 Plätzen frei");
    expect(placesText(40, { confirmed: 40, free: 0 })).toBe("ausgebucht");
    expect(placesText(0, { confirmed: 12, free: null })).toBe("12 angemeldet");
    expect(freeText(40, 0, true)).toBe("Ausgebucht – Anmeldung auf die Warteliste");
    expect(freeText(0, null, false)).toBe("");
  });

  it("read a meeting series and its skipped dates", () => {
    expect(parseDates("24.12.2026, 2026-12-31; 7.1.2027")).toEqual(["2026-12-24", "2026-12-31", "2027-01-07"]);
    const fd = new FormData();
    for (const [k, v] of Object.entries({ title: "Probe", day: "2026-12-03", start_time: "19:30", end_time: "21:30",
      freq: "weekly", until: "2027-03-25", skip: "24.12.2026" })) fd.set(k, v);
    expect(meetingBody(fd).repeat).toEqual({ freq: "weekly", until: "2027-03-25", skip: ["2026-12-24"] });
    fd.set("freq", "");
    expect(meetingBody(fd).repeat).toEqual({ freq: "", until: "", skip: [] });
    fd.delete("freq");
    expect(meetingBody(fd).repeat).toBeUndefined();          // a form without the field keeps the series
    expect(repeatText({ freq: "monthly-day", until: "2027-06-30" })).toBe("monatlich am gleichen Wochentag bis 30.06.2027");
    expect(repeatText(null)).toBe("");
  });
});

describe("events pages", () => {
  it("list the events with my sign-up and the menu entry", async () => {
    const { el } = await mount("/events", { modules: ["groups", "events"], get: { "/api/events": LIST } });
    expect(el.querySelector("h1")?.textContent).toBe("Anlässe");
    expect(el.querySelector("table.list tbody")?.textContent).toContain("34 von 40 Plätzen frei");
    expect(el.querySelector(".badge.e-waiting")?.textContent).toBe("Warteliste");
    expect(el.textContent).not.toContain("Neuer Anlass");
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).toContain("/events");
  });

  it("is off without the module", async () => {
    const { el } = await mount("/events", { modules: ["groups"], get: { "/api/events": LIST } });
    expect(el.textContent).toContain("Modul ausgeschaltet");
    expect([...el.querySelectorAll("nav a")].map((a) => a.getAttribute("href"))).not.toContain("/events");
  });

  it("sign a member up and show the board the sign-up list", async () => {
    const detail = { event: ev({ can_manage: true }), public_url: "http://localhost/signup/20261201-abcdef", can_manage_all: true,
      groups: [], retention_days: 30, signups: [
        { id: "s1", at: "2026-11-25T10:00:00+01:00", name: "Hans Gast", email: "hans@example.org", people: 4, status: "confirmed", note: "", member: null },
        { id: "s2", at: "2026-11-25T11:00:00+01:00", name: "Dario Beispiel", email: "", people: 2, status: "waiting", note: "", member: "M0004" }] };
    const { el, writes } = await mount("/events/20261201-abcdef", {
      modules: ["groups", "events"], permissions: ["events.manage"], get: { "/api/events/20261201-abcdef": detail },
      write: () => ({ event: detail.event, message: "Danke! Deine Anmeldung ist bestätigt." }) });
    const rows = [...el.querySelectorAll("table.list tbody tr")].map((tr) => tr.textContent);
    expect(rows[0]).toContain("Hans Gast");
    expect(rows[1]).toContain("Warteliste");
    expect(el.querySelector('a[href="/api/events/20261201-abcdef/signups.csv"]')).not.toBeNull();
    expect(el.textContent).toContain("http://localhost/signup/20261201-abcdef");
    const form = [...el.querySelectorAll("form")].find((f) => f.querySelector('[name="people"]'))!;
    fill(form, "people", "3");
    form.requestSubmit();
    await new Promise((r) => setTimeout(r, 0));
    expect(writes().at(-1)).toMatchObject({ method: "POST", url: "/api/events/20261201-abcdef/signup", body: { people: 3, note: "" } });
  });
});

describe("public sign-up page", () => {
  it("signs a guest up without login", async () => {
    const { el, writes } = await mount("/signup/20261201-abcdef", { anonymous: true, modules: ["groups", "events"],
      get: { "/api/public/events/20261201-abcdef": PUBLIC },
      write: () => [201, { message: "Danke! Deine Anmeldung ist bestätigt.", status: "confirmed" }] });
    expect(el.querySelector("h1")?.textContent).toBe("Sommerfest");
    expect(el.textContent).toContain("Noch 3 Plätze frei");
    expect(el.textContent).toContain("30 Tage nach dem Anlass gelöscht");
    const form = el.querySelector("form") as HTMLFormElement;
    fill(form, "name", "Hans Gast");
    fill(form, "email", "hans@example.org");
    fill(form, "people", "2");
    (form.elements.namedItem("consent_privacy") as HTMLInputElement).checked = true;
    form.requestSubmit();
    await new Promise((r) => setTimeout(r, 0));
    expect(writes().at(-1)).toMatchObject({ method: "POST", url: "/api/public/events/20261201-abcdef",
      body: { name: "Hans Gast", email: "hans@example.org", people: 2, consent_privacy: true, token: "form-token", website: "" } });
    await new Promise((r) => setTimeout(r, 0));
    flush();
    expect(el.querySelector(".flash")?.textContent).toContain("Anmeldung ist bestätigt");
  });

  it("signs off with the link from the mail", async () => {
    const { el, writes } = await mount("/signup/20261201-abcdef?cancel=abc.def", { anonymous: true, modules: ["groups", "events"],
      get: { "/api/public/events/20261201-abcdef": PUBLIC }, write: () => ({ message: "Du bist abgemeldet." }) });
    expect(el.textContent).toContain("abmelden?");
    (el.querySelector("form") as HTMLFormElement).requestSubmit();
    await new Promise((r) => setTimeout(r, 0));
    expect(writes().at(-1)).toMatchObject({ url: "/api/public/events/20261201-abcdef/cancel", body: { token: "abc.def" } });
  });
});
