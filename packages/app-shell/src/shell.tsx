"use client"

import * as React from "react"

import type { Feature } from "@workspace/app-shell/features"

/** What the app gives the shell: which features are on, and its own mark. */
export type Shell = {
  features: Feature[]
  /** Whether a path belongs to a feature that is off. */
  isDisabledPath: (pathname: string) => boolean
  Logo: React.ComponentType<{ className?: string }>
}

const ShellContext = React.createContext<Shell | null>(null)

export function ShellProvider({
  children,
  ...shell
}: Shell & { children: React.ReactNode }) {
  const { features, isDisabledPath, Logo } = shell
  const value = React.useMemo(
    () => ({ features, isDisabledPath, Logo }),
    [features, isDisabledPath, Logo]
  )
  return <ShellContext value={value}>{children}</ShellContext>
}

export function useShell(): Shell {
  const shell = React.useContext(ShellContext)
  if (!shell) throw new Error("The app shell needs a ShellProvider above it")
  return shell
}
