import { createSignal, flush } from "solid-js";
import { render } from "@solidjs/web";
import { describe, expect, it, vi } from "vitest";
import { AccountSelect, MemberField } from "../src/components/ui";

// Every source file of the SPA, as text (the sweep for reactive selected= below).
const SOURCES = import.meta.glob("../src/**/*.tsx", { query: "?raw", import: "default", eager: true }) as Record<string, string>;

/** The opening tag that starts at ``at`` (up to its ">", skipping the "=>" and ">" inside {…}). */
function openingTag(src: string, at: number): string {
  let depth = 0;
  for (let i = at; i < src.length; i++) {
    const c = src[i];
    if (c === "{") depth++;
    else if (c === "}") depth--;
    else if (c === ">" && depth === 0) return src.slice(at, i + 1);
  }
  return src.slice(at);
}

/** <option> elements with a reactive selected= whose select is not controlled (no onChange on the
 * select or its form): there a re-render can put the old choice back over the user's. */
function uncontrolledSelected(src: string): number[] {
  const lines: number[] = [];
  for (const m of src.matchAll(/<option\b/g)) {
    const tag = openingTag(src, m.index);
    if (!/\sselected=\{/.test(tag)) continue;
    const before = src.slice(0, m.index);
    const select = openingTag(src, before.lastIndexOf("<select"));
    const formAt = before.lastIndexOf("<form");
    const form = formAt >= 0 ? openingTag(src, formAt) : "";
    if (!/\sonChange=/.test(select) && !/\sonChange=/.test(form)) lines.push(before.split("\n").length);
  }
  return lines;
}

function mount(ui: () => unknown) {
  const el = document.createElement("div");
  document.body.append(el);
  const dispose = render(ui as () => never, el);
  flush();
  return { el, close: () => { dispose(); el.remove(); } };
}

const BANK = { name: "Assets:1020-Bank", display: "1020 Bank" };
const POST = { name: "Assets:1010-Post", display: "1010 Postkonto" };

describe("selects keep the user's choice", () => {
  it("no uncontrolled select in the SPA sets a reactive selected=", () => {
    expect(Object.keys(SOURCES).length).toBeGreaterThan(30);
    const found = Object.entries(SOURCES).flatMap(([file, src]) => uncontrolledSelected(src).map((n) => `${file}:${n}`));
    expect(found).toEqual([]);
  });
  it("the sweep finds the pattern it looks for", () => {
    expect(uncontrolledSelected(`<form onSubmit={x}><select name="a"><option value="1" selected={v() === "1"}>1</option></select></form>`)).toEqual([1]);
    expect(uncontrolledSelected(`<select name="a" onChange={go}><option selected={v() === "1"}>1</option></select>`)).toEqual([]);
    expect(uncontrolledSelected(`<form onChange={go}><select name="a"><option selected={v() === "1"}>1</option></select></form>`)).toEqual([]);
    expect(uncontrolledSelected(`<select name="a"><For each={xs()}>{(x) => <option defaultSelected={x === v()}>{x}</option>}</For></select>`)).toEqual([]);
  });
  it("AccountSelect keeps a choice when its preselection is written again with the same value", () => {
    const warn = vi.spyOn(console, "warn");
    // equals: false fires again with the same value, as a template does when another binding changes
    const [preset, setPreset] = createSignal<string | null>(BANK.name, { equals: false });
    const { el, close } = mount(() => <form><AccountSelect name="money" accounts={[BANK, POST]} selected={preset()} empty="– bitte wählen –" /></form>);
    const select = el.querySelector<HTMLSelectElement>("select[name=money]")!;
    expect(select.value).toBe(BANK.name);
    select.value = POST.name;              // the user's choice
    setPreset(BANK.name);
    flush();
    expect(select.value).toBe(POST.name);
    expect(warn.mock.calls.flat().join(" ")).not.toContain("UNCOMMITTED_INPUT_OVERWRITTEN");
    warn.mockRestore();
    close();
  });
  it("AccountSelect starts on the empty choice when nothing is preselected", () => {
    const { el, close } = mount(() => <form><AccountSelect name="money" accounts={[BANK, POST]} selected={null} empty="– bitte wählen –" /></form>);
    expect(el.querySelector<HTMLSelectElement>("select[name=money]")!.value).toBe("");
    close();
  });
  it("a member field select starts on the stored value", () => {
    const field = { key: "status", label: "Status", type: "status" };
    const { el, close } = mount(() => (
      <form><MemberField field={field} value="passive" categories={[]} statuses={{ active: "aktiv", passive: "passiv" }} /></form>
    ));
    expect(el.querySelector<HTMLSelectElement>("select[name=status]")!.value).toBe("passive");
    close();
  });
});
