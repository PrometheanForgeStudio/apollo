import { useHistory } from "@workspace/flow/use-history"

import type { Graph } from "@workspace/flow-editor/model/workflow"

/** The graph and what it was before. Only the graph: never a run, a file or a decision. */
export function useGraphHistory(initial: Graph) {
  const { value, ...history } = useHistory(initial)
  return { graph: value, ...history }
}
