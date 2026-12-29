"use client"

import type * as React from "react"

import { SoundResult, soundsOf } from "@/components/studio/sound-result"
import { SpriteResult, spritesOf } from "@/components/studio/sprite-result"
import type { VersionRecord } from "@/lib/studio/types"

/** What a version without a model can show, by what it made. The first that fits wins. */
const RESULTS = [
  { madeIn: spritesOf, View: SpriteResult, fresh: false },
  // A sound's player starts over on another version.
  { madeIn: soundsOf, View: SoundResult, fresh: true },
]

export function OtherResult({
  asset,
  record,
  version,
  fallback,
}: {
  asset: string
  record: VersionRecord | undefined
  /** Given, a player that must start over is keyed by it. */
  version?: string
  fallback: React.ReactNode
}) {
  const result = record && RESULTS.find((r) => r.madeIn(record).length)
  if (!record || !result) return fallback
  const { View, fresh } = result
  return (
    <View key={fresh ? version : undefined} asset={asset} record={record} />
  )
}
