"use client"

import * as React from "react"

import type { ModelRef } from "@workspace/assistant/use-models"

const KEY = "assistant-model"
const listeners = new Set<() => void>()

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

export function saveLastModel(model: ModelRef) {
  localStorage.setItem(KEY, JSON.stringify(model))
  listeners.forEach((listener) => listener())
}

/** The model picked last in this browser. */
export function useLastModel(): ModelRef | null {
  const saved = React.useSyncExternalStore(
    subscribe,
    () => localStorage.getItem(KEY),
    () => null
  )
  return React.useMemo(
    () => (saved ? (JSON.parse(saved) as ModelRef) : null),
    [saved]
  )
}
