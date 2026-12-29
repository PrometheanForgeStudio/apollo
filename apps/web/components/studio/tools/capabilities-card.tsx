"use client"

import { useTranslation } from "react-i18next"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import type { Provider } from "@/lib/studio/types"

/** Which engines can do each thing. */
export function CapabilitiesCard({ providers }: { providers: Provider[] }) {
  const { t } = useTranslation("studio")
  const capabilities = new Map<string, Provider[]>()
  for (const p of providers)
    for (const c of p.capabilities)
      capabilities.set(c.id, [...(capabilities.get(c.id) ?? []), p])

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("toolsPage.capabilities")}</CardTitle>
        <CardDescription>{t("toolsPage.capabilitiesHint")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2 text-xs">
        {[...capabilities].map(([capability, ps]) => (
          <div key={capability}>
            <div className="font-mono">{capability}</div>
            <div className="text-muted-foreground">
              {ps
                .map(
                  (p) =>
                    `${p.name}${["suitable", "reduced"].includes(p.assessment.level) ? "" : ` (${p.assessment.level})`}`
                )
                .join(" · ")}
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}
