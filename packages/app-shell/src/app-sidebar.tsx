"use client"

import * as React from "react"
import Link from "next/link"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { useShell } from "@workspace/app-shell/shell"
import { APP } from "@workspace/app-shell/app"
import { navSecondary, useNav } from "@workspace/app-shell/nav"
import { NavMain } from "@workspace/app-shell/nav-main"
import { NavSecondary } from "@workspace/app-shell/nav-secondary"
import { PluginNav } from "@workspace/app-shell/plugin-nav"
import { NavUser } from "@workspace/app-shell/nav-user"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuButton,
} from "@workspace/ui/components/sidebar"

export function AppSidebar({ ...props }: React.ComponentProps<typeof Sidebar>) {
  const { user } = useAuth()
  const { Logo } = useShell()
  const { navMain } = useNav()
  return (
    <Sidebar collapsible="offcanvas" {...props}>
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              className="data-[slot=sidebar-menu-button]:p-1.5!"
              render={<Link href="/" />}
            >
              <Logo className="size-6!" />
              <span className="font-(family-name:--font-libre-baskerville) text-base font-bold">
                {APP.name}
              </span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        <NavMain
          items={navMain.filter((item) => !item.adminOnly || user.is_admin)}
          isAdmin={user.is_admin}
        />
        <PluginNav isAdmin={user.is_admin} />
        <NavSecondary items={navSecondary} className="mt-auto" />
      </SidebarContent>
      <SidebarFooter>
        <NavUser />
      </SidebarFooter>
    </Sidebar>
  )
}
