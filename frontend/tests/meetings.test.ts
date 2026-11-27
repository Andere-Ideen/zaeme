import { describe, expect, it } from "vitest";
import {
  absoluteUrl, bestOptions, formatWhen, joinDateTime, meetingBody, nextDay, slot, splitDateTime, tally, webcalUrl,
} from "../src/modules/groups/meetings";

function form(fields: [string, string][]): FormData {
  const fd = new FormData();
  for (const [k, v] of fields) fd.append(k, v);
  return fd;
}

describe("meeting dates", () => {
  it("joins date and time inputs into the API format", () => {
    expect(joinDateTime("2026-12-03", "19:30")).toBe("2026-12-03T19:30");
    expect(joinDateTime("2026-12-03", "19:30:00")).toBe("2026-12-03T19:30");
    expect(joinDateTime("2026-12-03", "")).toBe("");
    expect(joinDateTime("", "19:30")).toBe("");
  });
  it("splits the API format for prefilling", () => {
    expect(splitDateTime("2026-12-03T19:30")).toEqual({ date: "2026-12-03", time: "19:30" });
    expect(splitDateTime("")).toEqual({ date: "", time: "" });
  });
  it("puts an end before the start on the next day", () => {
    expect(nextDay("2026-12-31")).toBe("2027-01-01");
    expect(nextDay("2028-02-28")).toBe("2028-02-29");
    expect(slot("2026-12-31", "20:00", "01:00")).toEqual({ start: "2026-12-31T20:00", end: "2027-01-01T01:00" });
    expect(slot("2026-12-03", "19:30", "")).toEqual({ start: "2026-12-03T19:30", end: "" });
    expect(slot("2026-12-03", "", "21:00")).toBeNull();
  });
  it("formats start and end the Swiss way", () => {
    expect(formatWhen("2026-12-03T19:30", "2026-12-03T21:30")).toBe("03.12.2026 19:30–21:30");
    expect(formatWhen("2026-12-03T19:30", "")).toBe("03.12.2026 19:30");
    expect(formatWhen("2026-12-31T20:00", "2027-01-01T01:00")).toBe("31.12.2026 20:00 – 01.01.2027 01:00");
    expect(formatWhen(null)).toBe("");
  });
});

describe("meeting form", () => {
  it("sends one date row as a fixed meeting", () => {
    const body = meetingBody(form([["title", " Probe "], ["location", "Saal"], ["agenda", "1. Lieder"],
      ["day", "2026-12-03"], ["start_time", "19:30"], ["end_time", "21:30"], ["email", "on"]]));
    expect(body).toEqual({ title: "Probe", location: "Saal", agenda: "1. Lieder",
      start: "2026-12-03T19:30", end: "2026-12-03T21:30", email: true });
  });
  it("sends several date rows as a poll and skips empty rows", () => {
    const body = meetingBody(form([["title", "Höck"],
      ["day", "2026-12-03"], ["start_time", "19:30"], ["end_time", ""],
      ["day", ""], ["start_time", ""], ["end_time", ""],
      ["day", "2026-12-10"], ["start_time", "18:00"], ["end_time", "20:00"]]));
    expect(body.options).toEqual([{ start: "2026-12-03T19:30", end: "" }, { start: "2026-12-10T18:00", end: "2026-12-10T20:00" }]);
    expect(body.start).toBe("2026-12-03T19:30");
    expect(body.email).toBe(false);
  });
  it("keeps the ids of existing poll options, so their votes survive an edit", () => {
    const body = meetingBody(form([["title", "Höck"],
      ["option_id", "o1"], ["day", "2026-12-03"], ["start_time", "19:30"], ["end_time", ""],
      ["option_id", ""], ["day", "2026-12-10"], ["start_time", "18:00"], ["end_time", ""]]));
    expect(body.options).toEqual([{ start: "2026-12-03T19:30", end: "", id: "o1" }, { start: "2026-12-10T18:00", end: "" }]);
  });
});

describe("polls", () => {
  const options = [{ id: "o1", start: "2026-12-03T19:30", end: "" }, { id: "o2", start: "2026-12-10T19:30", end: "" }];
  it("counts the votes per option", () => {
    const votes = [{ member_id: "M1", name: "A", options: ["o1", "o2"] }, { member_id: "M2", name: "B", options: ["o2", "x"] }];
    expect(tally(options, votes)).toEqual({ o1: 1, o2: 2 });
    expect(bestOptions(options, votes)).toEqual(["o2"]);
    expect(bestOptions(options, [])).toEqual([]);
  });
});

describe("calendar feed", () => {
  it("makes the feed URL absolute and offers webcal", () => {
    expect(absoluteUrl("/api/calendar/abc.ics", "https://verein.ch")).toBe("https://verein.ch/api/calendar/abc.ics");
    expect(absoluteUrl("https://x.ch/api/calendar/abc.ics", "http://localhost")).toBe("https://x.ch/api/calendar/abc.ics");
    expect(webcalUrl("https://verein.ch/api/calendar/abc.ics")).toBe("webcal://verein.ch/api/calendar/abc.ics");
  });
});
