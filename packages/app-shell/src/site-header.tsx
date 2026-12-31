"use client"

import { usePathname } from "next/navigation"
import { useTranslation } from "react-i18next"

import { useShell } from "@workspace/app-shell/shell"
import { APP } from "@workspace/app-shell/app"
import { useNav } from "@workspace/app-shell/nav"
import { Separator } from "@workspace/ui/components/separator"
import { SidebarTrigger } from "@workspace/ui/components/sidebar"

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
          {titleKey ? t(titleKey) : APP.name}
        </h1>
        <div className="ml-auto flex items-center gap-2">
          {features.flatMap((f) => f.header ?? []).map((Control, i) => (
            <Control key={i} />
          ))}
        </div>
      </div>
    </header>
  )
}
