import { flush } from "solid-js";
import { describe, expect, it } from "vitest";
import { ApiError } from "../src/api";
import { clearFlash, flash, flashError, messages } from "../src/flash";

describe("flash messages", () => {
  it("belong to one page and are replaced when another page gets one", () => {
    clearFlash();
    flash("Gespeichert.", "ok", "/me");
    flashError(new ApiError(403, "Kein Zugriff"), "/me");
    flush();
    expect(messages().map((m) => [m.kind, m.text])).toEqual([["ok", "Gespeichert."], ["error", "Kein Zugriff"]]);
    flash("Gebucht.", "ok", "/finance/txn/2026-001");
    flush();
    expect(messages().map((m) => m.path)).toEqual(["/finance/txn/2026-001"]);
  });
});
