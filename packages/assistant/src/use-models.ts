"use client"

import * as React from "react"

import { api, type Schemas } from "@workspace/assistant/api"

export type ProviderModels = Schemas["ProviderModels"]
export type ModelRef = Schemas["ModelRef"]

/** Every provider's models, for the model pickers. `reload()` after provider changes. */
export function useModels() {
  const [providers, setProviders] = React.useState<ProviderModels[] | null>(
    null
  )
  const load = React.useCallback(async () => {
    const { data } = await api.GET("/api/ai/models")
    setProviders(data ?? [])
  }, [])
  React.useEffect(() => {
    void load()
  }, [load])
  return { providers, reload: load }
}
