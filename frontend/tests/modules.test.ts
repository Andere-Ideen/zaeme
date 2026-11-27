import { flush } from "solid-js";
import { beforeEach, describe, expect, it } from "vitest";
import { adoptLang } from "../src/i18n";
import { type ModuleInfo, selectionProblem } from "../src/modules";

const mod = (key: string, requires: string[] = []): ModuleInfo => ({
  key, label: key.toUpperCase(), description: "", requires: requires.map((r) => ({ key: r, label: r.toUpperCase() })),
  required_by: [], chosen: false, enabled: false, available: true, unavailable_reason: "",
  external: false, broken: false, package: "", version: "", source_url: "", permissions: [],
});
const all = [mod("invoices"), mod("reminders", ["invoices"]), mod("groups")];

describe("module selection", () => {
  beforeEach(() => { adoptLang("de"); flush(); });
  it("accepts a module together with what it needs", () => {
    expect(selectionProblem(new Set(["invoices", "reminders"]), all)).toBe("");
    expect(selectionProblem(new Set(), all)).toBe("");
  });
  it("explains a missing requirement instead of switching it silently", () => {
    expect(selectionProblem(new Set(["reminders", "groups"]), all)).toContain("REMINDERS braucht INVOICES");
    adoptLang("fr");
    flush();
    expect(selectionProblem(new Set(["reminders"]), all)).toContain("REMINDERS nécessite INVOICES");
  });
});
