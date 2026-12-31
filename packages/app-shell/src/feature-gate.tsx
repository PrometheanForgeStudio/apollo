"use client"

import * as React from "react"
import { usePathname, useRouter } from "next/navigation"

import { useShell } from "@workspace/app-shell/shell"

/** The static export still has the pages of features that are off: send those home. */
export function FeatureGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  const router = useRouter()
  const { isDisabledPath } = useShell()
  const disabled = isDisabledPath(pathname)
  React.useEffect(() => {
    if (disabled) router.replace("/")
  }, [disabled, router])
  return disabled ? null : children
}
