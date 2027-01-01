"use client"

import { AppearanceProvider } from "@workspace/app-shell/settings/appearance-provider"
import { AppSidebar } from "@workspace/app-shell/app-sidebar"
import { AuthProvider } from "@workspace/app-shell/auth-provider"
import { CapabilitiesProvider } from "@workspace/app-shell/capabilities-provider"
import { FeatureGate } from "@workspace/app-shell/feature-gate"
import { OnboardingRedirect } from "@workspace/app-shell/onboarding/onboarding-redirect"
import { SiteHeader } from "@workspace/app-shell/site-header"
import { useShell } from "@workspace/app-shell/shell"
import { SidebarInset, SidebarProvider } from "@workspace/ui/components/sidebar"

// App shell from the shadcn dashboard-01 block. Every signed-in page lives under this
// layout; /setup and /login have the auth layout.
export function AppLayout({ children }: { children: React.ReactNode }) {
  const { features } = useShell()
  return (
    <AuthProvider>
      <AppearanceProvider>
        <CapabilitiesProvider>
          <SidebarProvider
            style={
              {
                "--sidebar-width": "calc(var(--spacing) * 72)",
                "--header-height": "calc(var(--spacing) * 12)",
              } as React.CSSProperties
            }
          >
            <AppSidebar variant="inset" />
            <SidebarInset className="min-w-0">
              <SiteHeader />
              <div className="@container/main flex flex-1 flex-col gap-4 p-4 md:gap-6 md:p-6">
                <OnboardingRedirect />
                {features.flatMap((f) => f.overlays ?? []).map((Overlay, i) => (
                  <Overlay key={i} />
                ))}
                <FeatureGate>{children}</FeatureGate>
              </div>
            </SidebarInset>
            {features.flatMap((f) => f.panels ?? []).map((Panel, i) => (
              <Panel key={i} />
            ))}
          </SidebarProvider>
        </CapabilitiesProvider>
      </AppearanceProvider>
    </AuthProvider>
  )
}
