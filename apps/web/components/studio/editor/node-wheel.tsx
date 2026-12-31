"use client"

import * as React from "react"
import { createPortal } from "react-dom"
import { useTranslation } from "react-i18next"
import {
  AudioLinesIcon,
  BoxIcon,
  ChevronRightIcon,
  FolderIcon,
  Gamepad2Icon,
  ImageIcon,
  PackageCheckIcon,
  PuzzleIcon,
  SearchIcon,
  SparklesIcon,
  StarIcon,
  WrenchIcon,
} from "lucide-react"

import { cn } from "@workspace/ui/lib/utils"

import { remember, useShortcuts } from "@/lib/studio/node-shortcuts"
import { allNodes, type Graph, type NodeKinds } from "@/lib/studio/workflow"

/** The inner ring, and the first words of the node types behind each slice. */
const FAMILIES = [
  // Marked and lately added nodes; there once there are any.
  { name: "favourites", icon: StarIcon, words: [] as string[] },
  { name: "image", icon: ImageIcon, words: ["image"] },
  { name: "game", icon: Gamepad2Icon, words: ["sprite", "tile", "mask"] },
  { name: "mesh", icon: BoxIcon, words: ["mesh", "rig"] },
  { name: "ai", icon: SparklesIcon, words: ["diffusion", "comfy", "agent"] },
  { name: "audio", icon: AudioLinesIcon, words: ["audio"] },
  { name: "basic", icon: WrenchIcon, words: ["basic", "text", "utility"] },
  { name: "files", icon: FolderIcon, words: ["file", "market"] },
  {
    name: "output",
    icon: PackageCheckIcon,
    words: ["check", "export", "engine", "godot", "preview", "version"],
  },
  // Subgraphs, node packs and whatever else there is.
  { name: "more", icon: PuzzleIcon, words: [] as string[] },
] as const

const PAGE = 12
const SIZE = 520
const MID = SIZE / 2
const HUB = 38
const INNER = 132
const OUTER = 254

const at = (radius: number, degrees: number) => {
  const a = (degrees * Math.PI) / 180
  return [MID + radius * Math.sin(a), MID - radius * Math.cos(a)] as const
}

/** Slice `index` of `count` of a ring, the first one at the top. */
function sector(index: number, count: number, from: number, to: number) {
  // A whole circle cannot be drawn as one arc.
  const step = 360 / Math.max(count, 2)
  const a = index * step - step / 2
  const b = a + step
  const large = step > 180 ? 1 : 0
  const [x1, y1] = at(to, a)
  const [x2, y2] = at(to, b)
  const [x3, y3] = at(from, b)
  const [x4, y4] = at(from, a)
  return {
    d: `M${x1} ${y1}A${to} ${to} 0 ${large} 1 ${x2} ${y2}L${x3} ${y3}A${from} ${from} 0 ${large} 0 ${x4} ${y4}Z`,
    middle: at((from + to) / 2, index * step),
  }
}

function Slice({
  shape,
  label,
  active,
  disabled,
  onPick,
  onHover,
  children,
}: {
  shape: ReturnType<typeof sector>
  label: string
  active?: boolean
  disabled?: boolean
  onPick: () => void
  onHover?: () => void
  children: React.ReactNode
}) {
  const [x, y] = shape.middle
  return (
    <g
      role="menuitem"
      tabIndex={disabled ? -1 : 0}
      aria-label={label}
      aria-disabled={disabled}
      aria-expanded={active}
      className={cn(
        "group outline-none",
        disabled ? "opacity-40" : "cursor-pointer"
      )}
      onClick={disabled ? undefined : onPick}
      onPointerEnter={onHover}
      onKeyDown={(e) => {
        if (disabled || (e.key !== "Enter" && e.key !== " ")) return
        e.preventDefault()
        onPick()
      }}
    >
      <title>{label}</title>
      <path
        d={shape.d}
        className={cn(
          "pointer-events-auto stroke-border group-focus-visible:stroke-ring group-focus-visible:stroke-2",
          active ? "fill-accent" : "fill-card",
          !disabled && "group-hover:fill-accent"
        )}
      />
      <foreignObject
        x={x - 44}
        y={y - 30}
        width={88}
        height={60}
        className="pointer-events-none"
      >
        <span className="flex h-full flex-col items-center justify-center gap-0.5 text-center text-[11px] leading-tight">
          {children}
        </span>
      </foreignObject>
    </g>
  )
}

