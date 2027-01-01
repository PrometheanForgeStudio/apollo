import * as React from "react"

import { studio } from "@workspace/studio-web/api"
import type { Graph } from "@workspace/flow-editor/model/workflow"
import type { Plan } from "./types"

/** What running the graph would do, asked again once the changes pause. */
export function useWorkflowPlan(
  graph: Graph | undefined,
  remote: boolean,
  engine: string
) {
  const [planned, setPlanned] = React.useState<{
    key: string
    plan: Plan
  } | null>(null)

  const key = graph
    ? JSON.stringify({
        workflow: graph,
        allow_remote: remote,
        engine,
      })
    : ""

  React.useEffect(() => {
    if (!key) return
    let cancelled = false
    const timer = setTimeout(async () => {
      const plan = await studio<Plan>("/workflow-plan", {
        method: "POST",
        body: JSON.parse(key) as object,
      }).catch((e: Error): Plan => ({ ok: false, error: e.message }))
      if (!cancelled) setPlanned({ key, plan })
    }, 400)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [key])

  const plan = planned?.key === key ? planned.plan : null
  const usesRemote = plan?.plan?.some((r) => r.remote) ?? false

  return { plan, usesRemote }
}
