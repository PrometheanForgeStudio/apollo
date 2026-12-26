"use client"

import * as React from "react"
import Link from "next/link"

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

import { assetHref, studio, useStudio } from "@/lib/studio/api"
import type { AssetSummary, VersionRecord } from "@/lib/studio/types"
import { Choice, Muted, done, failed } from "./common"

const options = (none: string, values: string[]) => [
  { value: "", label: none },
  ...values.map((v) => ({ value: v, label: v })),
]
export const TARGETS = ["web", "desktop", "print"]
export const TIERS = ["lightweight", "balanced", "detailed"]
export const KINDS = ["hero", "prop", "background"]

export type Meant = {
  kind?: string
  target?: string
  tier?: string
  style?: string
}

/** Target, detail tier, type and style: what validation warns against and the agent builds to. */
export function MeantFields({
  value,
  onChange,
  kind = true,
  none = "Project default",
}: {
  value: Meant
  onChange: (next: Meant) => void
  kind?: boolean
  none?: string
}) {
  const id = React.useId()
  const field = (key: keyof Meant, label: string, values: string[]) => (
    <div className="grid content-start gap-1.5">
      <Label htmlFor={`${id}-${key}`}>{label}</Label>
      <Choice
        id={`${id}-${key}`}
        value={value[key] ?? ""}
        choices={options(key === "kind" ? "From the category" : none, values)}
        onChange={(v) => onChange({ ...value, [key]: v })}
      />
    </div>
  )
  return (
    <>
      {field("target", "Target", TARGETS)}
      {field("tier", "Detail", TIERS)}
      {kind ? field("kind", "Type", KINDS) : null}
      <div className="grid content-start gap-1.5">
        <Label htmlFor={`${id}-style`}>Style</Label>
        <Input
          id={`${id}-style`}
          value={value.style ?? ""}
          placeholder="low poly, hand painted…"
          onChange={(e) => onChange({ ...value, style: e.target.value })}
        />
      </div>
    </>
  )
}

/** Name, tags and purpose of an asset, and the variations made from it or it was made from. */
export function AssetDetails({
  asset,
  onSaved,
}: {
  asset: AssetSummary
  onSaved: () => void
}) {
  const [edit, setEdit] = React.useState<Meant & { tags?: string }>({})
  const [busy, setBusy] = React.useState(false)
  const { data } = useStudio<{ assets: AssetSummary[] }>("/assets")
  const variations = (data?.assets ?? []).filter(
    (a) => a.derived_from?.asset === asset.id
  )
  const value = {
    kind: asset.kind,
    target: asset.target,
    tier: asset.tier,
    style: asset.style,
    tags: asset.tags.join(", "),
    ...edit,
  }

  async function save() {
    setBusy(true)
    try {
      const { tags, ...rest } = edit
      await studio(`/assets/${asset.id}/details`, {
        method: "PUT",
        body: {
          ...rest,
          ...(tags === undefined
            ? {}
            : {
                tags: tags
                  .split(",")
                  .map((t) => t.trim())
                  .filter(Boolean),
              }),
        },
      })
      setEdit({})
      done("Saved")
      onSaved()
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Details</CardTitle>
        <CardDescription>
          {asset.derived_from ? (
            <>
              A variation of{" "}
              <Link
                href={assetHref(asset.derived_from.asset)}
                className="underline underline-offset-4"
              >
                {asset.derived_from.asset}
              </Link>{" "}
              {asset.derived_from.version}
              {asset.derived_from.change
                ? `: ${asset.derived_from.change}`
                : ""}
            </>
          ) : (
            "What this asset is for."
          )}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <MeantFields
          value={value}
          onChange={({ kind, target, tier, style }) =>
            setEdit((all) => ({ ...all, kind, target, tier, style }))
          }
        />
        <div className="grid gap-1.5">
          <Label htmlFor="asset-tags">Tags</Label>
          <Input
            id="asset-tags"
            value={value.tags}
            placeholder="tavern, wood"
            onChange={(e) =>
              setEdit((all) => ({ ...all, tags: e.target.value }))
            }
          />
        </div>
        <Button
          size="sm"
          variant="outline"
          className="justify-self-start"
          disabled={busy || !Object.keys(edit).length}
          onClick={save}
        >
          Save
        </Button>
        {variations.length ? (
          <div className="grid gap-1 text-sm">
            <Muted>Variations of this asset</Muted>
            {variations.map((v) => (
              <Link
                key={v.id}
                href={assetHref(v.id)}
                className="truncate underline underline-offset-4"
              >
                {v.name}
              </Link>
            ))}
          </div>
        ) : null}
      </CardContent>
    </Card>
  )
}

/** What an agent asked to run, to read before deciding. */
export function RunRequest({ record }: { record: VersionRecord }) {
  const params = Object.entries(record.params).filter(
    ([key, v]) => v !== null && v !== "" && key !== "name"
  )
  return (
    <div className="grid gap-1 rounded-lg border p-2 text-sm">
      <p>
        {record.requested_by} asks to run <b>{record.pipeline}</b>. Nothing runs
        until you approve.
      </p>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 font-mono text-xs">
        {params.map(([key, v]) => (
          <React.Fragment key={key}>
            <dt className="text-muted-foreground">{key}</dt>
            <dd className="max-h-32 overflow-auto break-all whitespace-pre-wrap">
              {typeof v === "string" ? v : JSON.stringify(v)}
            </dd>
          </React.Fragment>
        ))}
      </dl>
    </div>
  )
}
