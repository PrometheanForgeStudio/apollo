"use client"

import Link from "next/link"
import { useTranslation } from "react-i18next"

import { api } from "@workspace/app-shell/api"
import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Skeleton } from "@workspace/ui/components/skeleton"

import { currentLocale } from "@workspace/i18n"
import { formatRelative, parseServerTime } from "@workspace/app-shell/lib/time"

import { useLoad } from "@workspace/app-shell/dashboard/stat-card"

/** The last few audit entries (admins only). */
export function RecentActivity() {
  const { t } = useTranslation("settings")
  const entries = useLoad(() => api.GET("/api/audit", { params: { query: { limit: 8 } } }))
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <Link href="/settings/audit/" className="hover:underline">
            {t("audit.title")}
          </Link>
        </CardTitle>
      </CardHeader>
      <CardContent>
        {entries === undefined ? (
          <Skeleton className="h-32 w-full" />
        ) : entries === null ? (
          <p className="text-sm text-destructive">{t("audit.loadFailed")}</p>
        ) : entries.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("audit.empty")}</p>
        ) : (
          <ul className="flex flex-col divide-y">
            {entries.map((e) => (
              <li key={e.id} className="flex flex-wrap items-baseline gap-x-3 py-2 text-sm">
                <span className="font-medium">{e.username}</span>
                <span className="font-mono text-xs">{e.action}</span>
                <span className="min-w-0 flex-1 truncate text-muted-foreground">{e.target}</span>
                <time
                  className="text-xs text-muted-foreground"
                  dateTime={e.at}
                  title={parseServerTime(e.at).toLocaleString(currentLocale())}
                >
                  {formatRelative(parseServerTime(e.at))}
                </time>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
