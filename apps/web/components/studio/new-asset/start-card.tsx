"use client"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"

export function StartCard({
  title,
  description,
  badge,
  action,
  label,
  onUse,
}: {
  title: string
  description: string
  badge?: string
  action: string
  label: string
  onUse: () => void
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardFooter className="mt-auto justify-between gap-2">
        {badge ? <Badge variant="secondary">{badge}</Badge> : <span />}
        <Button variant="outline" size="sm" aria-label={label} onClick={onUse}>
          {action}
        </Button>
      </CardFooter>
    </Card>
  )
}
