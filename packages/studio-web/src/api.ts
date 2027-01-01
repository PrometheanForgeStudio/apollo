"use client"

import * as React from "react"

import { errorMessage, getCsrfToken } from "@workspace/api-client"

import { keepFresh, topicsFor } from "@workspace/studio-web/live"

const q = encodeURIComponent
let prefix = "studio"
let projectKey = "studio.project"

/** Called once, before anything is drawn: the app's own name for what this tab keeps. */
export function configureStudio(app: { storagePrefix: string }) {
  prefix = app.storagePrefix
  projectKey = `${prefix}.project`
}

/** A key of this app's in the browser's storage. */
export const storageKey = (name: string) => `${prefix}.${name}`

/** The project this tab works on. Unset, the server uses the one opened last. */
export const currentProject = () =>
  typeof window === "undefined" ? null : sessionStorage.getItem(projectKey)

export function pinProject(name: string | null) {
  if (name) sessionStorage.setItem(projectKey, name)
  else sessionStorage.removeItem(projectKey)
}

/** A studio URL for this tab's project. Images and streams can't send a header. */
export function apiUrl(path: string) {
  const project = currentProject()
  const and = path.includes("?") ? "&" : "?"
  return `/api/studio${path}${project ? `${and}project=${q(project)}` : ""}`
}

/** The server's refusal: its reason, and the HTTP status. */
export class StudioError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message)
  }
}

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
  const res = await fetch(apiUrl(path), {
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
    throw new StudioError(
      errorMessage(data, `${res.status} ${res.statusText}`),
      res.status
    )
  return data as T
}

/**
 * Loads `path`. With `every`, keeps it fresh: again when the server says it changed, or every
 * `every` ms where it can't (see lib/studio/live). `hidden` keeps that up in a hidden tab. A null
 * path loads nothing.
 */
export function useStudio<T>(path: string | null, every = 0, hidden = false) {
  const [state, setState] = React.useState<{
    path: string | null
    data?: T
    error?: string
  }>({ path })
  const [tick, setTick] = React.useState(0)
  React.useEffect(() => {
    if (!path) return
    let cancelled = false
    const load = async () => {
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
    let stop: (() => void) | undefined
    if (every > 0) stop = keepFresh(load, every, topicsFor(path), hidden)
    else void load()
    return () => {
      cancelled = true
      stop?.()
    }
  }, [path, every, hidden, tick])
  const reload = React.useCallback(() => setTick((n) => n + 1), [])
  // What was loaded for another path isn't this one's.
  const current = state.path === path
  return {
    data: current ? state.data : undefined,
    error: current ? state.error : undefined,
    reload,
  }
}

export const fileUrl = (path: string) => apiUrl(`/file?path=${q(path)}`)
export const versionUrl = (asset: string, version: string, path: string) =>
  apiUrl(`/assets/${q(asset)}/versions/${q(version)}/file?path=${q(path)}`)
export const assetHref = (asset: string, extra: Record<string, string> = {}) =>
  `/assets/view/?${new URLSearchParams({ id: asset, ...extra })}`
export const runHref = (run: string) => `/runs/view/?id=${q(run)}`

/** The JSON of one of a version's files, which never changes once written. A null url reads
 * nothing. */
export function useStudioFile<T>(url: string | null) {
  const [read, setRead] = React.useState<{ url: string; data: T }>()
  React.useEffect(() => {
    if (!url) return
    let gone = false
    fetch(url)
      .then((res) => (res.ok ? res.json() : Promise.reject()))
      .then((data: T) => !gone && setRead({ url, data }))
      // The button still opens the file, which says what is wrong with it.
      .catch(() => {})
    return () => {
      gone = true
    }
  }, [url])
  return read?.url === url ? read?.data : undefined
}
