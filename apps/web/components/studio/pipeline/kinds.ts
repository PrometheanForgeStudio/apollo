import { COLOUR, type Kind } from "@workspace/flow-editor/kinds"
import type { Artifact } from "@/lib/studio/types"

export { COLOUR, type Kind }

/** For a stage that has not run: what its port or the artifact it reads is called. */
const NAMED: Record<string, Kind> = {
  mesh: "mesh",
  raw: "mesh",
  shape: "mesh",
  image: "image",
  back: "image",
  left: "image",
  right: "image",
  mask: "image",
  picture: "image",
  picture_back: "image",
  report: "report",
  processing: "report",
  engine: "report",
  cameras: "data",
  audio: "audio",
}

/** The kind of a "<stage>:<artifact>": what was made says, else the names. */
export function kindOf(
  ref: string,
  port: string,
  artifacts: Record<string, Artifact>
): Kind {
  const made = artifacts[ref]?.kind.split(".")[0]
  if (made && made in COLOUR) return made as Kind
  return NAMED[port] ?? NAMED[ref.split(":")[1]!] ?? "other"
}