/** Every node to add, around the pointer: a family, then one of its nodes. */
export function NodeWheel({
  at: point,
  graph,
  kinds,
  onPick,
  onSearch,
  onClose,
}: {
  /** Where on the screen it opens. */
  at: { x: number; y: number }
  graph: Graph
  kinds: NodeKinds
  onPick: (type: string) => void
  onSearch: () => void
  onClose: () => void
}) {
  const { t } = useTranslation("studio")
  const [open, setOpen] = React.useState<string>()
  const [page, setPage] = React.useState(0)
  const hover = React.useRef<number>(undefined)
  const root = React.useRef<HTMLDivElement>(null)

  React.useEffect(() => {
    const before = document.activeElement
    root.current?.focus()
    return () => {
      window.clearTimeout(hover.current)
      if (before instanceof HTMLElement) before.focus()
    }
  }, [])

  const { favourites, recent } = useShortcuts()
  const known = FAMILIES.flatMap((f) => f.words as readonly string[])
  const families = FAMILIES.map((family) => ({
    ...family,
    types:
      family.name === "favourites"
        ? [...new Set([...favourites, ...recent])].filter((type) => kinds[type])
        : Object.keys(kinds).filter((type) => {
            const word = type.split(".")[0]!
            return family.name === "more"
              ? !known.includes(word)
              : (family.words as readonly string[]).includes(word)
          }),
  })).filter((family) => family.types.length)
  const chosen = families.find((f) => f.name === open)
  const pages = Math.ceil((chosen?.types.length ?? 0) / (PAGE - 1))
  const paged = !!chosen && chosen.types.length > PAGE
  const shown = paged
    ? chosen.types.slice(page * (PAGE - 1), (page + 1) * (PAGE - 1))
    : (chosen?.types ?? [])
  // A page keeps its twelve places, so that a slice does not move under the pointer.
  const places = paged ? PAGE : shown.length
  const there = (type: string) =>
    !!kinds[type]!.only &&
    allNodes(graph).some((n) => kinds[n.type]?.only === kinds[type]!.only)
  const show = (name: string) => {
    window.clearTimeout(hover.current)
    if (name === open) return
    setOpen(name)
    setPage(0)
  }

  // As big as the window allows, and wholly inside it.
  const size = Math.min(SIZE, window.innerWidth - 16, window.innerHeight - 16)
  const place = (wanted: number, room: number) =>
    Math.max(8, Math.min(wanted - size / 2, room - size - 8))

  return createPortal(
    <div
      className="fixed inset-0 z-50"
      onPointerDown={(e) => e.target === e.currentTarget && onClose()}
      onContextMenu={(e) => {
        e.preventDefault()
        onClose()
      }}
    >
      <div
        ref={root}
        role="menu"
        aria-label={t("workflows.addNode")}
        tabIndex={-1}
        className="pointer-events-none absolute animate-in outline-none zoom-in-95 fade-in"
        style={{
          left: place(point.x, window.innerWidth),
          top: place(point.y, window.innerHeight),
          width: size,
          height: size,
        }}
        onKeyDown={(e) => {
          if (e.key !== "Escape") return
          e.stopPropagation()
          onClose()
        }}
      >
        <svg
          viewBox={`0 0 ${SIZE} ${SIZE}`}
          className="size-full text-foreground drop-shadow-lg"
        >
          {families.map((family, i) => {
            const label = t(`workflows.families.${family.name}`)
            const Icon = family.icon
            return (
              <Slice
                key={family.name}
                shape={sector(i, families.length, HUB + 4, INNER)}
                label={label}
                active={open === family.name}
                onPick={() => show(family.name)}
                // A short wait, so that passing over a slice does not open it.
                onHover={() => {
                  window.clearTimeout(hover.current)
                  hover.current = window.setTimeout(
                    () => show(family.name),
                    150
                  )
                }}
              >
                <Icon className="size-5" />
                <span className="line-clamp-2">{label}</span>
              </Slice>
            )
          })}
          {shown.map((type, i) => (
            <Slice
              key={type}
              shape={sector(i, places, INNER + 6, OUTER)}
              label={`${kinds[type]!.title} (${type})`}
              disabled={there(type)}
              onPick={() => {
                remember(type)
                onPick(type)
              }}
            >
              <span className="line-clamp-3">{kinds[type]!.title}</span>
            </Slice>
          ))}
          {paged ? (
            <Slice
              shape={sector(PAGE - 1, PAGE, INNER + 6, OUTER)}
              label={t("workflows.moreNodes")}
              onPick={() => setPage((p) => (p + 1) % pages)}
            >
              <ChevronRightIcon className="size-5" />
              <span className="tabular-nums">
                {page + 1}/{pages}
              </span>
            </Slice>
          ) : null}
          <g
            role="menuitem"
            tabIndex={0}
            aria-label={t("workflows.searchNodes")}
            className="group pointer-events-auto cursor-pointer outline-none"
            onClick={onSearch}
            onKeyDown={(e) => {
              if (e.key !== "Enter" && e.key !== " ") return
              e.preventDefault()
              onSearch()
            }}
          >
            <title>{t("workflows.searchNodes")}</title>
            <circle
              cx={MID}
              cy={MID}
              r={HUB}
              className="fill-primary group-hover:opacity-90 group-focus-visible:stroke-ring group-focus-visible:stroke-2"
            />
            <SearchIcon
              x={MID - 12}
              y={MID - 12}
              width={24}
              height={24}
              className="pointer-events-none text-primary-foreground"
            />
          </g>
        </svg>
      </div>
    </div>,
    document.body
  )
}
