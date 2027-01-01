"use client"

import { useTranslation } from "react-i18next"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { PluginSlot } from "@workspace/plugin-sdk/host"
import { RecentActivity } from "@workspace/app-shell/dashboard/recent-activity"
import { UsersCard } from "@workspace/app-shell/dashboard/users-card"
import { FEATURES } from "@/features"
import { APP } from "@/lib/app"

/** A card per thing worth a glance. A new app adds its own here or in its feature. */
const CARDS = [
  { Card: UsersCard, adminOnly: true },
  ...FEATURES.flatMap((f) => f.dashboard ?? []),
]

export default function DashboardPage() {
  const { t } = useTranslation("nav")
  const { user } = useAuth()
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold">{t("dashboard")}</h1>
        <p className="text-muted-foreground">{APP.description}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {CARDS.filter((c) => user.is_admin || !c.adminOnly).map(({ Card }, i) => (
          <Card key={i} />
        ))}
        <PluginSlot name="dashboard" />
      </div>

      {user.is_admin && <RecentActivity />}
    </div>
  )
}
