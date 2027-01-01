import * as React from "react"
import { useTranslation } from "react-i18next"

import { done, failed } from "@workspace/studio-web/ui"
import type { useGraphHistory } from "@workspace/flow-editor/use-graph-history"
import { studio, StudioError, useStudio } from "@workspace/studio-web/api"
import { arrange, type Graph } from "@workspace/flow-editor/model/workflow"

/** The edited graph against the saved file: what is unsaved, what is wrong, saving and exporting. */
type SavedFile = {
  workflow: Graph
  problem: string | null
  revision: string
}

export function useSavedGraph({
  initial,
  revision: read,
  first,
  own,
  history,
}: {
  initial: Graph
  /** Of the saved file, as it was when this was opened. */
  revision: string
  first: string | null
  own: string
  history: ReturnType<typeof useGraphHistory>
}) {
  const { t } = useTranslation("studio")
  const { graph } = history
  const address = own ? `/assets/${own}/workflow` : null
  const url = address ?? `/workflows/${graph.id}`
  // The saved file that what is here comes from: a save over any other is refused.
  const revision = React.useRef(read)
  const [conflict, setConflict] = React.useState(false)
  const [saved, setSaved] = React.useState(() => JSON.stringify(initial))
  const [checked, setChecked] = React.useState({
    text: saved,
    problem: first,
  })
  const text = JSON.stringify(graph)
  const dirty = text !== saved
  const problem = checked.problem

  // Say what is wrong while it is edited, once the changes pause.
  React.useEffect(() => {
    if (text === checked.text) return
    const timer = setTimeout(async () => {
      try {
        const { problem } = await studio<{ problem: string | null }>(
          "/workflow-check",
          { method: "POST", body: { workflow: JSON.parse(text) } }
        )
        setChecked({ text, problem })
      } catch (e) {
        failed(e)
      }
    }, 500)
    return () => clearTimeout(timer)
  }, [text, checked.text])

  React.useEffect(() => {
    if (!dirty) return
    const warn = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [dirty])

  // Saved by someone else, an agent say: take it, unless that would lose an edit made here.
  const { data: listing } = useStudio<{
    workflows: { id: string; updated: number }[]
  }>("/workflows", 3000)
  const listed = listing?.workflows.find((w) => w.id === graph.id)?.updated
  const { data: ownFile } = useStudio<{ updated: number | null }>(
    own ? `/assets/${own}/workflow-updated` : null,
    3000
  )
  // What was opened may be a version's graph, not the file: only a later save replaces it.
  const [opened, setOpened] = React.useState<number | null>()
  if (ownFile && opened === undefined) setOpened(ownFile.updated)
  const updated = !own
    ? listed
    : ownFile?.updated !== opened
      ? (ownFile?.updated ?? undefined)
      : undefined
  const [outside, setOutside] = React.useState(false)
  /** Take the saved file. Unsaved edits are only given up when `discard` says so. */
  async function load(discard: boolean) {
    try {
      const file = await studio<SavedFile>(url)
      const next = file.workflow.nodes.every((n) => n.position)
        ? file.workflow
        : arrange(file.workflow)
      const theirs = JSON.stringify(next)
      if (theirs === saved && !discard) {
        revision.current = file.revision
        return
      }
      if (dirty && !discard) return setOutside(true)
      // One step, so undo brings back what was here.
      history.commit(() => next)
      revision.current = file.revision
      setSaved(theirs)
      setOutside(false)
      setConflict(false)
      setChecked({ text: theirs, problem: file.problem })
      done(t("workflows.reloaded"))
    } catch (e) {
      failed(e)
    }
  }
  const take = React.useEffectEvent(() => load(false))
  React.useEffect(() => {
    if (updated) void take()
  }, [updated])

  function download() {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(graph, null, 2) + "\n"], {
        type: "application/json",
      })
    )
    const link = document.createElement("a")
    link.href = url
    link.download = `${graph.id}.workflow.json`
    link.click()
    URL.revokeObjectURL(url)
  }
  // What runs is the saved file, and only a whole graph runs. An asset's own is saved by the run.
  const runnable = (!!own || !dirty) && !problem && text === checked.text

  /** Write the graph over the file of revision `over`. A refusal for that opens the choice. */
  async function put(over = revision.current) {
    try {
      const file = await studio<SavedFile>(url, {
        method: "PUT",
        body: { workflow: graph, revision: over },
      })
      revision.current = file.revision
      setSaved(text)
      setOutside(false)
      setConflict(false)
      setChecked({ text, problem: file.problem })
    } catch (e) {
      if (e instanceof StudioError && e.status === 409) setConflict(true)
      throw e
    }
  }

  async function save(over?: string) {
    try {
      await put(over)
      done(t("workflows.saved"))
      return true
    } catch (e) {
      // A conflict has its own dialog.
      if (!(e instanceof StudioError && e.status === 409)) failed(e)
      return false
    }
  }

  async function overwrite() {
    // A file that is gone has no revision.
    const now = await studio<SavedFile>(url).then(
      (file) => file.revision,
      () => ""
    )
    await save(now)
  }

  return {
    address,
    text,
    checked,
    dirty,
    problem,
    outside,
    download,
    save,
    put,
    conflict,
    closeConflict: () => setConflict(false),
    reload: () => load(true),
    overwrite,
  }
}
