import * as React from "react"
import { useRouter } from "next/navigation"

import type { Shown } from "@workspace/studio-web/files/file-preview"
import type { Deciding } from "@/components/studio/gates"
import { useWorkflowRun } from "@/components/studio/workflow-run"
import { assetHref, useStudio, versionUrl } from "@workspace/studio-web/api"
import type { Run } from "@/lib/studio/types"
import type { Graph } from "@workspace/flow-editor/model/workflow"

/** The run on the canvas: whose it is, what each node made and what is going on now. */
export function useShownRun(graph: Graph, own: string) {
  const router = useRouter()
  // The asset whose run is on the canvas, kept in the address so a reload has it.
  const [shown, setShown] = React.useState(
    () => new URLSearchParams(window.location.search).get("asset") ?? ""
  )
  const [since, setSince] = React.useState(0)
  const [started, setStarted] = React.useState(() =>
    new URLSearchParams(window.location.search).has("run")
  )
  const [run, setRun] = React.useState(
    () => new URLSearchParams(window.location.search).get("run") ?? ""
  )
  const [opened, setOpened] = React.useState<Shown | null>(null)
  const [gate, setGate] = React.useState<Deciding | null>(null)
  const last = useWorkflowRun(
    graph,
    shown,
    since,
    own && !started
      ? (new URLSearchParams(window.location.search).get("from") ?? "")
      : undefined
  )
  // A reload forgets which run was started here: the queue still knows.
  const { data: queue } = useStudio<Run[]>(shown ? "/runs" : null, 3000)
  // Any run on this asset: the one that goes on after a gate names no workflow. Only a node that the
  // shown version says is running takes it.
  const going =
    queue?.find(
      (r) =>
        (r.status === "running" || r.status === "queued") &&
        r.args.includes(shown)
    )?.id ?? run
  const { data: live } = useStudio<{ run: Run }>(
    going ? `/runs/${going}` : null,
    2000
  )

  function show(id: string) {
    setShown(id)
    const url = new URL(window.location.href)
    if (id) url.searchParams.set("asset", id)
    else url.searchParams.delete("asset")
    window.history.replaceState(null, "", url)
  }

  const runs = Object.fromEntries(
    Object.entries(last.nodes).map(([node, result]) => [
      node,
      {
        ...result,
        asset: shown,
        version: last.version,
        onOpen: (path: string) =>
          setOpened({
            name: path,
            url: versionUrl(shown, last.version, path),
          }),
        onDecide: (stage: string, approve: boolean) =>
          setGate({ asset: shown, version: last.version, stage, approve }),
        onRead: () => router.push(assetHref(shown, { v: last.version })),
      },
    ])
  )

  return {
    shown,
    show,
    setSince,
    setStarted,
    run,
    setRun,
    opened,
    setOpened,
    gate,
    setGate,
    last,
    going,
    live,
    runs,
  }
}
