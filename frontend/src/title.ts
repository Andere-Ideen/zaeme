import { createEffect, onCleanup } from "solid-js";
import { session } from "./session";

/** Set the browser tab title: "<page> · <association> · Zäme". */
export function useTitle(title: () => string) {
  createEffect(
    () => [title(), session()?.association.name ?? ""] as const,
    ([page, name]) => {
      document.title = [page, name, "Zäme"].filter(Boolean).join(" · ");
    },
  );
}

/** A class on <body> while the page is shown (print layout of reports and invoices). */
export function useBodyClass(name: string) {
  document.body.classList.add(name);
  onCleanup(() => document.body.classList.remove(name));
}
