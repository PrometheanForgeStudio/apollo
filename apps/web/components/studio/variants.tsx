"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import Link from "next/link"
import { PlusIcon, XIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Checkbox } from "@workspace/ui/components/checkbox"
import { Input } from "@workspace/ui/components/input"
import { Textarea } from "@workspace/ui/components/textarea"

import { assetHref, studio } from "@workspace/studio-web/api"
import type { Run } from "@/lib/studio/types"
import { Muted, done, failed } from "@workspace/studio-web/ui"

/** A GLB's materials and finishes, read from its JSON chunk. */
async function read(url: string) {
  const data = await (await fetch(url)).arrayBuffer()
  const length = new DataView(data).getUint32(12, true)
  const json = JSON.parse(
    new TextDecoder().decode(new Uint8Array(data, 20, length))
  ) as {
    materials?: { name?: string }[]
    meshes?: { primitives?: { material?: number }[] }[]
    extensions?: {
      KHR_materials_variants?: { variants?: { name: string }[] }
    }
  }
  // Materials a mesh wears: the ones made only for a finish are not offered.
  const worn = new Set(
    (json.meshes ?? []).flatMap((m) =>
      (m.primitives ?? []).map((p) => p.material)
    )
  )
  return {
    materials: [
      ...new Set(
        (json.materials ?? []).flatMap((m, i) =>
          worn.has(i) ? (m.name ?? []) : []
        )
      ),
    ],
    finishes: (json.extensions?.KHR_materials_variants?.variants ?? [])
      .map((v) => v.name)
      .filter((n) => n !== "Original"),
  }
}

type Paint = { color?: string; roughness?: string; metallic?: string }
type Finish = { name: string; materials: Record<string, Paint> }
type Variation = { name: string; change: string }
type Made = { asset_id: string; name: string; run_id: string }

const rgb = (hex: string) =>
  [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)

function body(finish: Finish) {
  const materials = Object.entries(finish.materials).flatMap(([name, p]) => {
    const paint = {
      ...(p.color ? { color: rgb(p.color) } : {}),
      ...(p.roughness ? { roughness: Number(p.roughness) } : {}),
      ...(p.metallic ? { metallic: Number(p.metallic) } : {}),
    }
    return Object.keys(paint).length ? [[name, paint]] : []
  })
  return {
    name: finish.name.trim(),
    materials: Object.fromEntries(materials),
  }
}

const EMPTY: Finish = { name: "", materials: {} }

