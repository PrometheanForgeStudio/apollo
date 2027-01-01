"use client"

import * as React from "react"
import Link from "next/link"
import { useTranslation } from "react-i18next"
import { PlayIcon, PlusIcon, Trash2Icon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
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

import { assetHref, studio, useStudio } from "@workspace/studio-web/api"
import { CATEGORIES, ENGINES } from "@/lib/studio/asset-kinds"
import type { AssetDetail, Run } from "@/lib/studio/types"
import type { Graph } from "@workspace/flow-editor/model/workflow"
import { StatusBadge } from "@workspace/studio-web/assets/badges"
import { Choice } from "@workspace/studio-web/ui"

type Row = {
  key: number
  name: string
  values: Record<string, string>
  asset?: string
  run?: string
  error?: string
}

/** How a started row is doing: its run, then what the version it made says. */
function Status({ asset, run }: { asset: string; run: string }) {
  const { data } = useStudio<{ run: Run }>(`/runs/${run}`, 2000)
  const status = data?.run.status
  const going = !status || status === "queued" || status === "running"
  const { data: detail } = useStudio<AssetDetail>(
    going ? null : `/assets/${asset}`,
    5000
  )
  // A run that stops at a gate has ended; the version says that it waits.
  const version = detail?.versions_detail.at(-1)
  return (
    <Link href={assetHref(asset)}>
      <StatusBadge status={version?.status ?? status ?? "queued"} />
    </Link>
  )
}

/**
 * One run of the saved workflow per row, each on a new asset. The runs go into the queue, which
 * takes heavy ones one at a time.
 */
export function WorkflowBatch({
  graph,
  several,
  open,
  onClose,
}: {
  graph: Graph
  /** Whether an input takes several lines. */
  several: (input: string) => boolean
  open: boolean
  onClose: () => void
}) {
  const { t } = useTranslation("studio")
  const inputs = Object.entries(graph.inputs ?? {})
  const next = React.useRef(1)
  const [rows, setRows] = React.useState<Row[]>([
    { key: 0, name: "", values: {} },
  ])
  const [category, setCategory] = React.useState("prop")
  const [engine, setEngine] = React.useState("godot")
  const [starting, setStarting] = React.useState(false)
  const change = (key: number, patch: Partial<Row>) =>
    setRows((all) => all.map((r) => (r.key === key ? { ...r, ...patch } : r)))
  const complete = (row: Row) =>
    !!row.name.trim() &&
    inputs.every(
      ([name, spec]) => spec.default !== undefined || !!row.values[name]
    )
  const waiting = rows.filter((r) => !r.run)
  const ready = waiting.filter(complete)

  async function start() {
    setStarting(true)
    for (const row of ready) {
      try {
        // A row whose run could not start keeps its asset for the next try.
        const asset =
          row.asset ??
          (
            await studio<{ id: string }>("/assets", {
              method: "POST",
              body: { name: row.name.trim(), category, engine },
            })
          ).id
        change(row.key, { asset, error: undefined })
        const run = await studio<Run>(`/workflows/${graph.id}/run`, {
          method: "POST",
          body: { asset_id: asset, inputs: row.values },
        })
        change(row.key, { run: run.id })
      } catch (e) {
        change(row.key, { error: e instanceof Error ? e.message : String(e) })
      }
    }
    setStarting(false)
  }

  return (
    <Dialog open={open} onOpenChange={(value) => !value && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-4xl">
        <DialogHeader>
          <DialogTitle>{t("workflows.batch")}</DialogTitle>
          <DialogDescription>
            {t("workflows.batchDescription")}
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap gap-4">
          <div className="grid w-40 gap-1.5">
            <Label htmlFor="batch-category">{t("newAssetPage.category")}</Label>
            <Choice
              id="batch-category"
              value={category}
              choices={CATEGORIES.map((c) => ({ value: c, label: c }))}
              onChange={setCategory}
            />
          </div>
          <div className="grid w-40 gap-1.5">
            <Label htmlFor="batch-engine">{t("newAssetPage.engine")}</Label>
            <Choice
              id="batch-engine"
              value={engine}
              choices={ENGINES.map((e) => ({
                value: e,
                label: t(`newAssetPage.engines.${e}`),
              }))}
              onChange={setEngine}
            />
          </div>
        </div>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("workflows.batchName")}</TableHead>
              {inputs.map(([name, spec]) => (
                <TableHead key={name}>{spec.title ?? name}</TableHead>
              ))}
              <TableHead>{t("workflows.batchStatus")}</TableHead>
              <TableHead />
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row, i) => (
              <TableRow key={row.key}>
                <TableCell className="min-w-40 align-top">
                  <Input
                    aria-label={`${t("workflows.batchName")} ${i + 1}`}
                    value={row.name}
                    disabled={!!row.asset}
                    onChange={(e) => change(row.key, { name: e.target.value })}
                  />
                </TableCell>
                {inputs.map(([name, spec]) => {
                  const field = {
                    "aria-label": `${spec.title ?? name} ${i + 1}`,
                    value: row.values[name] ?? "",
                    placeholder: String(spec.default ?? ""),
                    disabled: !!row.run,
                  }
                  const set = (value: string) =>
                    change(row.key, {
                      values: { ...row.values, [name]: value },
                    })
                  return (
                    <TableCell key={name} className="min-w-48 align-top">
                      {several(name) ? (
                        <Textarea
                          {...field}
                          className="max-h-32"
                          onChange={(e) => set(e.target.value)}
                        />
                      ) : (
                        <Input
                          {...field}
                          onChange={(e) => set(e.target.value)}
                        />
                      )}
                    </TableCell>
                  )
                })}
                <TableCell className="align-top">
                  {row.run ? (
                    <Status asset={row.asset!} run={row.run} />
                  ) : row.error ? (
                    <span className="text-xs whitespace-normal text-destructive">
                      {row.error}
                    </span>
                  ) : null}
                </TableCell>
                <TableCell className="align-top">
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={t("workflows.batchRemove", { number: i + 1 })}
                    disabled={starting || rows.length === 1}
                    onClick={() =>
                      setRows(rows.filter((r) => r.key !== row.key))
                    }
                  >
                    <Trash2Icon />
                  </Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <DialogFooter className="sm:justify-between">
          <Button
            variant="outline"
            // A new row starts from the last one's settings: usually one thing changes.
            onClick={() =>
              setRows([
                ...rows,
                {
                  key: next.current++,
                  name: "",
                  values: { ...rows.at(-1)!.values },
                },
              ])
            }
          >
            <PlusIcon data-icon="inline-start" /> {t("workflows.batchAdd")}
          </Button>
          <Button disabled={starting || !ready.length} onClick={start}>
            <PlayIcon data-icon="inline-start" />{" "}
            {t("workflows.batchRun", { count: ready.length })}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
