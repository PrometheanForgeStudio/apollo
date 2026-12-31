"use client"

import * as React from "react"
import { PlusIcon, StarIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"

import { Muted } from "@/components/studio/common"
import {
  remember,
  toggleFavourite,
  useShortcuts,
} from "@/lib/studio/node-shortcuts"
import { allNodes, type Graph, type NodeKinds } from "@/lib/studio/workflow"

/** Every node type, found by typing part of its name, grouped by the first word of its type. */
export function NodePicker({
  graph,
  kinds,
  onPick,
  onClose,
}: {
  graph: Graph
  kinds: NodeKinds
  onPick: (type: string) => void
  /** Given, the picker is open without a button of its own until this is called. */
  onClose?: () => void
}) {
  const { t } = useTranslation("studio")
  const [open, setOpen] = React.useState(false)
  const [search, setSearch] = React.useState("")
  const wanted = search.trim().toLowerCase()
  const { favourites, recent } = useShortcuts()
  const groups = new Map<string, string[]>()
  // Above the groups, while nothing is being looked for.
  if (!wanted)
    for (const [name, types] of [
      [t("workflows.favourites"), favourites],
      [t("workflows.recent"), recent.filter((x) => !favourites.includes(x))],
    ] as const) {
      const known = types.filter((type) => kinds[type])
      if (known.length) groups.set(name, known)
    }
  for (const [type, kind] of Object.entries(kinds)) {
    if (!`${type} ${kind.title}`.toLowerCase().includes(wanted)) continue
    const group = type.split(".")[0]!
    groups.set(group, [...(groups.get(group) ?? []), type])
  }
  const there = (type: string) =>
    !!kinds[type]!.only &&
    allNodes(graph).some((n) => kinds[n.type]?.only === kinds[type]!.only)

  function pick(type: string) {
    setOpen(false)
    remember(type)
    onPick(type)
  }

  return (
    <Dialog
      open={onClose ? true : open}
      onOpenChange={(next) => {
        if (!next) onClose?.()
        setOpen(next)
        setSearch("")
      }}
    >
      {onClose ? null : (
        <DialogTrigger render={<Button size="sm" variant="outline" />}>
          <PlusIcon data-icon="inline-start" /> {t("workflows.addNode")}
        </DialogTrigger>
      )}
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("workflows.addNode")}</DialogTitle>
        </DialogHeader>
        <Input
          autoFocus
          aria-label={t("workflows.searchNodes")}
          placeholder={t("workflows.searchNodes")}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          // Enter adds the first one that can be added.
          onKeyDown={(e) => {
            const first = [...groups.values()].flat().find((x) => !there(x))
            if (e.key === "Enter" && first) pick(first)
          }}
        />
        <div className="grid max-h-[55vh] content-start gap-3 overflow-y-auto">
          {!groups.size ? <Muted>{t("workflows.noNodes")}</Muted> : null}
          {[...groups].map(([group, types]) => (
            <div key={group} role="group" aria-label={group} className="grid">
              <span className="px-2 font-mono text-xs text-muted-foreground">
                {group}
              </span>
              {types.map((type) => (
                <div key={type} className="flex items-center gap-1">
                  <Button
                    variant="ghost"
                    className="h-auto flex-1 justify-between gap-3 py-1.5 whitespace-normal"
                    disabled={there(type)}
                    onClick={() => pick(type)}
                  >
                    <span className="text-left">{kinds[type]!.title}</span>
                    <span className="font-mono text-xs text-muted-foreground">
                      {type}
                    </span>
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon-xs"
                    aria-label={t("workflows.favourite", {
                      name: kinds[type]!.title,
                    })}
                    aria-pressed={favourites.includes(type)}
                    onClick={() => toggleFavourite(type)}
                  >
                    <StarIcon
                      className={
                        favourites.includes(type) ? "fill-current" : ""
                      }
                    />
                  </Button>
                </div>
              ))}
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  )
}
