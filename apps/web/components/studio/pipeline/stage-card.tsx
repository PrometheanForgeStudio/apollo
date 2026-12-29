"use client"

import { useTranslation } from "react-i18next"
import { MoreHorizontalIcon } from "lucide-react"
import { Handle, type NodeProps, Position } from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@workspace/ui/components/dropdown-menu"
import { cn } from "@workspace/ui/lib/utils"
import { DecideButtons } from "@/components/studio/gates"
import {
  ApprovalChip,
  CopiedFrom,
  STAGE_ICON,
} from "@/components/studio/stage-state"
import { WIDTH } from "./layout"
import { Ports } from "./ports"
import type { StageNode } from "./types"

/** Gates with something to read before deciding, which the Stages tab shows. */
const READ_FIRST = /^(request|change|download|build(-\d+)?)$/

export function StageCard({
  data: { row, state, gate, inputs, outputs, waiting, shown, sounds, actions },
}: NodeProps<StageNode>) {
  const { t } = useTranslation("studio")
  const status = state?.status ?? (row.skip_reason ? "skipped" : "pending")
  const why = state?.error ?? state?.reason ?? row.skip_reason
  return (
    <div
      className={cn(
        // A canvas nobody edits turns the pointer off on its nodes.
        "pointer-events-auto grid gap-1 rounded-lg border bg-card p-3 text-card-foreground shadow-sm",
        status === "awaiting-approval" && "border-amber-500",
        (status === "failed" || status === "rejected") && "border-destructive"
      )}
      style={{ width: WIDTH }}
      title={why}
    >
      <Handle
        id="order"
        type="target"
        position={Position.Left}
        style={{ top: 20, opacity: 0 }}
      />
      <div className="flex items-start gap-2 text-sm">
        <span className="pt-0.5">{STAGE_ICON[status]}</span>
        <span className="line-clamp-2 flex-1 font-medium">{row.title}</span>
        {actions ? (
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <Button
                  variant="ghost"
                  size="icon"
                  className="nodrag nopan -mt-1 -mr-1 size-6"
                />
              }
              aria-label={t("panels.nodeActions", { stage: row.title })}
            >
              <MoreHorizontalIcon />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-auto min-w-44">
              <DropdownMenuItem onClick={() => actions.onAgain(row.id)}>
                {t("panels.runNode")}
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => actions.onUntil(row.id)}>
                {t("panels.runUntil")}
              </DropdownMenuItem>
              {state?.cache ? (
                <DropdownMenuItem onClick={() => actions.onForget(row.id)}>
                  {t("panels.forgetNode")}
                </DropdownMenuItem>
              ) : null}
            </DropdownMenuContent>
          </DropdownMenu>
        ) : null}
      </div>
      <span className="truncate font-mono text-xs text-muted-foreground">
        {row.provider_name ?? row.provider}
      </span>
      <CopiedFrom state={state} />
      {row.approval && gate ? (
        <ApprovalChip state={gate.state} when={row.approval} />
      ) : row.approval ? (
        <Badge variant="outline" className="text-[10px] text-muted-foreground">
          {t(
            row.approval === "before"
              ? "panels.asksApprovalBefore"
              : "panels.asksApprovalAfter"
          )}
        </Badge>
      ) : null}
      {inputs.length || outputs.length ? (
        <div className="flex justify-between gap-2">
          <Ports ports={inputs} side="target" />
          <Ports ports={outputs} side="source" />
        </div>
      ) : null}
      {shown ? (
        <div className="nodrag nopan grid grid-cols-2 gap-1 pt-1">
          {shown.pictures.slice(0, 4).map((picture) => (
            <button
              key={picture.path}
              type="button"
              className={cn(shown.pictures.length === 1 && "col-span-2")}
              onClick={() => shown.onOpen(picture.path)}
            >
              {/* eslint-disable-next-line @next/next/no-img-element -- the version's own file, as it is */}
              <img
                src={shown.src(picture.path)}
                alt={t("assetViewPage.picture", { name: picture.name })}
                className="checker h-24 w-full rounded-md object-contain"
              />
            </button>
          ))}
        </div>
      ) : null}
      {sounds?.map((sound) => (
        <audio
          key={sound.path}
          controls
          preload="none"
          src={sound.url}
          className="nodrag nopan h-8 w-full"
        />
      ))}
      {waiting ? (
        <div className="nodrag nopan grid gap-2 pt-1">
          {READ_FIRST.test(row.id) ? (
            <Button size="sm" variant="outline" onClick={waiting.onRead}>
              {t("panels.readFirst")}
            </Button>
          ) : (
            <DecideButtons
              onDecide={(approve) => waiting.onDecide(row.id, approve)}
            />
          )}
        </div>
      ) : null}
      <Handle
        id="order"
        type="source"
        position={Position.Right}
        style={{ top: 20, opacity: 0 }}
      />
    </div>
  )
}