/** New assets to try something on, and finishes of this one model. */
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
  const { t } = useTranslation("studio")
  const [model, setModel] = React.useState<Awaited<ReturnType<typeof read>>>()
  const [finishes, setFinishes] = React.useState<Finish[]>([EMPTY])
  const [variations, setVariations] = React.useState<Variation[]>([
    { name: `${name} 2`, change: "" },
  ])
  const [copyNotes, setCopyNotes] = React.useState(true)
  const [made, setMade] = React.useState<Made[]>([])
  const [busy, setBusy] = React.useState(false)

  React.useEffect(() => {
    let cancelled = false
    read(src)
      .then((found) => !cancelled && setModel(found))
      .catch(() => !cancelled && setModel({ materials: [], finishes: [] }))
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

  const vary = (i: number, next: Partial<Variation>) =>
    setVariations((all) => all.map((v, j) => (j === i ? { ...v, ...next } : v)))
  const finish = (i: number, next: Finish) =>
    setFinishes((all) => all.map((f, j) => (j === i ? next : f)))
  const paint = (i: number, material: string, next: Paint) => {
    const f = finishes[i]!
    finish(i, {
      ...f,
      materials: {
        ...f.materials,
        [material]: { ...f.materials[material], ...next },
      },
    })
  }
  const ready = finishes
    .map(body)
    .filter((f) => f.name && Object.keys(f.materials).length)

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("variants.title")}</CardTitle>
        <CardDescription>
          {t("variants.unchanged", { version })}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <form
          className="grid gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            void work(async () => {
              const out = await studio<Made[]>(`/assets/${asset}/variations`, {
                method: "POST",
                body: {
                  version,
                  variations: variations.filter((v) => v.name.trim()),
                  copy_notes: copyNotes,
                },
              })
              setMade(out)
              done(t("variants.made", { count: out.length }))
            })
          }}
        >
          <Muted>{t("variants.about")}</Muted>
          {variations.map((v, i) => (
            <div key={i} className="grid gap-1.5 rounded-lg border p-2">
              <div className="flex gap-2">
                <Input
                  value={v.name}
                  onChange={(e) => vary(i, { name: e.target.value })}
                  aria-label={t("variants.name", { number: i + 1 })}
                />
                {variations.length > 1 ? (
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    aria-label={t("variants.remove", { number: i + 1 })}
                    onClick={() =>
                      setVariations((all) => all.filter((_, j) => j !== i))
                    }
                  >
                    <XIcon />
                  </Button>
                ) : null}
              </div>
              <Textarea
                rows={2}
                value={v.change}
                onChange={(e) => vary(i, { change: e.target.value })}
                placeholder={t("variants.changePlaceholder")}
                aria-label={t("variants.change", { number: i + 1 })}
              />
            </div>
          ))}
          <label className="flex items-center gap-2 text-sm">
            <Checkbox
              checked={copyNotes}
              onCheckedChange={(on) => setCopyNotes(on === true)}
            />
            {t("variants.copyNotes")}
          </label>
          <div className="flex gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={variations.length >= 12}
              onClick={() =>
                setVariations((all) => [
                  ...all,
                  { name: `${name} ${all.length + 2}`, change: "" },
                ])
              }
            >
              <PlusIcon data-icon="inline-start" /> {t("variants.another")}
            </Button>
            <Button
              type="submit"
              size="sm"
              variant="outline"
              disabled={busy || !variations.some((v) => v.name.trim())}
            >
              {t("variants.make")}
            </Button>
          </div>
          {made.map((m) => (
            <div key={m.asset_id} className="flex flex-wrap gap-3 text-sm">
              <Link
                href={assetHref(m.asset_id, { run: m.run_id })}
                className="underline underline-offset-4"
              >
                {m.name}
              </Link>
              <Link
                href={`/assistant/?ask=${encodeURIComponent(
                  `Work on the open notes of the asset ${m.asset_id}. Read its notes first, then change it in Blender with run_build_script and import the result.`
                )}`}
                className="text-muted-foreground underline underline-offset-4"
              >
                {t("variants.hand")}
              </Link>
            </div>
          ))}
        </form>

        {model?.materials.length ? (
          <form
            className="grid gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              void work(async () => {
                const run = await studio<Run>(`/assets/${asset}/finishes`, {
                  method: "POST",
                  body: { version, finishes: ready },
                })
                setFinishes([EMPTY])
                onStarted(run.id)
              })
            }}
          >
            <Muted>
              {t("variants.finishesAbout")}
              {model.finishes.length
                ? t("variants.finishesHas", {
                    finishes: model.finishes.join(", "),
                  })
                : ""}{" "}
              {t("variants.finishesSet")}
            </Muted>
            {finishes.map((f, i) => (
              <div key={i} className="grid gap-2 rounded-lg border p-2">
                <Input
                  value={f.name}
                  onChange={(e) => finish(i, { ...f, name: e.target.value })}
                  placeholder={t("variants.finishPlaceholder")}
                  aria-label={t("variants.finishName", { number: i + 1 })}
                />
                {model.materials.map((material) => (
                  <fieldset
                    key={material}
                    className="grid grid-cols-[minmax(0,1fr)_auto_4.5rem_4.5rem] items-center gap-2 text-sm"
                  >
                    <legend className="sr-only">{material}</legend>
                    <span className="truncate">{material}</span>
                    <Input
                      type="color"
                      className="w-10 p-1"
                      aria-label={t("variants.colour", { material })}
                      value={f.materials[material]?.color ?? "#808080"}
                      onChange={(e) =>
                        paint(i, material, { color: e.target.value })
                      }
                    />
                    {(["roughness", "metallic"] as const).map((key) => (
                      <Input
                        key={key}
                        type="number"
                        min="0"
                        max="1"
                        step="0.05"
                        placeholder={t(`variants.${key}Short`)}
                        aria-label={t(`variants.${key}Of`, { material })}
                        value={f.materials[material]?.[key] ?? ""}
                        onChange={(e) =>
                          paint(i, material, { [key]: e.target.value })
                        }
                      />
                    ))}
                  </fieldset>
                ))}
              </div>
            ))}
            <div className="flex gap-2">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setFinishes((all) => [...all, EMPTY])}
              >
                <PlusIcon data-icon="inline-start" />{" "}
                {t("variants.anotherFinish")}
              </Button>
              <Button
                type="submit"
                size="sm"
                variant="outline"
                disabled={busy || !ready.length}
              >
                {ready.length > 1
                  ? t("variants.addFinishes", { count: ready.length })
                  : t("variants.addFinish")}
              </Button>
            </div>
          </form>
        ) : model ? (
          <Muted>{t("variants.noFinishes")}</Muted>
        ) : null}
      </CardContent>
    </Card>
  )
}
