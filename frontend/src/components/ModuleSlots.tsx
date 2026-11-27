// Core's slots for the external modules (src/moduleRegistry.ts): menu entries, dashboard cards,
// help cards and sections on the member pages and the settings. Only for modules that are on;
// each entry renders inside its own error boundary, so a module's bug shows in its own place.
import { Errored, For, Loading } from "solid-js";
import type { Component } from "solid-js";
import type { JSX } from "@solidjs/web";
import { t } from "../i18n";
import { externalModules, moduleText } from "../moduleRegistry";
import type { FrontendModule, MenuSection } from "../moduleTypes";
import { has } from "../session";
import { gate } from "./ModuleGate";

const on = () => externalModules().filter((m) => has(m.key));

/** One module's part of a page, inside its own error boundary. */
export function Guarded(props: { module: FrontendModule; children: JSX.Element }) {
  return (
    <Errored fallback={(err) => (
      <div class="flash error small">
        {t("Fehler im Modul %(module)s: %(message)s", {
          module: props.module.key, message: err() instanceof Error ? (err() as Error).message : String(err()),
        })}
      </div>
    )}>
      <Loading fallback={<p class="loading">{t("Laden…")}</p>}>{props.children}</Loading>
    </Errored>
  );
}

/** A module page as a route: the gate (explained while off) and the error boundary. */
export function modulePage(key: string, Page: Component): Component {
  const m = () => externalModules().find((x) => x.key === key) ?? { key };
  return gate(key, () => <Guarded module={m()}><Page /></Guarded>);
}

/** The menu entries modules add to one section of the main menu, as links (`components/Layout.tsx` groups them). */
export function moduleMenuItems(section: MenuSection): { href: string; label: string }[] {
  return on().flatMap((m) => (m.menu ?? [])
    .filter((e) => e.section === section && (e.when?.() ?? true))
    .map((e) => ({ href: e.href, label: moduleText(m, e.label) })));
}

export function ModuleMenu(props: { section: MenuSection }) {
  return <For each={moduleMenuItems(props.section)}>{(x) => <a href={x.href}>{x.label}</a>}</For>;
}

export function ModuleDashboard() {
  const cards = () => on().flatMap((m) => (m.dashboard ?? []).map((c) => ({ m, c })))
    .sort((a, b) => (a.c.order ?? 100) - (b.c.order ?? 100));
  return <For each={cards()}>{(x) => { const C = x.c.component; return <Guarded module={x.m}><C /></Guarded>; }}</For>;
}

export function ModuleHelp() {
  const cards = () => on().flatMap((m) => (m.help ?? []).map((h) => ({ m, h })));
  return (
    <For each={cards()}>
      {(x) => {
        const C = x.h.component;
        return (
          <section class="card">
            <h2>{moduleText(x.m, x.h.title)}</h2>
            <Guarded module={x.m}><C /></Guarded>
          </section>
        );
      }}
    </For>
  );
}

/** Sections with a member ID: `slot="me"` on *Meine Daten*, `slot="memberEdit"` on the member page. */
export function ModuleMemberSections(props: { slot: "me" | "memberEdit"; memberId: string }) {
  const parts = () => on().flatMap((m) => (m[props.slot] ?? []).map((s) => ({ m, s })));
  return (
    <For each={parts()}>
      {(x) => { const C = x.s.component; return <Guarded module={x.m}><C memberId={props.memberId} /></Guarded>; }}
    </For>
  );
}

export function ModuleSettings() {
  const parts = () => on().flatMap((m) => (m.settings ?? []).map((s) => ({ m, s })));
  return (
    <For each={parts()}>
      {(x) => {
        const C = x.s.component;
        return (
          <section class="card">
            <h2>{moduleText(x.m, x.s.title)}</h2>
            <Guarded module={x.m}><C /></Guarded>
          </section>
        );
      }}
    </For>
  );
}

/** Is there anything for this slot? (to leave out an empty heading) */
export function hasModuleMenu(section: MenuSection): boolean {
  return on().some((m) => (m.menu ?? []).some((e) => e.section === section && (e.when?.() ?? true)));
}

