import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"

import type { Graph } from "@workspace/flow-editor/model/workflow"
import type { Commit } from "@workspace/flow-editor/node-settings"
import { Typed } from "@workspace/flow/typed"

/** Where the canvas is, the way back and the open subgraph's title. */
export function ScopeBar({
  graph,
  path,
  onUp,
  commit,
}: {
  /** The whole graph. */
  graph: Graph
  path: string[]
  onUp: (depth: number) => void
  commit: Commit
}) {
  const { t } = useTranslation("flowEditor")
  const name = path.at(-1)
  if (!name) return null
  const title = (of: string) => graph.subgraphs?.[of]?.title || of
  return (
    <nav
      aria-label={t("scope")}
      className="flex flex-wrap items-center gap-1 text-sm"
    >
      <Button variant="ghost" size="sm" onClick={() => onUp(0)}>
        {graph.label ?? graph.id}
      </Button>
      {path.slice(0, -1).map((of, i) => (
        <Button key={of} variant="ghost" size="sm" onClick={() => onUp(i + 1)}>
          / {title(of)}
        </Button>
      ))}
      <span className="text-muted-foreground">/</span>
      <div className="w-56">
        <Typed
          key={name}
          id="subgraph-title"
          type="text"
          label={t("subgraphTitle")}
          value={graph.subgraphs?.[name]?.title ?? ""}
          placeholder={name}
          onCommit={(next) =>
            commit((g) => ({
              ...g,
              subgraphs: {
                ...g.subgraphs,
                [name]: { ...g.subgraphs![name]!, title: next || undefined },
              },
            }))
          }
        />
      </div>
    </nav>
  )
}
