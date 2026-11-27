// Typed calls to the module's own routes (api-types.ts: scripts/api-types.sh --module hello).
import { typedApi } from "zaeme";
import type { components, paths } from "./api-types";

export const api = typedApi<paths>();
export type Model<K extends keyof components["schemas"]> = components["schemas"][K];
