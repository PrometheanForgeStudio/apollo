"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { useTranslation } from "react-i18next"

import type { NavItem } from "@/components/nav"
import { isActive } from "@/components/nav"
import { AREAS } from "@/features/types"
import {
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@workspace/ui/components/sidebar"

export function NavMain({ items }: { items: NavItem[] }) {
  const pathname = usePathname()
  const { t } = useTranslation("nav")
  return [undefined, ...AREAS].map((area) => {
    const inArea = items.filter((item) => item.area === area)
    if (!inArea.length) return null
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
          </SidebarMenu>
        </SidebarGroupContent>
      </SidebarGroup>
    )
  })
}
