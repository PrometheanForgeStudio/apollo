"use client"

import * as React from "react"
import { usePathname, useRouter } from "next/navigation"

import { api } from "@workspace/app-shell/api"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { APP } from "@workspace/app-shell/app"

/** Sends an admin from the dashboard to the guide until someone has finished it. */
export function OnboardingRedirect() {
  const pathname = usePathname()
  const router = useRouter()
  const { user } = useAuth()
  const check =
    APP.features.includes("onboarding") && user.is_admin && pathname === "/"

  React.useEffect(() => {
    if (!check) return
    let cancelled = false
    void api.GET("/api/onboarding").then(({ data }) => {
      if (!cancelled && data && !data.completed) router.replace("/onboarding/")
    })
    return () => {
      cancelled = true
    }
  }, [check, router])

  return null
}
