import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { AppSidebar } from "@/components/app-sidebar";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { Suspense } from "react";
import "./globals.css";

const sans = Geist({ variable: "--font-sans", subsets: ["latin"] });
const mono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Apollo Studio",
  description: "A local-first studio for game assets: plan, run, validate, version and package them across the tools your machine can run",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" data-radius="default" data-font="geist" data-font-heading="inherit" className={`dark ${sans.variable} ${mono.variable} h-full antialiased`}>
      <body className="min-h-full">
        <TooltipProvider>
          <SidebarProvider>
            {/* Every page reads the URL and live data, so all of it renders on request. */}
            <Suspense>
              <AppSidebar />
            </Suspense>
            <SidebarInset className="min-w-0">
              <Suspense>{children}</Suspense>
            </SidebarInset>
          </SidebarProvider>
          <Toaster theme="dark" richColors position="bottom-right" />
        </TooltipProvider>
      </body>
    </html>
  );
}
