/** What a connection carries, and its colour. The labels on the ports say the same without it. */
export const COLOUR = {
  mesh: "#8b5cf6",
  image: "#f59e0b",
  report: "#94a3b8",
  data: "#0ea5e9",
  audio: "#10b981",
  other: "#a8a29e",
}
export type Kind = keyof typeof COLOUR

// Port types that carry a mesh or a picture under a name of their own.
const AS: Record<string, Kind> = {
  json: "data",
  lod: "mesh",
  "web-mesh": "mesh",
  "mesh-file": "mesh",
  "sheet-prop": "mesh",
  mask: "image",
}

/** The colour of a port type. */
export const colour = (type: string) => {
  const first = type.split("|")[0]!
  if (/(report|check)$/.test(first)) return COLOUR.report
  return COLOUR[AS[first] ?? (first as Kind)] ?? COLOUR.other
}

/** The colour a node goes by: of what it makes, or of what it takes. */
export const tintOf = (
  outputs: Record<string, string>,
  inputs: Record<string, string>
) => colour(Object.values(outputs)[0] ?? Object.values(inputs)[0] ?? "other")
