"use client";

import { Blocks, Bot, Boxes, Cpu, FolderTree, Inbox, LayoutDashboard, ListChecks, Package, Plug, Plus, Wrench } from "lucide-react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar";
import { Notifier } from "@/components/notifier";
import { usePoll } from "@/hooks/use-poll";
import type { Job } from "@/lib/types";
import { ProjectSelector } from "@/components/project-selector";

const STUDIO = [
  { href: "/", label: "Studio", icon: LayoutDashboard },
  { href: "/assets", label: "Assets", icon: Package },
  { href: "/assets/new", label: "New asset", icon: Plus },
];
const WORK = [
  { href: "/jobs", label: "Jobs", icon: ListChecks },
  { href: "/agents", label: "Agents", icon: Bot },
  { href: "/approvals", label: "Approvals", icon: Inbox },
];
const SETUP = [
  { href: "/setup", label: "Setup", icon: Wrench },
  { href: "/providers", label: "Providers", icon: Cpu },
  { href: "/connected", label: "Connected apps", icon: Plug },
];
const ADVANCED = [
  { href: "/tools", label: "All commands", icon: Wrench },
  { href: "/library", label: "Files", icon: FolderTree },
  { href: "/models", label: "Kiln Studio models", icon: Boxes },
];

export function AppSidebar() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const project = searchParams.get("project") ?? undefined;
  const proj = project ? `&project=${project}` : "";
  const { data: jobs } = usePoll<Job[]>(`/api/jobs?limit=30${proj}`, 4000);
  const { data: pending } = usePoll<{ pending: unknown[] }>(`/api/approvals${proj ? `?project=${project}` : ""}`, 8000);
  const running = jobs?.filter((j) => j.status === "running") ?? [];
  const queued = jobs?.filter((j) => j.status === "queued").length ?? 0;
  const runningTools = running.filter((j) => j.kind === "tool").length;
  const runningAgents = running.filter((j) => j.kind === "agent").length;
  const pendingApprovals = pending?.pending?.length ?? 0;
  const badge = (href: string) =>
    href === "/jobs" ? runningTools : href === "/agents" ? runningAgents : href === "/approvals" ? pendingApprovals : 0;
  const active = (href: string) =>
    href === "/" ? pathname === "/" : href === "/assets" ? pathname.startsWith("/assets") && !pathname.startsWith("/assets/new") : pathname.startsWith(href);

  const group = (label: string, items: typeof STUDIO) => (
    <SidebarGroup>
      <SidebarGroupLabel>{label}</SidebarGroupLabel>
      <SidebarGroupContent>
        <SidebarMenu>
          {items.map((item) => (
            <SidebarMenuItem key={item.href}>
              <SidebarMenuButton
                render={<Link href={item.href} {...(project ? { search: `project=${project}` } : {})} />}
                isActive={active(item.href)}
                tooltip={item.label}
              >
                <item.icon />
                <span>{item.label}</span>
              </SidebarMenuButton>
              {badge(item.href) > 0 && <SidebarMenuBadge className="text-primary">{badge(item.href)}</SidebarMenuBadge>}
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  );

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <Link href="/" {...(project ? { search: `project=${project}` } : {})}>
          <div className="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary font-semibold text-primary-foreground"><Blocks className="size-4" /></div>
          <div className="grid leading-tight group-data-[collapsible=icon]:hidden">
            <span className="text-sm font-semibold">Apollo Studio</span>
            <span className="text-xs text-muted-foreground">{project ?? "default"}</span>
          </div>
        </Link>
        <div className="w-full px-1 py-2 border-b border-border">
          <ProjectSelector />
        </div>
      </SidebarHeader>
      <SidebarContent>
        {group("Studio", STUDIO)}
        {group("Work", WORK)}
        {group("Setup", SETUP)}
        {group("Advanced", ADVANCED)}
      </SidebarContent>
      <SidebarFooter className="flex-row items-center px-3 pb-3 text-[11px] text-muted-foreground group-data-[collapsible=icon]:hidden">
        <span className="flex-1">
          {running.length ? `${running.length} running` : "Nothing running"}
          {queued ? `, ${queued} waiting` : ""}
        </span>
        <Notifier />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}
