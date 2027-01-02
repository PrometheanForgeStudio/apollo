"use client"

import * as React from "react"
import { usePathname, useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"

import { useShell } from "@workspace/app-shell/shell"
import { APP } from "@workspace/app-shell/app"
import { useNav } from "@workspace/app-shell/nav"
import { under } from "@workspace/app-shell/plugin-nav"
import {
  PluginSlot,
  usePluginMenu,
  usePluginPageTitle,
} from "@workspace/plugin-sdk/host"
import { Separator } from "@workspace/ui/components/separator"
import { SidebarTrigger } from "@workspace/ui/components/sidebar"

/** A plugin's page is titled by the plugin, and an address it draws by its menu entry. */
function Title({ known }: { known: string | null }) {
  const search = useSearchParams()
  const pathname = usePathname()
  const title = usePluginPageTitle(
    search.get("plugin") ?? "",
    search.get("page") ?? ""
  )
  const entry = usePluginMenu().find((e) => e.path && under(e.path, pathname))
  if (pathname.replace(/\/$/, "") === "/p" && title) return title
  return known ?? entry?.title ?? APP.name
}

export function SiteHeader() {
  const pathname = usePathname()
  const { t } = useTranslation("nav")
  const { features } = useShell()
  const { titleKeyForPath } = useNav()
  const titleKey = titleKeyForPath(pathname)
  return (
    <header className="flex h-(--header-height) shrink-0 items-center gap-2 border-b transition-[width,height] ease-linear group-has-data-[collapsible=icon]/sidebar-wrapper:h-(--header-height)">
      <div className="flex w-full items-center gap-1 px-4 lg:gap-2 lg:px-6">
        <SidebarTrigger className="-ml-1" />
        <Separator orientation="vertical" className="mx-2 h-4 data-vertical:self-auto" />
        <h1 className="font-heading text-base font-bold">
          <React.Suspense>
            <Title known={titleKey ? t(titleKey) : null} />
          </React.Suspense>
        </h1>
        <div className="ml-auto flex items-center gap-2">
          <PluginSlot name="header" />
          {features.flatMap((f) => f.header ?? []).map((Control, i) => (
            <Control key={i} />
          ))}
        </div>
      </div>
    </header>
  )
}
