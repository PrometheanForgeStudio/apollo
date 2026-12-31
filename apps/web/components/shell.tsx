"use client"

import { ShellProvider } from "@workspace/app-shell/shell"

import { Logo } from "@/components/logo"
import { FEATURES, isDisabledPath } from "@/features"

/** Hands the shell what is this app's own. */
export function Shell({ children }: { children: React.ReactNode }) {
  return (
    <ShellProvider features={FEATURES} isDisabledPath={isDisabledPath} Logo={Logo}>
      {children}
    </ShellProvider>
  )
}
