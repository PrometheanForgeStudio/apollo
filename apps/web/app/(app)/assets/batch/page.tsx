"use client"

import * as React from "react"
import Link from "next/link"
import { useTranslation } from "react-i18next"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table"
import { Textarea } from "@workspace/ui/components/textarea"

import {
  Muted,
  PageTitle,
  Problem,
  done,
  failed,
} from "@workspace/studio-web/ui"
import { MeantFields, type Meant } from "@/components/studio/meant"
import { assetHref, studio, useStudio } from "@workspace/studio-web/api"
import type { Run } from "@/lib/studio/types"

type Item = {
  name: string
  category: string
  brief: string
  method: string
  asset_id: string
  state: string
  version?: string
  error?: string | null
}
type Batch = {
  id: string
  title: string
  target?: string
  tier?: string
  style?: string
  items: Item[]
  counts: Record<string, number>
  tokens_estimate: [number, number]
}

const METHODS = ["scripted", "marketplace", "ai", "geometry-nodes"]
const RETRY = ["failed", "cancelled", "interrupted"]

/** One asset a line: name | what it is | method. */
function parse(text: string) {
  return text
    .split("\n")
    .map((line) => line.split("|").map((part) => part.trim()))
    .filter(([name]) => name)
    .map(([name, brief = "", method = ""]) => ({
      name: name!,
      brief,
      method: METHODS.includes(method) ? method : "scripted",
    }))
}

const ask = (batch: Batch, only?: Item) =>
  `/assistant/?ask=${encodeURIComponent(
    only
      ? `Make the asset ${only.asset_id} (${only.name}) of the batch ${batch.id}. Read the batch with get_batch and the apollo-assets skill first.`
      : `Work through the batch ${batch.id}: read it with get_batch and the apollo-assets skill, then make each asset that is not done, one after another, in Blender with run_build_script.`
  )}`

export default function BatchPage() {
  const { t } = useTranslation("studio")
  const { data, error, reload } = useStudio<Batch[]>("/batches", 6000)
  const [title, setTitle] = React.useState("")
  const [lines, setLines] = React.useState("")
  const [palette, setPalette] = React.useState("")
  const [meant, setMeant] = React.useState<Meant>({})
  const [busy, setBusy] = React.useState(false)
  const items = parse(lines)

  async function create() {
    setBusy(true)
    try {
      await studio("/batches", {
        method: "POST",
        body: {
          title,
          items,
          palette,
          target: meant.target || null,
          tier: meant.tier || null,
          style: meant.style || null,
        },
      })
      setTitle("")
      setLines("")
      done(t("batchPage.created"))
      reload()
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  async function resume(item: Item) {
    try {
      await studio<Run>(`/assets/${item.asset_id}/resume`, {
        method: "POST",
        body: { version: item.version },
      })
      done(t("batchPage.resuming", { name: item.name }))
      reload()
    } catch (e) {
      failed(e)
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <PageTitle
        title={t("batchPage.title")}
        description={t("batchPage.description")}
      />
      <Card>
        <CardHeader>
          <CardTitle>{t("batchPage.newBatch")}</CardTitle>
          <CardDescription>
            {t("batchPage.lineHint", { methods: METHODS.join(", ") })}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          <div className="grid gap-1.5 sm:col-span-2">
            <Label htmlFor="batch-title">{t("batchPage.titleLabel")}</Label>
            <Input
              id="batch-title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={t("batchPage.titlePlaceholder")}
            />
          </div>
          <MeantFields value={meant} onChange={setMeant} kind={false} />
          <div className="grid gap-1.5 sm:col-span-2">
            <Label htmlFor="batch-palette">{t("batchPage.palette")}</Label>
            <Input
              id="batch-palette"
              value={palette}
              onChange={(e) => setPalette(e.target.value)}
              placeholder={t("batchPage.palettePlaceholder")}
            />
          </div>
          <div className="grid gap-1.5 sm:col-span-2">
            <Label htmlFor="batch-items">{t("batchPage.assets")}</Label>
            <Textarea
              id="batch-items"
              rows={6}
              value={lines}
              onChange={(e) => setLines(e.target.value)}
              placeholder={t("batchPage.itemsPlaceholder")}
            />
          </div>
          <Button
            className="justify-self-start"
            disabled={busy || !title.trim() || !items.length}
            onClick={create}
          >
            {items.length
              ? t("batchPage.createAssets", { count: items.length })
              : t("batchPage.createNone")}
          </Button>
        </CardContent>
      </Card>

      <Problem error={error} />
      {data && !data.length ? <Muted>{t("batchPage.empty")}</Muted> : null}
      {data?.map((batch) => (
        <Card key={batch.id}>
          <CardHeader>
            <CardTitle>{batch.title}</CardTitle>
            <CardDescription>
              {Object.entries(batch.counts)
                .map(([state, n]) => `${n} ${state}`)
                .join(" · ")}{" "}
              ·{" "}
              {t("batchPage.tokens", {
                low: Math.round(batch.tokens_estimate[0] / 1000),
                high: Math.round(batch.tokens_estimate[1] / 1000),
              })}
              {batch.style ? ` · ${batch.style}` : ""}
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("batchPage.asset")}</TableHead>
                  <TableHead>{t("batchPage.method")}</TableHead>
                  <TableHead>{t("batchPage.state")}</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {batch.items.map((item) => (
                  <TableRow key={item.asset_id}>
                    <TableCell>
                      <Link
                        href={assetHref(item.asset_id)}
                        className="font-medium hover:underline"
                      >
                        {item.name}
                      </Link>
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {item.method}
                    </TableCell>
                    <TableCell>
                      {item.state}
                      {item.error ? (
                        <span className="block text-xs whitespace-normal text-destructive">
                          {item.error}
                        </span>
                      ) : null}
                    </TableCell>
                    <TableCell className="text-right">
                      {RETRY.includes(item.state) ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => resume(item)}
                        >
                          {t("batchPage.retry")}
                        </Button>
                      ) : null}
                      {["to do", "failed", "rejected"].includes(item.state) ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          nativeButton={false}
                          render={<Link href={ask(batch, item)} />}
                        >
                          {t("batchPage.ask")}
                        </Button>
                      ) : null}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <Button
              size="sm"
              className="justify-self-start"
              nativeButton={false}
              render={<Link href={ask(batch)} />}
            >
              {t("batchPage.workThrough")}
            </Button>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
