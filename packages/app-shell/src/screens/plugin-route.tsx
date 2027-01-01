"use client"

import * as React from "react"
import { useSearchParams } from "next/navigation"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { PluginPage } from "@workspace/plugin-sdk/host"

function Page() {
  const search = useSearchParams()
  const { user } = useAuth()
  return (
    <PluginPage
      plugin={search.get("plugin") ?? ""}
      page={search.get("page") ?? ""}
      isAdmin={user.is_admin}
    />
  )
}

/** The one route every plugin page shares: a static export cannot have theirs. */
export function PluginRoute() {
  return (
    <React.Suspense>
      <Page />
    </React.Suspense>
  )
}
