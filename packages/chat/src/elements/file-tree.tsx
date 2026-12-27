"use client"

import * as React from "react"
import { ChevronRightIcon, FileIcon, FolderIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@workspace/ui/components/collapsible"
import { cn } from "@workspace/ui/lib/utils"

type Node = { name: string; path: string; children: Node[] }

function tree(paths: string[]): Node[] {
  const root: Node = { name: "", path: "", children: [] }
  for (const path of paths) {
    let at = root
    for (const name of path.split("/").filter(Boolean)) {
      let next = at.children.find((c) => c.name === name)
      if (!next) {
        next = {
          name,
          path: at.path ? `${at.path}/${name}` : name,
          children: [],
        }
        at.children.push(next)
      }
      at = next
    }
    // Kept as given, so picking it gives back the same text.
    at.path = path
  }
  return root.children
}

function Branch({
  node,
  selected,
  onSelect,
}: {
  node: Node
  selected?: string
  onSelect: (path: string) => void
}) {
  if (node.children.length)
    return (
      <Collapsible defaultOpen>
        <CollapsibleTrigger
          render={
            <Button
              variant="ghost"
              size="sm"
              className="w-full justify-start font-normal aria-expanded:bg-transparent aria-expanded:hover:bg-muted dark:aria-expanded:hover:bg-muted/50"
            />
          }
        >
          <ChevronRightIcon className="transition-transform group-data-panel-open/button:rotate-90" />
          <FolderIcon />
          <span className="truncate">{node.name}</span>
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="ml-4 flex flex-col">
            {node.children.map((child) => (
              <Branch
                key={child.name}
                node={child}
                selected={selected}
                onSelect={onSelect}
              />
            ))}
          </div>
        </CollapsibleContent>
      </Collapsible>
    )
  return (
    <Button
      variant="ghost"
      size="sm"
      className={cn(
        "w-full justify-start font-normal",
        node.path === selected && "bg-accent text-accent-foreground"
      )}
      aria-current={node.path === selected ? "true" : undefined}
      onClick={() => onSelect(node.path)}
    >
      <FileIcon />
      <span className="truncate">{node.name}</span>
    </Button>
  )
}

/** Files as folders that open. */
export function FileTree({
  paths,
  selected,
  onSelect,
}: {
  paths: string[]
  selected?: string
  onSelect: (path: string) => void
}) {
  return (
    <div className="flex w-full min-w-0 flex-col text-sm">
      {tree(paths).map((node) => (
        <Branch
          key={node.name}
          node={node}
          selected={selected}
          onSelect={onSelect}
        />
      ))}
    </div>
  )
}
