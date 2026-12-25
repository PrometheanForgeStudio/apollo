import type { ParseKeys } from "i18next"
import { LayoutDashboardIcon, Settings2Icon, CircleHelpIcon } from "lucide-react"

import { FEATURES } from "@/features"
import type { NavItem } from "@/features/types"
import { APP } from "@/lib/app"

export type { NavItem }

export const navMain: NavItem[] = [
  { titleKey: "dashboard", url: "/", icon: LayoutDashboardIcon },
  ...FEATURES.flatMap((f) => f.nav ?? []),
]

function matches(item: NavItem, pathname: string): boolean {
  if (item.url === "/") return pathname === "/"
  return pathname.startsWith(item.url.replace(/\/$/, ""))
}

function best(pathname: string): NavItem | undefined {
  return [...navMain, ...navSecondary]
    .filter((item) => !item.external && matches(item, pathname))
    .sort((x, y) => y.url.length - x.url.length)[0]
}

export function isActive(item: NavItem, pathname: string): boolean {
  return best(pathname) === item
}

export const navSecondary: NavItem[] = [
  { titleKey: "settings", url: "/settings/", icon: Settings2Icon },
  {
    titleKey: "help",
    url: `${APP.repoUrl}#readme`,
    icon: CircleHelpIcon,
    external: true,
  },
]

export function titleKeyForPath(pathname: string): ParseKeys<"nav"> | null {
  return best(pathname)?.titleKey ?? null
}
