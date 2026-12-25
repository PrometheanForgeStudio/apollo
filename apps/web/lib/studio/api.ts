"use client"

import * as React from "react"

import { errorMessage, getCsrfToken } from "@workspace/api-client"

/** Calls /api/studio. Throws the server's reason. */
export async function studio<T>(
  path: string,
  init: { method?: string; body?: unknown; file?: Blob } = {}
): Promise<T> {
  const method = init.method ?? "GET"
  const headers: Record<string, string> = {}
  const csrf = getCsrfToken()
  if (csrf && method !== "GET") headers["X-CSRF-Token"] = csrf
  if (init.body !== undefined) headers["Content-Type"] = "application/json"
  const res = await fetch(`/api/studio${path}`, {
    method,
    headers,
    body:
      init.file ??
      (init.body === undefined ? undefined : JSON.stringify(init.body)),
  })
  if (res.status === 401) window.location.assign("/login/")
  if (res.status === 204) return undefined as T
  const data: unknown = await res.json().catch(() => null)
  if (!res.ok)
    throw new Error(errorMessage(data, `${res.status} ${res.statusText}`))
  return data as T
}

/** Loads `path`, again every `every` ms while the tab is visible. A null path loads nothing. */
export function useStudio<T>(path: string | null, every = 0) {
  const [state, setState] = React.useState<{
    path: string | null
    data?: T
    error?: string
  }>({ path })
  const [tick, setTick] = React.useState(0)
  React.useEffect(() => {
    if (!path) return
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined
    const load = async () => {
      if (document.visibilityState === "visible" || every === 0) {
        try {
          const data = await studio<T>(path)
          if (!cancelled) setState({ path, data })
        } catch (e) {
          if (!cancelled)
            setState((s) => ({
              path,
              data: s.path === path ? s.data : undefined,
              error: (e as Error).message,
            }))
        }
      }
      if (!cancelled && every > 0) timer = setTimeout(load, every)
    }
    void load()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [path, every, tick])
  const reload = React.useCallback(() => setTick((n) => n + 1), [])
  // What was loaded for another path isn't this one's.
  const current = state.path === path
  return {
    data: current ? state.data : undefined,
    error: current ? state.error : undefined,
    reload,
  }
}

const q = encodeURIComponent

export const fileUrl = (path: string) => `/api/studio/file?path=${q(path)}`
export const versionUrl = (asset: string, version: string, path: string) =>
  `/api/studio/assets/${q(asset)}/versions/${q(version)}/file?path=${q(path)}`
export const assetHref = (asset: string, extra: Record<string, string> = {}) =>
  `/assets/view/?${new URLSearchParams({ id: asset, ...extra })}`
export const runHref = (run: string) => `/runs/view/?id=${q(run)}`
