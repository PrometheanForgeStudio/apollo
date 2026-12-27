import { AppearanceProvider } from "@/components/settings/appearance-provider"
import { AppSidebar } from "@/components/app-sidebar"
import { AuthProvider } from "@/components/auth-provider"
import { CapabilitiesProvider } from "@/components/capabilities-provider"
import { FeatureGate } from "@/components/feature-gate"
import { OnboardingRedirect } from "@/components/onboarding/onboarding-redirect"
import { SiteHeader } from "@/components/site-header"
import { DropModel } from "@/components/studio/drop-model"
import { PageLink } from "@/components/studio/page-link"
import { FEATURES } from "@/features"
import { SidebarInset, SidebarProvider } from "@workspace/ui/components/sidebar"

// App shell from the shadcn dashboard-01 block. Every signed-in page lives under this
// layout; /setup and /login are in app/(auth).
export default function AppLayout({ children }: { children: React.ReactNode }) {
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
                <PageLink />
                <DropModel />
                <FeatureGate>{children}</FeatureGate>
              </div>
            </SidebarInset>
            {FEATURES.flatMap((f) => f.panels ?? []).map((Panel, i) => (
              <Panel key={i} />
            ))}
          </SidebarProvider>
        </CapabilitiesProvider>
      </AppearanceProvider>
    </AuthProvider>
  )
}
