"use client"

import { useTranslation } from "react-i18next"
import { PackageOpenIcon, SquarePenIcon, Trash2Icon } from "lucide-react"
import "@xyflow/react/dist/style.css"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent } from "@workspace/ui/components/card"
import { Label } from "@workspace/ui/components/label"
import { Choice, Muted } from "@/components/studio/common"
import {
  change,
  type Graph,
  type GraphNode,
  type NodeKinds,
  remove,
} from "@/lib/studio/workflow"
import { type Mode, setMode } from "@/lib/studio/workflow-edit"
import { unpack, usedBy } from "@/lib/studio/subgraphs"
import { type Commit, NodeSettings } from "./node-settings"
import { Typed } from "./typed"

/** The picked node's title, settings, provider and gate. */
export function NodeInspector({
  graph,
  selected,
  kinds,
  commit,
  onOpen,
  taken,
  children,
}: {
  graph: Graph
  selected: GraphNode | undefined
  kinds: NodeKinds
  commit: Commit
  /** Show what is inside a subgraph. */
  onOpen: (name: string) => void
  taken: () => string[]
  /** More about the picked node. */
  children?: React.ReactNode
}) {
  const { t } = useTranslation("studio")
  const kind = selected ? kinds[selected.type] : undefined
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
            {usedBy(selected) ? (
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => onOpen(usedBy(selected)!)}
                >
                  <SquarePenIcon data-icon="inline-start" />
                  {t("workflows.openSubgraph")}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => commit((g) => unpack(g, selected.id, taken()))}
                >
                  <PackageOpenIcon data-icon="inline-start" />
                  {t("workflows.unpack")}
                </Button>
              </div>
            ) : null}
            <NodeSettings
              graph={graph}
              node={selected}
              kinds={kinds}
              commit={commit}
              where="panel"
            />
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
            {kind?.editor ? null : (
              <>
                <div className="grid gap-1.5">
                  <Label htmlFor="node-mode">{t("workflows.mode")}</Label>
                  <Choice
                    id="node-mode"
                    value={selected.mode ?? "run"}
                    choices={(["run", "mute", "bypass"] as const).map(
                      (mode) => ({
                        value: mode,
                        label: t(`workflows.modes.${mode}`),
                      })
                    )}
                    onChange={(v) =>
                      commit((g) =>
                        setMode(
                          g,
                          [selected.id],
                          v === "run" ? undefined : (v as Mode)
                        )
                      )
                    }
                  />
                </div>
                <div
                  className="grid gap-1.5"
                  // A subgraph has no gate of its own: its nodes keep theirs.
                  hidden={!!kind?.subgraph}
                >
                  <Label htmlFor="node-approval">
                    {t("workflows.approval")}
                  </Label>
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
              </>
            )}
            {children}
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
