"use client"

import * as React from "react"
import { useRouter } from "next/navigation"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"

import { assetHref, studio } from "@/lib/studio/api"
import type { Run } from "@/lib/studio/types"
import { Muted, failed } from "./common"

/** The names of a GLB's materials, read from its JSON chunk. */
async function materialsOf(url: string): Promise<string[]> {
  const data = await (await fetch(url)).arrayBuffer()
  const length = new DataView(data).getUint32(12, true)
  const json = JSON.parse(
    new TextDecoder().decode(new Uint8Array(data, 20, length))
  ) as { materials?: { name?: string }[]; extensions?: object }
  if (json.extensions && "KHR_materials_variants" in json.extensions) return []
  return [...new Set((json.materials ?? []).flatMap((m) => m.name ?? []))]
}

/** A copy to try something on, and colour finishes of one model. */
export function Variants({
  asset,
  version,
  name,
  src,
  onStarted,
}: {
  asset: string
  version: string
  name: string
  /** The version's model. */
  src: string
  onStarted: (run: string) => void
}) {
  const router = useRouter()
  const [materials, setMaterials] = React.useState<string[]>()
  const [finish, setFinish] = React.useState("")
  const [colours, setColours] = React.useState<Record<string, string>>({})
  const [copy, setCopy] = React.useState(`${name} copy`)
  const [busy, setBusy] = React.useState(false)

  React.useEffect(() => {
    let cancelled = false
    materialsOf(src)
      .then((found) => !cancelled && setMaterials(found))
      .catch(() => !cancelled && setMaterials([]))
    return () => {
      cancelled = true
    }
  }, [src])

  async function work(action: () => Promise<void>) {
    setBusy(true)
    try {
      await action()
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  const rgb = (hex: string) =>
    [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
  const chosen = Object.entries(colours)

  return (
    <Card>
      <CardHeader>
        <CardTitle>Variations</CardTitle>
        <CardDescription>Neither one changes {version}.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            void work(async () => {
              const made = await studio<{ asset_id: string; run_id: string }>(
                `/assets/${asset}/duplicate`,
                { method: "POST", body: { version, name: copy } }
              )
              router.push(assetHref(made.asset_id, { run: made.run_id }))
            })
          }}
        >
          <Input
            value={copy}
            onChange={(e) => setCopy(e.target.value)}
            aria-label="Name of the copy"
          />
          <Button type="submit" variant="outline" disabled={busy || !copy}>
            Duplicate
          </Button>
        </form>
        {materials?.length ? (
          <form
            className="grid gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              void work(async () => {
                const run = await studio<Run>(`/assets/${asset}/finishes`, {
                  method: "POST",
                  body: {
                    version,
                    finishes: [
                      {
                        name: finish.trim(),
                        materials: Object.fromEntries(
                          chosen.map(([m, hex]) => [m, rgb(hex)])
                        ),
                      },
                    ],
                  },
                })
                onStarted(run.id)
              })
            }}
          >
            <Muted>A colour finish: pick the materials to recolour.</Muted>
            {materials.map((material) => (
              <label
                key={material}
                className="flex items-center justify-between gap-2 text-sm"
              >
                <span className="truncate">{material}</span>
                <input
                  type="color"
                  value={colours[material] ?? "#808080"}
                  onChange={(e) =>
                    setColours((all) => ({
                      ...all,
                      [material]: e.target.value,
                    }))
                  }
                />
              </label>
            ))}
            <div className="flex gap-2">
              <Input
                value={finish}
                onChange={(e) => setFinish(e.target.value)}
                placeholder="Finish name"
                aria-label="Finish name"
              />
              <Button
                type="submit"
                variant="outline"
                disabled={busy || !finish.trim() || !chosen.length}
              >
                Add finish
              </Button>
            </div>
          </form>
        ) : materials ? (
          <Muted>
            No finishes to add here: the model has no named materials, or has
            finishes already.
          </Muted>
        ) : null}
      </CardContent>
    </Card>
  )
}
