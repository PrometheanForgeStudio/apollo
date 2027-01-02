"use client"

import Link from "next/link"
import { PuzzleIcon } from "lucide-react"
import { usePathname } from "next/navigation"
import { useTranslation } from "react-i18next"

import type { NavItem } from "@workspace/app-shell/nav"
import { useNav } from "@workspace/app-shell/nav"
import { AREAS } from "@workspace/app-shell/features"
import { inAppArea, under } from "@workspace/app-shell/plugin-nav"
import { usePluginMenu } from "@workspace/plugin-sdk/host"
import {
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@workspace/ui/components/sidebar"

export function NavMain({
  items,
  isAdmin,
}: {
  items: NavItem[]
  isAdmin: boolean
}) {
  const pathname = usePathname()
  const { isActive } = useNav()
  const { t } = useTranslation("nav")
  const plugins = usePluginMenu().filter(
    (e) => (isAdmin || !e.adminOnly) && inAppArea(e)
  )
  return [undefined, ...AREAS].map((area) => {
    const inArea = items.filter((item) => item.area === area)
    const added = plugins.filter((e) => e.area === area)
    if (!inArea.length && !added.length) return null
    return (
      <SidebarGroup key={area ?? "top"}>
        {area ? (
          <SidebarGroupLabel>{t(`areas.${area}`)}</SidebarGroupLabel>
        ) : null}
        <SidebarGroupContent className="flex flex-col gap-2">
          <SidebarMenu>
            {inArea.map((item) => {
              const active = isActive(item, pathname)
              return (
                <SidebarMenuItem key={item.url}>
                  <SidebarMenuButton
                    tooltip={t(item.titleKey)}
                    isActive={active}
                    render={<Link href={item.url} />}
                  >
                    <item.icon />
                    <span>{t(item.titleKey)}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              )
            })}
            {added.map((entry) => {
              const Icon = entry.icon ?? PuzzleIcon
              return (
                <SidebarMenuItem key={entry.url}>
                  <SidebarMenuButton
                    tooltip={entry.title}
                    isActive={under(entry.url, pathname)}
                    // Next has nothing to fetch ahead for an address a plugin draws.
                    render={<Link href={entry.url} prefetch={false} />}
                  >
                    <Icon />
                    <span>{entry.title}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              )
            })}
          </SidebarMenu>
        </SidebarGroupContent>
      </SidebarGroup>
    )
  })
}
