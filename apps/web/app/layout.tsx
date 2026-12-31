import type { Metadata } from "next"

import "@workspace/ui/globals.css"
import { Shell } from "@/components/shell"
import { I18nProvider } from "@/components/i18n-provider"
import { ThemeProvider } from "@workspace/app-shell/theme-provider"
import { APP } from "@/lib/app"
import { APPEARANCE_SCRIPT, DEFAULT_ATTRIBUTES } from "@workspace/app-shell/lib/appearance"
import { fontVariables } from "@/lib/fonts"
import { Toaster } from "@workspace/ui/components/toast"
import { TooltipProvider } from "@workspace/ui/components/tooltip"
import { cn } from "@workspace/ui/lib/utils"

export const metadata: Metadata = {
  title: { default: APP.name, template: `%s · ${APP.name}` },
  description: APP.description,
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={cn("font-sans antialiased", fontVariables)}
      {...DEFAULT_ATTRIBUTES}
    >
      <head>
        {/* Applies the saved base color, theme, fonts and radius before first paint. */}
        <script dangerouslySetInnerHTML={{ __html: APPEARANCE_SCRIPT }} />
      </head>
      <body>
        <I18nProvider>
          <ThemeProvider>
            <TooltipProvider><Shell>{children}</Shell></TooltipProvider>
            <Toaster />
          </ThemeProvider>
        </I18nProvider>
      </body>
    </html>
  )
}
