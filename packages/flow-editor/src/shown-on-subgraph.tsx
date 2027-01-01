import { useTranslation } from "react-i18next"

import { Label } from "@workspace/ui/components/label"
import { Switch } from "@workspace/ui/components/switch"

import {
  inputPorts,
  type Graph,
  type GraphNode,
  type NodeKind,
} from "@workspace/flow-editor/model/workflow"
import { isShown, setShown, type Shown } from "@workspace/flow-editor/model/subgraphs"
import type { Commit } from "@workspace/flow-editor/node-settings"

/** Which ports and settings of a node inside a subgraph its users see. */
export function ShownOnSubgraph({
  graph,
  name,
  node,
  kind,
  commit,
}: {
  /** The view inside the subgraph. */
  graph: Graph
  name: string
  node: GraphNode
  kind: NodeKind
  /** Changes the whole graph. */
  commit: Commit
}) {
  const { t } = useTranslation("flowEditor")
  const subgraph = graph.subgraphs?.[name]
  if (!subgraph) return null
  const rows: [Shown, string][] = [
    ...Object.keys(inputPorts(graph, node, kind)).map((p): [Shown, string] => [
      "input",
      p,
    ]),
    ...Object.keys(kind.outputs).map((p): [Shown, string] => ["output", p]),
    ...Object.keys(kind.params).map((p): [Shown, string] => ["setting", p]),
  ]
  return (
    <fieldset className="grid gap-1.5">
      <legend className="mb-1.5 text-sm font-medium">
        {t("shownOnSubgraph")}
      </legend>
      {rows.map(([what, port]) => (
        <Label key={`${what}-${port}`} className="text-xs font-normal">
          <Switch
            size="sm"
            checked={isShown(subgraph, what, node.id, port)}
            onCheckedChange={(on) =>
              commit((g) => setShown(g, name, what, node.id, port, on))
            }
          />
          {t(`shown.${what}` as const, { name: port })}
        </Label>
      ))}
    </fieldset>
  )
}
