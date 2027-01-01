"use client"

import * as React from "react"
import { api } from "@workspace/app-shell/api"
import type { Schemas } from "@workspace/app-shell/api"

export type Capability = Schemas["Capability"]

export type CapabilityManifest = Schemas["CapabilityManifest"]

type CapabilitiesState = {
  manifest: CapabilityManifest | null
  error: string | null
  refreshing: boolean
  /** Re-run detection on the server (e.g. after installing a runtime). */
  refresh: () => Promise<void>
}

const CapabilitiesContext = React.createContext<CapabilitiesState | null>(null)

/**
 * Loads the host's capability manifest once for the whole app shell.
 * Everything host-specific in the UI is gated on it (docs/design/platform.md).
 */
export function CapabilitiesProvider({
  children,
}: {
  children: React.ReactNode
}) {
  const [manifest, setManifest] = React.useState<CapabilityManifest | null>(
    null
  )
  const [error, setError] = React.useState<string | null>(null)
  const [refreshing, setRefreshing] = React.useState(false)

  React.useEffect(() => {
    let cancelled = false
    void api
      .GET("/api/system/capabilities")
      .then(({ data }) => {
        if (cancelled) return
        setManifest((data as CapabilityManifest) ?? null)
      })
      .catch((err) => {
        if (cancelled) return
        setError(err instanceof Error ? err.message : String(err))
      })
    return () => {
      cancelled = true
    }
  }, [])

  const refresh = React.useCallback(async () => {
    setRefreshing(true)
    setError(null)
    try {
      const { data } = await api.GET("/api/system/capabilities")
      setManifest((data as CapabilityManifest) ?? null)
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setRefreshing(false)
    }
  }, [])

  const value = React.useMemo(
    () => ({ manifest, error, refreshing, refresh }),
    [manifest, error, refreshing, refresh]
  )
  return <CapabilitiesContext.Provider value={value}>{children}</CapabilitiesContext.Provider>
}

export function useCapabilities(): CapabilitiesState {
  const ctx = React.useContext(CapabilitiesContext)
  if (!ctx) throw new Error("useCapabilities must be used inside <CapabilitiesProvider>")
  return ctx
}

/** The capability with this id, or undefined while loading or if the host doesn't report it. */
export function useCapability(id: string): Capability | undefined {
  return useCapabilities().manifest?.capabilities?.find((c) => c.id === id)
}

/**
 * Whether a nav item shows on this host. Items without a capability always show.
 */
export function isAllowed(
  manifest: CapabilityManifest | null,
  capability?: string,
  showWhenUnavailable = false
): boolean {
  if (!capability) return true
  if (showWhenUnavailable) return true
  return manifest?.capabilities?.some((c) => c.id === capability && c.status === "ready") ?? false
}
