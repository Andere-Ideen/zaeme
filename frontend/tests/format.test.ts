import { describe, expect, it } from "vitest";
import { date, hasAmount, money, statusClass, suggestUsername } from "../src/format";

describe("format", () => {
  it("formats money the Swiss way", () => {
    expect(money("1234567.5")).toBe("1'234'567.50");
    expect(money("-80")).toBe("-80.00");
    expect(money("0", true)).toBe("");
    expect(money(null)).toBe("");
  });
  it("formats ISO dates as dd.mm.yyyy", () => {
    expect(date("2026-03-07")).toBe("07.03.2026");
    expect(date(null)).toBe("");
  });
  it("maps invoice statuses to the CSS classes", () => {
    expect(statusClass("überfällig")).toBe("s-ueberfaellig");
    expect(statusClass("teilbezahlt")).toBe("s-teilbezahlt");
  });
  it("recognises amounts in Swiss notation", () => {
    expect(hasAmount("5,50")).toBe(true);
    expect(hasAmount("1'000.00")).toBe(true);
    expect(hasAmount("0.00")).toBe(false);
    expect(hasAmount("")).toBe(false);
  });
  it("suggests login names that match the username pattern", () => {
    const pattern = /^[a-z0-9][a-z0-9._-]{1,39}$/;
    expect(suggestUsername({ first_name: "Jürg", last_name: "Müller" })).toBe("juerg.mueller");
    expect(suggestUsername({ first_name: "Céline", last_name: "D'Amico" })).toBe("celine.damico");
    expect(suggestUsername({ first_name: "François", last_name: "de la Tour" })).toBe("francois.delatour");
    expect(suggestUsername({ first_name: "-Anna", last_name: "Muster-" })).toBe("anna.muster");
    for (const name of ["juerg.mueller", suggestUsername({ first_name: "Zoë", last_name: "SSe" })]) expect(name).toMatch(pattern);
  });
});
