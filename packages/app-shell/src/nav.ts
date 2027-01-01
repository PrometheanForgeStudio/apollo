"use client"

import * as React from "react"
import type { ParseKeys } from "i18next"
import { LayoutDashboardIcon, Settings2Icon, CircleHelpIcon } from "lucide-react"

import type { NavItem } from "@workspace/app-shell/features"
import { APP } from "@workspace/app-shell/app"
import { useShell } from "@workspace/app-shell/shell"

export type { NavItem }

export const navSecondary: NavItem[] = [
  { titleKey: "settings", url: "/settings/", icon: Settings2Icon },
  {
    titleKey: "help",
    url: `${APP.repoUrl}#readme`,
    icon: CircleHelpIcon,
    external: true,
  },
]

function matches(item: NavItem, pathname: string): boolean {
  if (item.url === "/") return pathname === "/"
  return pathname.startsWith(item.url.replace(/\/$/, ""))
}

/** The sidebar's items, with what each feature that is on adds, and which one a path is under. */
export function useNav() {
  const { features } = useShell()
  return React.useMemo(() => {
    const navMain: NavItem[] = [
      { titleKey: "dashboard", url: "/", icon: LayoutDashboardIcon },
      ...features.flatMap((f) => f.nav ?? []),
    ]
    const best = (pathname: string) =>
      [...navMain, ...navSecondary]
        .filter((item) => !item.external && matches(item, pathname))
        .sort((x, y) => y.url.length - x.url.length)[0]
    return {
      navMain,
      isActive: (item: NavItem, pathname: string) => best(pathname) === item,
      titleKeyForPath: (pathname: string): ParseKeys<"nav"> | null =>
        best(pathname)?.titleKey ?? null,
    }
  }, [features])
}
