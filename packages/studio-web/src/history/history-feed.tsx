"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"

import { currentLocale } from "@workspace/i18n"
import type { Note } from "@workspace/studio-web/types/reviews"
import { parseServerTime } from "@workspace/app-shell/lib/time"
import { Muted } from "@workspace/studio-web/ui"

export type HistoryVersion = {
  version: string
  parent?: string | null
  pipeline?: string
  created_at: string
  status: string
  error?: string | null
}

/** What the app reads about one version, and how it says it against the one before. */
export type VersionFacts<F> = {
  read: (asset: string, version: string) => Promise<F>
  describe: (now: F, before?: F) => { line?: string; picture?: string }
}

/** Every version, newest first: what made it, what changed in size, and what was said. */
export function HistoryFeed<F>({
  asset,
  versions,
  notes,
  onOpen,
  facts: app,
}: {
  asset: string
  versions: HistoryVersion[]
  notes: Note[]
  onOpen: (version: string) => void
  /** Must not change between renders. */
  facts: VersionFacts<F>
}) {
  const { t } = useTranslation("studioWeb")
  const [facts, setFacts] = React.useState<Record<string, F>>({})
  // Told by name, so the page's polling does not read every version again.
  const finished = versions
    .filter((v) => v.status !== "running")
    .map((v) => v.version)
    .join(",")
  React.useEffect(() => {
    let cancelled = false
    for (const version of finished.split(",").filter(Boolean))
      app
        .read(asset, version)
        .then((f) => {
          if (!cancelled) setFacts((all) => ({ ...all, [version]: f }))
        })
        .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [app, asset, finished])

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("historyFeed.title")}</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-3">
        {versions.length ? null : <Muted>{t("historyFeed.empty")}</Muted>}
        {[...versions].reverse().map((v) => {
          const now = facts[v.version]
          const shown = now
            ? app.describe(now, v.parent ? facts[v.parent] : undefined)
            : undefined
          const said = notes.flatMap((n) => [
            ...(n.version === v.version
              ? [t("historyFeed.written", { id: n.id, text: n.text })]
              : []),
            ...(n.changed_in === v.version
              ? [
                  t("historyFeed.answers", { id: n.id, text: n.text }),
                  ...n.replies.map((r) => `${r.by}: ${r.text}`),
                ]
              : []),
          ])
          return (
            <div key={v.version} className="grid gap-1 border-l-2 pl-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  size="xs"
                  variant="outline"
                  onClick={() => onOpen(v.version)}
                >
                  {v.version}
                </Button>
                <span className="text-xs text-muted-foreground">
                  {v.pipeline}
                  {v.parent
                    ? t("historyFeed.from", { parent: v.parent })
                    : ""}{" "}
                  ·{" "}
                  {parseServerTime(v.created_at).toLocaleString(
                    currentLocale()
                  )}{" "}
                  · {v.status}
                </span>
              </div>
              {shown?.line ? (
                <p className="font-mono text-xs">{shown.line}</p>
              ) : null}
              {v.error ? (
                <p className="text-xs text-destructive">{v.error}</p>
              ) : null}
              {shown?.picture ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={shown.picture}
                  alt={`${v.version}`}
                  className="checker max-h-28 w-fit rounded-md"
                />
              ) : null}
              {said.map((line, i) => (
                <p key={i} className="text-xs whitespace-pre-wrap">
                  {line}
                </p>
              ))}
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
