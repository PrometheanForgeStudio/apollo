import * as React from "react"
import type { Node, NodeProps } from "@xyflow/react"

import { GroupBox } from "@workspace/flow/group-box"

import { EditorContext } from "@workspace/flow-editor/editor-context"
import { changeGroup } from "@workspace/flow-editor/model/edit"
import type { Group } from "@workspace/flow-editor/model/workflow"

// Not "group": React Flow styles a node type of that name itself.
export type GroupNode = Node<{ group: Group }, "frame">

/** The id a group has on the canvas, apart from any node's. */
export const GROUP = "group:"

export function GroupCard({ data: { group }, selected }: NodeProps<GroupNode>) {
  const editor = React.useContext(EditorContext)
  return (
    <GroupBox
      id={group.id!}
      title={group.title ?? ""}
      selected={selected}
      onTitle={(title) =>
        editor?.commit((g) => changeGroup(g, group.id!, { title }))
      }
      onResize={(box) =>
        editor?.commit((g) => changeGroup(g, group.id!, box))
      }
    />
  )
}
