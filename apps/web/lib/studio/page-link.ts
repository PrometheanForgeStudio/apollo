/** What this tab shows, for the agents that look at it (see components/studio/page-link.tsx). */

import type { Controller, Hit } from "@workspace/viewer/glb-view"
import { studio } from "@workspace/studio-web/api"

export const TAB =
  typeof crypto === "undefined"
    ? ""
    : Array.from(crypto.getRandomValues(new Uint32Array(3)), (n) =>
        n.toString(36)
      ).join("-")

type Viewer = {
  asset: string
  version: string
  controller: Controller
  open: (version: string) => void
  compare: (against: string, mode?: "slider" | "side") => void
}

export const page: {
  viewer: Viewer | null
  picked: (Omit<Hit, "camera"> & { asset: string; version: string }) | null
  note: string | null
} = { viewer: null, picked: null, note: null }

let sent = ""
let at = 0

/** Says what the tab shows, when it changed or to stay known. `used` marks the person's tab. */
export function report(used = false) {
  const viewer = page.viewer
  const state = {
    page: window.location.pathname + window.location.search,
    asset: viewer?.asset,
    version: viewer?.version,
    ...viewer?.controller.state(),
    picked: page.picked,
    note: page.note,
  }
  const text = JSON.stringify(state)
  if (!used && text === sent && Date.now() - at < 10_000) return
  sent = text
  at = Date.now()
  void studio(`/page/state?tab=${TAB}`, {
    method: "POST",
    body: { state, used: used && document.hasFocus() },
  }).catch(() => {
    sent = ""
  })
}
