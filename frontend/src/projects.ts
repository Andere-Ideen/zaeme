// Cost centres / projects (defined in the settings, stored as the beancount tag #projekt-<key>).
import type { Model } from "./api";

export type Project = Model<"Project">;
export type ProjectLine = Model<"ProjectLine">;

/** The rows of the project form (one pr_key and pr_label per row, pr_active holds the indexes of the ticked rows).
 *  A row without label is dropped: an unused project is removed, a new empty row is ignored. */
export function readProjectRows(fd: FormData): Model<"ProjectIn">[] {
  const keys = fd.getAll("pr_key").map(String), labels = fd.getAll("pr_label").map(String);
  const on = new Set(fd.getAll("pr_active").map(String));
  return labels.map((label, i) => ({ key: keys[i] ?? "", label: label.trim(), active: on.has(String(i)) }))
    .filter((p) => p.label);
}

/** The projects to choose from when booking or moving a booking: the active ones, plus the current one
 *  should it be closed already (so the select shows what the booking has). */
export function projectChoices(active: Project[], current?: string | null, label?: string | null): Project[] {
  return current && !active.some((p) => p.key === current)
    ? [...active, { key: current, label: label || current, active: false }]
    : active;
}

/** A result below zero is shown in red. */
export function resultClass(line: Pick<ProjectLine, "result">): string {
  return Number(line.result) < 0 ? "neg" : "";
}
