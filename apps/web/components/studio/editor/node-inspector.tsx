"use client"

import { useTranslation } from "react-i18next"
import { Trash2Icon } from "lucide-react"
import "@xyflow/react/dist/style.css"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import { Label } from "@workspace/ui/components/label"
import { Choice, Muted } from "@/components/studio/common"
import {
  ask,
  change,
  type Graph,
  type GraphNode,
  inputOf,
  keep,
  type NodeKind,
  remove,
  setDefault,
} from "@/lib/studio/workflow"
import { Setting } from "./setting"
import { Typed } from "./typed"

/** The picked node's title, settings, provider and gate. */
export function NodeInspector({
  graph,
  selected,
  kind,
  commit,
}: {
  graph: Graph
  selected: GraphNode | undefined
  kind: NodeKind | undefined
  commit: (next: (graph: Graph) => Graph) => void
}) {
  const { t } = useTranslation("studio")
  const set = (patch: Partial<GraphNode>) =>
    selected && commit((g) => change(g, selected.id, patch))

  return (
    <Card className="h-fit">
      <CardContent className="grid gap-3">
        {!selected ? (
          <Muted>{t("workflows.pick")}</Muted>
        ) : (
          <>
            <div className="grid gap-1.5">
              <Label htmlFor="node-title">{t("workflows.title")}</Label>
              <Typed
                key={selected.id}
                id="node-title"
                type="text"
                value={selected.title ?? ""}
                placeholder={kind?.title ?? selected.type}
                onCommit={(v) => set({ title: v || undefined })}
              />
            </div>
            {Object.entries(kind?.params ?? {}).map(([name, param]) => (
              <Setting
                key={`${selected.id}-${name}`}
                graph={graph}
                node={selected}
                name={name}
                param={param}
                onChange={(value) => {
                  const input = inputOf(selected.params?.[name])
                  if (input !== null)
                    return commit((g) => setDefault(g, input, value))
                  const params = { ...selected.params, [name]: value }
                  if (value === undefined) delete params[name]
                  set({ params })
                }}
                onAsk={(asked) =>
                  commit((g) => (asked ? ask : keep)(g, selected.id, name))
                }
              />
            ))}
            {(kind?.providers.length ?? 0) > 1 ? (
              <div className="grid gap-1.5">
                <Label htmlFor="node-provider">{t("workflows.provider")}</Label>
                <Choice
                  id="node-provider"
                  value={selected.provider ?? kind!.providers[0]!}
                  choices={kind!.providers.map((p) => ({
                    value: p,
                    label: p,
                  }))}
                  onChange={(v) =>
                    set({
                      provider: v === kind!.providers[0] ? undefined : v,
                    })
                  }
                />
              </div>
            ) : null}
            <div className="grid gap-1.5">
              <Label htmlFor="node-approval">{t("workflows.approval")}</Label>
              <Choice
                id="node-approval"
                // Left unsaid, a node has the first of its gates: a script's always waits.
                value={selected.approval ?? kind?.approvals[0] ?? "none"}
                choices={(kind?.approvals ?? ["none"]).map((a) => ({
                  value: a,
                  label: t(`workflows.approvals.${a}`),
                }))}
                onChange={(v) =>
                  set({
                    approval:
                      v === kind?.approvals[0]
                        ? undefined
                        : (v as GraphNode["approval"]),
                  })
                }
              />
            </div>
            <Button
              variant="destructive"
              size="sm"
              onClick={() => commit((g) => remove(g, [selected.id], []))}
            >
              <Trash2Icon data-icon="inline-start" />{" "}
              {t("workflows.deleteNode")}
            </Button>
          </>
        )}
      </CardContent>
    </Card>
  )
}
