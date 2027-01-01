"use client"

import { configureStudio } from "@workspace/studio-web/api"
import { ShellProvider } from "@workspace/app-shell/shell"

import { Logo } from "@/components/logo"
import { FEATURES, isDisabledPath } from "@/features"
import "@/lib/plugin-modules"

// The keys this browser already has its project under.
configureStudio({ storagePrefix: "apollo" })

/** Hands the shell what is this app's own. */
export function Shell({ children }: { children: React.ReactNode }) {
  return (
    <ShellProvider features={FEATURES} isDisabledPath={isDisabledPath} Logo={Logo}>
      {children}
    </ShellProvider>
  )
}
