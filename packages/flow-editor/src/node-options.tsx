import * as React from "react"
import { useTranslation } from "react-i18next"

import { Label } from "@workspace/ui/components/label"

import { Choice } from "@workspace/flow-editor/choice"
import { change, type GraphNode, type NodeKind } from "@workspace/flow-editor/model/workflow"
import { EditorContext } from "@workspace/flow-editor/editor-context"
import { ShownOnSubgraph } from "@workspace/flow-editor/shown-on-subgraph"

/** The selected node's provider and gate, and what of it a subgraph shows. */
export function NodeOptions({
  node,
  kind,
}: {
  node: GraphNode
  kind: NodeKind
}) {
  const { t } = useTranslation("flowEditor")
  const editor = React.useContext(EditorContext)
  if (!editor) return null
  const set = (patch: Partial<GraphNode>) =>
    editor.commit((g) => change(g, node.id, patch))
  const providers = kind.providers.length > 1
  // A subgraph has no gate of its own: its nodes keep theirs.
  const gate = !kind.editor && !kind.subgraph
  const { inside } = editor
  if (!providers && !gate && !inside) return null
  return (
    <div className="nodrag grid cursor-default gap-2 border-t p-3">
      {providers ? (
        <div className="grid gap-1.5">
          <Label htmlFor={`provider-${node.id}`} className="text-xs">
            {t("provider")}
          </Label>
          <Choice
            id={`provider-${node.id}`}
            value={node.provider ?? kind.providers[0]!}
            choices={kind.providers.map((p) => ({ value: p, label: p }))}
            onChange={(v) =>
              set({ provider: v === kind.providers[0] ? undefined : v })
            }
          />
        </div>
      ) : null}
      {gate ? (
        <div className="grid gap-1.5">
          <Label htmlFor={`approval-${node.id}`} className="text-xs">
            {t("approval")}
          </Label>
          <Choice
            id={`approval-${node.id}`}
            // Left unsaid, a node has the first of its gates: a script's always waits.
            value={node.approval ?? kind.approvals[0] ?? "none"}
            choices={kind.approvals.map((a) => ({
              value: a,
              label: t(`approvals.${a}`),
            }))}
            onChange={(v) =>
              set({
                approval:
                  v === kind.approvals[0]
                    ? undefined
                    : (v as GraphNode["approval"]),
              })
            }
          />
        </div>
      ) : null}
      {inside ? (
        <ShownOnSubgraph
          graph={editor.graph}
          name={inside.name}
          node={node}
          kind={kind}
          commit={inside.commit}
        />
      ) : null}
    </div>
  )
}
