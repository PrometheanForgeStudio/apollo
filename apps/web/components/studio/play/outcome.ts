import type { PlayState } from "@/lib/studio/types"

export type Kind = NonNullable<PlayState["run"]>["kind"]

/** How a finished run reads, by kind: when it failed, and when it went well. A game only stops. */
const ENDED = {
  tests: ["play.failed", "play.passed"],
  build: ["play.buildFailed", "play.buildPassed"],
  script: ["play.scriptFailed", "play.scriptRan"],
  simulate: ["play.simulationFailed", "play.simulated"],
  install: ["play.installFailed", "play.installed"],
  export: ["play.exportFailed", "play.exported"],
} as const

/** The message for how a run stands. */
export function outcome({
  kind,
  running,
  exit_code,
}: NonNullable<PlayState["run"]>) {
  if (running) return "play.running"
  if (kind === "game" || exit_code === null) return "play.stopped"
  const [failed, passed] = ENDED[kind]
  return exit_code ? failed : passed
}
