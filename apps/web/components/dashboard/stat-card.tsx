"use client"

import * as React from "react"
import Link from "next/link"

import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Skeleton } from "@workspace/ui/components/skeleton"

/** Loads once. `undefined` while loading, `null` if the request failed. */
export function useLoad<T>(load: () => Promise<{ data?: T }>): T | null | undefined {
  const [value, setValue] = React.useState<T | null>()
  React.useEffect(() => {
    let cancelled = false
    load()
      .then(({ data }) => !cancelled && setValue(data ?? null))
      .catch(() => !cancelled && setValue(null))
    return () => {
      cancelled = true
    }
    // Once: callers pass an inline function.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  return value
}

/** A dashboard card with one number or word, linking to the page behind it. */
export function StatCard({
  title,
  href,
  value,
  children,
}: {
  title: string
  href?: string
  value: React.ReactNode | undefined
  children?: React.ReactNode
}) {
  const card = (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col items-start gap-2">
        {value === undefined ? (
          <Skeleton className="h-8 w-16" />
        ) : (
          <p className="text-2xl font-semibold">{value ?? "—"}</p>
        )}
        {children}
      </CardContent>
    </Card>
  )
  return href ? (
    <Link href={href} className="rounded-xl focus-visible:ring-2 focus-visible:ring-ring">
      {card}
    </Link>
  ) : (
    card
  )
}
