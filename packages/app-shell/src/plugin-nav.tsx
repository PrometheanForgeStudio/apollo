"use client"

import * as React from "react"
import Link from "next/link"
import { usePathname, useSearchParams } from "next/navigation"
import { PuzzleIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AREAS } from "@workspace/app-shell/features"
import { usePluginMenu } from "@workspace/plugin-sdk/host"
import {
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@workspace/ui/components/sidebar"

/** Whether an entry joins one of the app's groups instead of the plugins' own. */
export const inAppArea = (entry: { path?: string; area?: string }) =>
  !!entry.path && (AREAS as readonly string[]).includes(entry.area ?? "")

/** Whether `pathname` is the address or one below it. */
export const under = (address: string, pathname: string) => {
  const at = pathname.replace(/\/?$/, "/")
  return address === "/" ? at === "/" : at.startsWith(address)
}

function Entries({ isAdmin }: { isAdmin: boolean }) {
  const { t } = useTranslation("settings")
  const pathname = usePathname()
  const search = useSearchParams()
  const entries = usePluginMenu().filter(
    (e) => (isAdmin || !e.adminOnly) && !inAppArea(e)
  )
  if (!entries.length) return null
  const onPluginPage = pathname.replace(/\/$/, "") === "/p"
  return (
    <SidebarGroup>
      <SidebarGroupLabel>{t("sections.plugins")}</SidebarGroupLabel>
      <SidebarGroupContent>
        <SidebarMenu>
          {entries.map((entry) => {
            const Icon = entry.icon ?? PuzzleIcon
            return (
              <SidebarMenuItem key={entry.url}>
                <SidebarMenuButton
                  tooltip={entry.title}
                  isActive={
                    entry.path
                      ? pathname.replace(/\/?$/, "/") === entry.path
                      : onPluginPage &&
                        search.get("plugin") === entry.plugin &&
                        search.get("page") === entry.page
                  }
                  // Next has nothing to fetch ahead for an address a plugin draws.
                  render={
                    <Link
                      href={entry.url}
                      prefetch={entry.path ? false : undefined}
                    />
                  }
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
}

/** The sidebar's entries for plugin pages. */
export function PluginNav({ isAdmin }: { isAdmin: boolean }) {
  // A static page has no query until the browser runs it.
  return (
    <React.Suspense>
      <Entries isAdmin={isAdmin} />
    </React.Suspense>
  )
}
