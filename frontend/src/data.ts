import { createMemo } from "solid-js";
import { lang } from "./i18n";

/**
 * Load page data from the API. The fetcher may read route params or search params; it runs
 * again when they or the language change (labels come translated from the server). Read the
 * result inside JSX under <Loading>; call refresh(accessor) after a write.
 */
export function useData<T>(fetcher: () => Promise<T>) {
  return createMemo(() => {
    lang();
    return fetcher();
  });
}
