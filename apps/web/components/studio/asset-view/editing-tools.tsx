"use client"

import type * as React from "react"

import { AnimationParts } from "@/components/studio/animation-parts"
import { MoveJoints, canMoveJoints } from "@/components/studio/move-joints"
import { NeckCut, canRecut } from "@/components/studio/neck-cut"
import { NewSkin, canSkin } from "@/components/studio/new-skin"
import { canMakeParts } from "@/components/studio/parts/model"
import { PictureBrush, canBrush } from "@/components/studio/picture-brush"
import { SpotFix, canFix } from "@/components/studio/spot-fix"
import type { VersionRecord } from "@/lib/studio/types"

type Tool = {
  /** Keys the tool with the version, so that it starts over on another one. */
  key: (version: string) => string
  fits: (record: VersionRecord) => boolean
  Tool: React.ComponentType<{
    asset: string
    record: VersionRecord
    onStarted: (run: string) => void
  }>
}

/** The ways a version can be changed by hand, in the order they are offered. */
const TOOLS: Tool[] = [
  {
    key: (v) => `brush-${v}`,
    fits: (r) => canBrush(r) && !canRecut(r),
    Tool: PictureBrush,
  },
  { key: (v) => `parts-${v}`, fits: canMakeParts, Tool: AnimationParts },
  {
    key: (v) => `skin-${v}`,
    fits: (r) => canSkin(r) && !canRecut(r),
    Tool: NewSkin,
  },
  { key: (v) => `neck-${v}`, fits: canRecut, Tool: NeckCut },
  { key: (v) => v, fits: (r) => canFix(r) && !canRecut(r), Tool: SpotFix },
  { key: (v) => `joints-${v}`, fits: canMoveJoints, Tool: MoveJoints },
]

export function EditingTools({
  asset,
  version,
  record,
  onStarted,
}: {
  asset: string
  version: string
  record: VersionRecord
  onStarted: (run: string) => void
}) {
  return TOOLS.filter((tool) => tool.fits(record)).map(({ key, Tool }) => (
    <Tool
      key={key(version)}
      asset={asset}
      record={record}
      onStarted={onStarted}
    />
  ))
}
