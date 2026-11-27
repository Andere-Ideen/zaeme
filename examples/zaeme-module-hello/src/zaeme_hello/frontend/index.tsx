// What the module adds to Zäme's app. Imported when the app loads: nothing but defineModule() here.
import { lazy } from "solid-js";
import { can, defineModule, N_ } from "zaeme";
import { catalogs } from "./i18n";
import { HelloCard, HelloHelp } from "./HelloCard";

export default defineModule({
  key: "hello",
  api: [1, 0],
  catalogs,
  routes: [{ path: "/hello", component: lazy(() => import("./Hello")) }],
  menu: [{ section: "verein", label: N_("Gruss"), href: "/hello", when: () => can("hello.manage") }],
  dashboard: [{ order: 40, component: HelloCard }],
  help: [{ title: N_("Gruss des Vorstands"), component: HelloHelp }],
});
