import * as React from "react"
import { useTranslation } from "react-i18next"
import {
  BanIcon,
  CopyIcon,
  EllipsisIcon,
  PackageOpenIcon,
  PuzzleIcon,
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
} from "@workspace/flow-editor/model/workflow"
import {
  extensionNode,
  ExtensionsContext,
} from "@workspace/flow-editor/extensions"
import { setMode } from "@workspace/flow-editor/model/edit"
import { withParam } from "@workspace/flow-editor/node-settings"
import { unpack, usedBy } from "@workspace/flow-editor/model/subgraphs"
import { EditorContext } from "@workspace/flow-editor/editor-context"

/** What can be done to a node, in a menu on its header. */
export function NodeActions({
  node,
  kind,
}: {
  node: GraphNode
  kind: NodeKind | undefined
}) {
  const { t } = useTranslation("flowEditor")
  const editor = React.useContext(EditorContext)
  const { nodeMenu } = React.useContext(ExtensionsContext)
  if (!editor) return null
  const { commit } = editor
  const inner = usedBy(node)
  const added = nodeMenu.filter((a) => !a.types || a.types.includes(node.type))
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="ghost"
            size="icon-xs"
            className="nodrag nopan"
            aria-label={t("nodeOptions")}
            title={t("nodeOptions")}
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
              {t("openSubgraph")}
            </DropdownMenuItem>
            <DropdownMenuItem
              onClick={() => commit((g) => unpack(g, node.id, editor.taken()))}
            >
              <PackageOpenIcon />
              {t("unpack")}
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
                  ? t("turnOn")
                  : t(`modes.${mode}`)}
              </DropdownMenuItem>
            ))
          : null}
        {/* A workflow has only one of some nodes. */}
        {kind?.only ? null : (
          <DropdownMenuItem
            onClick={() => commit((g) => duplicate(g, node.id, editor.taken()))}
          >
            <CopyIcon />
            {t("duplicate")}
          </DropdownMenuItem>
        )}
        {added.length ? <DropdownMenuSeparator /> : null}
        {added.map(({ key, title, icon: Icon = PuzzleIcon, run }) => (
          <DropdownMenuItem
            key={key}
            onClick={() =>
              run(
                extensionNode(node, (name, value) =>
                  commit((g) => withParam(g, node, name, value))
                )
              )
            }
          >
            <Icon />
            {title}
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem
          variant="destructive"
          onClick={() => commit((g) => remove(g, [node.id], []))}
        >
          <Trash2Icon />
          {t("deleteNode")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
