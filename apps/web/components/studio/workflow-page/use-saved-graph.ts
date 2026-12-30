import * as React from "react"
import { useTranslation } from "react-i18next"

import { done, failed } from "@/components/studio/common"
import type { useHistory } from "@/components/studio/editor/use-history"
import { studio, useStudio } from "@/lib/studio/api"
import { arrange, type Graph } from "@/lib/studio/workflow"

/** The edited graph against the saved file: what is unsaved, what is wrong, saving and exporting. */
export function useSavedGraph({
  initial,
  first,
  own,
  history,
}: {
  initial: Graph
  first: string | null
  own: string
  history: ReturnType<typeof useHistory>
}) {
  const { t } = useTranslation("studio")
  const { graph } = history
  const address = own ? `/assets/${own}/workflow` : null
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
  const take = React.useEffectEvent(async () => {
    try {
      const { workflow, problem } = await studio<{
        workflow: Graph
        problem: string | null
      }>(address ?? `/workflows/${graph.id}`)
      const next = workflow.nodes.every((n) => n.position)
        ? workflow
        : arrange(workflow)
      const theirs = JSON.stringify(next)
      if (theirs === saved) return
      if (dirty) return setOutside(true)
      history.commit(() => next)
      setSaved(theirs)
      setChecked({ text: theirs, problem })
      done(t("workflows.reloaded"))
    } catch (e) {
      failed(e)
    }
  })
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

  async function save() {
    try {
      const { problem } = await studio<{ problem: string | null }>(
        address ?? `/workflows/${graph.id}`,
        { method: "PUT", body: { workflow: graph } }
      )
      setSaved(text)
      setOutside(false)
      setChecked({ text, problem })
      done(t("workflows.saved"))
      return true
    } catch (e) {
      failed(e)
      return false
    }
  }

  return {
    address,
    text,
    setSaved,
    checked,
    dirty,
    problem,
    outside,
    download,
    save,
  }
}
