import { flush } from "solid-js";
import { render } from "@solidjs/web";
import { afterEach, describe, expect, it } from "vitest";
import { CustomFieldInput } from "../src/components/ui";
import { accessOf, choices, inputType, orphans, parseOptions, readFieldRows, type CustomField } from "../src/memberFields";

const INSTRUMENT: CustomField = { key: "instrument", label: "Instrument", type: "choice", options: ["Trompete", "Posaune"],
  member_visible: true, member_editable: true };
const UNIFORM: CustomField = { key: "uniform", label: "Uniform-Nr.", type: "text", options: [], member_visible: true,
  member_editable: false };

describe("custom member fields", () => {
  it("map the two flags to one access choice", () => {
    expect(accessOf(INSTRUMENT)).toBe("editable");
    expect(accessOf(UNIFORM)).toBe("visible");
    expect(accessOf({ member_visible: false, member_editable: false })).toBe("board");
  });
  it("read the settings rows, dropping those without label", () => {
    const fd = new FormData();
    const row = (key: string, label: string, type: string, options: string, access: string) => {
      fd.append("mf_key", key); fd.append("mf_label", label); fd.append("mf_type", type);
      fd.append("mf_options", options); fd.append("mf_access", access);
    };
    row("instrument", " Instrument ", "choice", "Trompete, , Posaune,Trompete", "editable");
    row("uniform", "", "text", "", "visible");        // emptied: removed
    row("", "Lizenz", "text", "ignored", "board");     // new; options only for a choice
    expect(readFieldRows(fd)).toEqual([
      { key: "instrument", label: "Instrument", type: "choice", options: ["Trompete", "Posaune"], member_visible: true, member_editable: true },
      { key: "", label: "Lizenz", type: "text", options: [], member_visible: false, member_editable: false },
    ]);
    expect(parseOptions(" S,M , L,,S")).toEqual(["S", "M", "L"]);
  });
  it("keep a stored value that is no longer an option, and list values of removed fields", () => {
    expect(choices(INSTRUMENT, "Trompete")).toEqual(["Trompete", "Posaune"]);
    expect(choices(INSTRUMENT, "Tuba")).toEqual(["Trompete", "Posaune", "Tuba"]);
    expect(choices(INSTRUMENT, "")).toEqual(["Trompete", "Posaune"]);
    expect(orphans({ instrument: "Tuba", alt: "x", leer: "" }, [INSTRUMENT, UNIFORM])).toEqual([["alt", "x"]]);
    expect(orphans(undefined, [INSTRUMENT])).toEqual([]);
  });
  it("use a text input for a date field holding a value from before the type changed", () => {
    const DATE: CustomField = { ...UNIFORM, type: "date" };
    expect(inputType(DATE, "")).toBe("date");
    expect(inputType(DATE, "2026-04-03")).toBe("date");
    expect(inputType(DATE, "Frühling 2020")).toBe("text");
    expect(inputType(UNIFORM, "2026-04-03")).toBe("text");
  });
});

describe("CustomFieldInput", () => {
  let dispose: (() => void) | undefined;
  afterEach(() => { dispose?.(); document.body.innerHTML = ""; });
  it("names the input custom.<key> and selects the stored value", () => {
    const root = document.createElement("div");
    document.body.append(root);
    dispose = render(() => <form><CustomFieldInput field={INSTRUMENT} value="Tuba" /><CustomFieldInput field={UNIFORM} value="14" readonly /></form>, root);
    flush();
    const select = root.querySelector<HTMLSelectElement>("select[name='custom.instrument']")!;
    expect([...select.options].map((o) => o.value)).toEqual(["", "Trompete", "Posaune", "Tuba"]);
    expect(select.value).toBe("Tuba");
    const input = root.querySelector<HTMLInputElement>("input[name='custom.uniform']")!;
    expect(input.value).toBe("14");
    expect(input.readOnly).toBe(true);
  });
});
