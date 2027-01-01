import type { AssetSummary } from "@workspace/studio-web/types/assets"

export type Filter =
  | "all"
  | "exported"
  | "needsWork"
  | "running"
  | "rightsUnknown"
  | "openNotes"
  | "waiting"

export const FILTERS: [Filter, (a: AssetSummary) => boolean][] = [
  ["all", () => true],
  ["exported", (a) => a.latest_version?.level === "exported"],
  [
    "needsWork",
    (a) =>
      ["failed", "cancelled", "rejected"].includes(
        a.latest_version?.status ?? ""
      ),
  ],
  ["running", (a) => a.latest_version?.status === "running"],
  [
    "rightsUnknown",
    (a) => (a.latest_version?.licence ?? "unknown") === "unknown",
  ],
  ["openNotes", (a) => (a.open_notes ?? 0) > 0],
  ["waiting", (a) => a.latest_version?.status === "awaiting-approval"],
]

export const SORTS: Record<
  string,
  (a: AssetSummary, b: AssetSummary) => number
> = {
  updated: (a, b) => b.updated_at.localeCompare(a.updated_at),
  name: (a, b) => a.name.localeCompare(b.name),
  notes: (a, b) => (b.open_notes ?? 0) - (a.open_notes ?? 0),
  heaviest: (a, b) =>
    (b.latest_version?.main_artifact?.bytes ?? 0) -
    (a.latest_version?.main_artifact?.bytes ?? 0),
}

export const statusOf = (a: AssetSummary) =>
  a.latest_version
    ? a.latest_version.interrupted
      ? "interrupted"
      : a.latest_version.status
    : "planned"
