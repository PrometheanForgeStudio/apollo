import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  BanIcon,
  CopyIcon,
  EllipsisIcon,
  PackageOpenIcon,
  SquarePenIcon,
  Trash2Icon,
  VolumeXIcon,
} from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"

import {
  duplicate,
  type GraphNode,
  type NodeKind,
  remove,
} from "@/lib/studio/workflow"
import { setMode } from "@/lib/studio/workflow-edit"
import { unpack, usedBy } from "@/lib/studio/subgraphs"
import { EditorContext } from "./editor-context"

/** What can be done to a node, in a menu on its header. */
export function NodeActions({
  node,
  kind,
}: {
  node: GraphNode
  kind: NodeKind | undefined
}) {
  const { t } = useTranslation("studio")
  const editor = React.useContext(EditorContext)
  if (!editor) return null
  const { commit } = editor
  const inner = usedBy(node)
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="ghost"
            size="icon-xs"
            className="nodrag nopan"
            aria-label={t("workflows.nodeOptions")}
            title={t("workflows.nodeOptions")}
          />
        }
        onClick={(e) => e.stopPropagation()}
      >
        <EllipsisIcon />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="w-48"
        // The menu is drawn outside the node, but its clicks still reach it in React.
        onClick={(e) => e.stopPropagation()}
      >
        {inner ? (
          <>
            <DropdownMenuItem onClick={() => editor.open(inner)}>
              <SquarePenIcon />
              {t("workflows.openSubgraph")}
            </DropdownMenuItem>
            <DropdownMenuItem
              onClick={() => commit((g) => unpack(g, node.id, editor.taken()))}
            >
              <PackageOpenIcon />
              {t("workflows.unpack")}
            </DropdownMenuItem>
          </>
        ) : null}
        {kind && !kind.editor
          ? (["mute", "bypass"] as const).map((mode) => (
              <DropdownMenuItem
                key={mode}
                onClick={() =>
                  commit((g) =>
                    setMode(g, [node.id], node.mode === mode ? undefined : mode)
                  )
                }
              >
                {mode === "mute" ? <VolumeXIcon /> : <BanIcon />}
                {node.mode === mode
                  ? t("workflows.turnOn")
                  : t(`workflows.modes.${mode}`)}
              </DropdownMenuItem>
            ))
          : null}
        {/* A workflow has only one of some nodes. */}
        {kind?.only ? null : (
          <DropdownMenuItem
            onClick={() => commit((g) => duplicate(g, node.id, editor.taken()))}
          >
            <CopyIcon />
            {t("workflows.duplicate")}
          </DropdownMenuItem>
        )}
        <DropdownMenuSeparator />
        <DropdownMenuItem
          variant="destructive"
          onClick={() => commit((g) => remove(g, [node.id], []))}
        >
          <Trash2Icon />
          {t("workflows.deleteNode")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
