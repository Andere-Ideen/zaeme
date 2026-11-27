// What a module's frontend declares (src/modules/external/<key>/index.tsx): its pages and the
// entries it puts into core's slots (menu, dashboard, help, my data, member page, settings).
// Kept apart from the registry so that a module's index.tsx imports nothing that imports it back.
import type { Component } from "solid-js";
import type { Catalogs } from "./i18n";

/** The version of the frontend surface (`zaeme`, src/plugin-api.ts); the same as zaeme.module_api's. */
export const API_VERSION: [number, number] = [1, 1];

/** Where a menu entry goes: next to the association's pages, the members, the bookkeeping, or the admin pages. */
export type MenuSection = "verein" | "mitglieder" | "buchhaltung" | "admin";

export interface ModuleRoute {
  /** `/<key>` or below. */
  path: string;
  component: Component;
}

export interface MenuEntry {
  section: MenuSection;
  /** A German source text (marked with N_), translated with the module's catalogs. */
  label: string;
  href: string;
  /** Shown only when this is true (a permission: `() => can("hello.manage")`). */
  when?: () => boolean;
}

export interface DashboardCard {
  /** Cards are sorted by `order` (default 100). */
  order?: number;
  component: Component;
}

export interface HelpCard {
  title: string;
  component: Component;
}

export interface MemberSection {
  component: Component<{ memberId: string }>;
}

export interface SettingsSection {
  title: string;
  component: Component;
}

export interface FrontendModule {
  /** The same key as the Python descriptor. */
  key: string;
  /** The frontend surface version it was written for (default: this one). */
  api?: [number, number];
  /** Its translations: core translates the labels it puts into slots with these. */
  catalogs?: Catalogs;
  routes?: ModuleRoute[];
  menu?: MenuEntry[];
  dashboard?: DashboardCard[];
  help?: HelpCard[];
  /** Sections on *Meine Daten* (the logged-in member's ID as `memberId`). */
  me?: MemberSection[];
  /** Sections on the board's member page. */
  memberEdit?: MemberSection[];
  /** Sections on *Einstellungen*, each with its own form and route. */
  settings?: SettingsSection[];
}

/** A module's frontend: `export default defineModule({ key: "hello", … })`. Must do nothing else at load time. */
export function defineModule(m: FrontendModule): FrontendModule {
  return m;
}
