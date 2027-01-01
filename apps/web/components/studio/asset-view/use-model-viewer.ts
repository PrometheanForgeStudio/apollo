import * as React from "react"

import type {
  Comparison,
  Controller,
  Hit,
  Pin,
} from "@workspace/viewer/glb-view"
import type { Draft } from "@workspace/studio-web/types/reviews"
import { page, report as tellPage } from "@workspace/studio-web/page/state"
import type { AssetDetail, Note } from "@/lib/studio/types"
import { spherical } from "./utils"

/** What is drawn on the model, what clicking it does, and what the agent can reach. */
export function useModelViewer({
  id,
  version,
  asset,
  notes,
  draft,
  setDraft,
  setPicked,
  setAgainst,
  setMode,
}: {
  id: string
  version: string
  asset: AssetDetail | undefined
  notes: Note[] | undefined
  draft: Draft | null
  setDraft: React.Dispatch<React.SetStateAction<Draft | null>>
  setPicked: (version: string | null) => void
  setAgainst: (version: string) => void
  setMode: (mode: Comparison["mode"]) => void
}) {
  const [pinsShown, setPinsShown] = React.useState("open")
  const [controller, setController] = React.useState<Controller | null>(null)
  // The draft's spot is the one mark; notes are numbered pins.
  const marks = React.useMemo(
    () =>
      draft?.point ? [{ point: draft.point, size: 0.02, through: true }] : [],
    [draft]
  )
  // Pins belong to the version they were made on, and to the one made for them.
  const pins = React.useMemo<Pin[]>(
    () =>
      (notes ?? []).flatMap((n) => {
        const here = n.version === version || n.changed_in === version
        const open = ["open", "waiting", "changed"].includes(n.state)
        if (
          !n.point ||
          !here ||
          pinsShown === "none" ||
          (pinsShown === "open" && !open)
        )
          return []
        const tone =
          n.state === "done" || n.state === "declined" ? "done" : n.state
        const { point, node, local } = n
        return [{ id: n.id, label: n.id.slice(1), point, node, local, tone }]
      }),
    [notes, version, pinsShown]
  )
  const pin = React.useCallback(
    (point: [number, number, number], shot: string, hit: Hit, close: string) =>
      setDraft((d) => d && { ...d, point, shot, close, hit }),
    [setDraft]
  )
  const select = React.useCallback(
    (hit: Hit) => {
      const { point, normal, object, material } = hit
      page.picked = { asset: id, version, point, normal, object, material }
      tellPage(true)
    },
    [id, version]
  )
  const openNote = React.useCallback(
    (noteId: string) => {
      page.note = noteId
      const note = notes?.find((n) => n.id === noteId)
      if (note?.camera)
        controller?.camera({
          ...spherical(note.camera),
          target: note.camera.target,
        })
      document
        .getElementById(`note-${noteId}`)
        ?.scrollIntoView({ block: "nearest", behavior: "smooth" })
      tellPage(true)
    },
    [notes, controller]
  )
  // What the agent's tools reach while this model is on screen.
  React.useEffect(() => {
    if (!controller) return
    page.viewer = {
      asset: id,
      version,
      controller,
      open: (other) => setPicked(other),
      compare: (other, how) => {
        if (other && !asset?.versions.includes(other))
          throw new Error(`No version ${other}`)
        setAgainst(other)
        if (how) setMode(how)
      },
    }
    tellPage()
    return () => {
      page.viewer = null
    }
  }, [controller, id, version, asset?.versions, setPicked, setAgainst, setMode])

  return {
    marks,
    pins,
    pin,
    select,
    openNote,
    setPinsShown,
    setController,
  }
}

export type ModelViewer = ReturnType<typeof useModelViewer>
