"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { DownloadIcon } from "lucide-react"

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
import { Label } from "@workspace/ui/components/label"
import { Spinner } from "@workspace/ui/components/spinner"
import { Switch } from "@workspace/ui/components/switch"

import { apiUrl, studio, useStudio } from "@/lib/studio/api"
import type { Classification } from "@/lib/studio/types"
import { LicenceBadge } from "./badges"
import { Choice, Muted, done, failed } from "./common"

type Kind = "views" | "uv" | "print" | "fidelity" | "gltf"
type Checked = { report: unknown; images: string[]; at: number }
type Converted = {
  name: string
  bytes: number
  licence: Classification
  warnings?: string[]
  format?: string
  arkit_checked?: boolean
  arkit_skipped?: string[]
  report?: FlattenReport
}
type Made = {
  files: { name: string; bytes: number; made: number }[]
  reports: Partial<Record<Kind, { report: unknown; images: string[] }>>
}

const CHECKS = ["views", "uv", "print", "fidelity", "gltf"] as const
const FORMATS = [
  "glb",
  "web",
  "meshopt",
  "ktx2",
  "fbx",
  "usdz",
  "blend",
  "lods",
  "3mf",
  "stl",
  "stl-parts",
  "stl-flat",
  "coupon",
] as const

type UvReport = { object: string; status: string; notes: string[] }[]
type PrintReport = {
  verdict: string
  dims_mm: number[]
  fails: string[]
  warnings: string[]
  parts?: number
  closed_parts?: number
}
type FidelityReport = {
  iou: number
  tris: number
  gaps: string[]
  face?: { iou?: number }
}
type GltfReport = {
  errors: number
  warnings: number
  issues: { severity: string; code: string; message: string; at: string }[]
}
type FlattenReport = {
  regions_flattened: number
  area_flattened_pct: number
  max_move_mm: number
  after: { open_edges: number; nonmanifold_edges: number }
}

function Report({ kind, report }: { kind: Kind; report: unknown }) {
  const { t } = useTranslation("studio")
  if (kind === "uv")
    return (
      <ul className="grid gap-1 text-sm">
        {(report as UvReport).map((o) => (
          <li key={o.object}>
            <b>{o.object}</b>: {o.status}
            {o.notes.length ? ` — ${o.notes.join("; ")}` : ""}
          </li>
        ))}
      </ul>
    )
  if (kind === "gltf") {
    const r = report as GltfReport
    return (
      <div className="grid gap-1 text-sm">
        <p>
          <b>
            {t("outputsPanel.gltfCounts", {
              errors: r.errors,
              warnings: r.warnings,
            })}
          </b>
        </p>
        {r.issues.map((issue) => (
          <p
            key={`${issue.code}-${issue.at}`}
            className={
              issue.severity === "error"
                ? "text-destructive"
                : "text-muted-foreground"
            }
          >
            {issue.message} <code>{issue.at}</code>
          </p>
        ))}
      </div>
    )
  }
  if (kind === "print") {
    const r = report as PrintReport
    return (
      <div className="grid gap-1 text-sm">
        <p>
          <b>{r.verdict}</b> · {r.dims_mm.join(" × ")} mm
          {r.parts
            ? ` · ${t("outputsPanel.partsClosed", { parts: r.parts, closed: r.closed_parts })}`
            : ""}
        </p>
        {r.fails.map((line) => (
          <p key={line} className="text-destructive">
            {t("outputsPanel.fails", { line })}
          </p>
        ))}
        {r.warnings.map((line) => (
          <p key={line} className="text-muted-foreground">
            {line}
          </p>
        ))}
      </div>
    )
  }
  if (kind === "fidelity") {
    const r = report as FidelityReport
    return (
      <div className="grid gap-1 text-sm">
        <p>
          <b>
            {t("outputsPanel.outlineMatch", {
              percent: Math.round(r.iou * 100),
            })}
          </b>
          {r.face?.iou === undefined
            ? ""
            : ` · ${t("outputsPanel.details", { percent: Math.round(r.face.iou * 100) })}`}
        </p>
        <Muted>{t("outputsPanel.gapsIntro")}</Muted>
        {r.gaps.length ? (
          <ul className="grid list-disc gap-1 pl-5">
            {r.gaps.slice(0, 12).map((gap) => (
              <li key={gap}>{gap}</li>
            ))}
          </ul>
        ) : (
          <p>{t("outputsPanel.noGaps")}</p>
        )}
      </div>
    )
  }
  return null
}

type PrintOptions = {
  process: string
  height_mm: string
  parts: string
  brim_mm: string
  supports: boolean
  slice: boolean
  against_version: string
  assembly: string
}

/** Checks and files made from one version. Neither changes the version. */
export function OutputsPanel({
  asset,
  version,
  onStarted,
}: {
  asset: string
  version: string
  onStarted: (run: string) => void
}) {
  const { t } = useTranslation("studio")
  const base = `/assets/${asset}/versions/${version}`
  const { data: made, reload } = useStudio<Made>(`${base}/made`)
  const [busy, setBusy] = React.useState("")
  const [results, setResults] = React.useState<Partial<Record<Kind, Checked>>>(
    {}
  )
  const [converted, setConverted] = React.useState<Record<string, Converted>>(
    {}
  )
  const [chosen, setChosen] = React.useState<string[]>(["glb"])
  const [maxTexture, setMaxTexture] = React.useState("full")
  const [coupon, setCoupon] = React.useState({ shape: "diamond", peg_mm: "" })
  const [print, setPrint] = React.useState<PrintOptions>({
    process: "fdm",
    height_mm: "",
    parts: "",
    brim_mm: "",
    supports: false,
    slice: false,
    against_version: "",
    assembly: "",
  })
  const [from, setFrom] = React.useState({ azimuth: "0", elevation: "0" })
  const [reference, setReference] = React.useState(0)
  const [missing, setMissing] = React.useState(false)

  async function work(name: string, action: () => Promise<void>) {
    setBusy(name)
    try {
      await action()
    } catch (e) {
      failed(e)
    } finally {
      setBusy("")
    }
  }

  const bodyOf = (kind: Kind) => {
    if (kind === "fidelity")
      return {
        kind,
        azimuth: Number(from.azimuth) || 0,
        elevation: Number(from.elevation) || 0,
      }
    if (kind !== "print") return { kind }
    return {
      kind,
      process: print.process,
      height_mm: Number(print.height_mm) || null,
      parts: Number(print.parts) || null,
      brim_mm: Number(print.brim_mm) || null,
      supports: print.supports,
      slice: print.slice,
      against_version: print.against_version.trim() || null,
      assembly: print.assembly.split(/[\s,]+/).filter(Boolean),
    }
  }

  const check = (kind: Kind) =>
    work(kind, async () => {
      const out = await studio<Omit<Checked, "at">>(`${base}/check`, {
        method: "POST",
        body: bodyOf(kind),
      })
      setResults((all) => ({ ...all, [kind]: { ...out, at: Date.now() } }))
      reload()
    })

  const convert = (format: string, formats: string[] = []) =>
    work(format, async () => {
      const out = await studio<Converted>(`${base}/convert`, {
        method: "POST",
        body: {
          format,
          formats,
          max_texture: Number(maxTexture) || null,
          coupon: {
            shape: coupon.shape,
            peg_mm: Number(coupon.peg_mm) || null,
          },
        },
      })
      setConverted((all) => ({ ...all, [out.name]: out }))
      reload()
    })

  const project = () =>
    work("projection", async () => {
      const run = await studio<{ id: string; warnings: string[] }>(
        `${base}/projection`,
        {
          method: "POST",
          body: {
            azimuth: Number(from.azimuth) || 0,
            elevation: Number(from.elevation) || 0,
          },
        }
      )
      for (const warning of run.warnings)
        done(t("outputsPanel.checkResult"), warning)
      onStarted(run.id)
    })

  const upload = (file: File) =>
    work("reference", async () => {
      const { path } = await studio<{ path: string }>(
        `/uploads?name=${encodeURIComponent(file.name)}`,
        { method: "PUT", file }
      )
      await studio(`/assets/${asset}/reference`, {
        method: "PUT",
        body: { path },
      })
      setMissing(false)
      setReference(Date.now())
    })

  const download = (name: string) =>
    apiUrl(`${base}/output?path=${encodeURIComponent(name)}`)
  const text = (key: "height_mm" | "parts" | "brim_mm", label: string) => (
    <div className="grid content-start gap-1.5">
      <Label htmlFor={`print-${key}`}>{label}</Label>
      <Input
        id={`print-${key}`}
        type="number"
        min="0"
        step="any"
        value={print[key]}
        onChange={(e) => setPrint({ ...print, [key]: e.target.value })}
      />
    </div>
  )
  const toggle = (key: "supports" | "slice", label: string) => (
    <div className="flex items-center gap-2">
      <Switch
        id={`print-${key}`}
        checked={print[key]}
        onCheckedChange={(on) => setPrint({ ...print, [key]: on })}
      />
      <Label htmlFor={`print-${key}`}>{label}</Label>
    </div>
  )

  return (
    <div className="grid gap-4">
      <Card>
        <CardHeader>
          <CardTitle>{t("outputsPanel.reference.title")}</CardTitle>
          <CardDescription>
            {t("outputsPanel.reference.description")}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2">
          {missing ? (
            <Muted>{t("outputsPanel.reference.none")}</Muted>
          ) : (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              key={reference}
              src={apiUrl(`/assets/${asset}/reference?t=${reference}`)}
              alt={t("outputsPanel.reference.alt")}
              onError={() => setMissing(true)}
              className="checker max-h-64 justify-self-start rounded-md"
            />
          )}
          <Input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            aria-label={t("outputsPanel.reference.title")}
            disabled={!!busy}
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) void upload(file)
            }}
          />
          <div className="flex flex-wrap items-end gap-3">
            {(["azimuth", "elevation"] as const).map((key) => (
              <div key={key} className="grid gap-1.5">
                <Label htmlFor={`view-${key}`}>
                  {key === "azimuth"
                    ? t("outputsPanel.reference.azimuth")
                    : t("outputsPanel.reference.elevation")}
                </Label>
                <Input
                  id={`view-${key}`}
                  type="number"
                  className="w-28"
                  value={from[key]}
                  onChange={(e) => setFrom({ ...from, [key]: e.target.value })}
                />
              </div>
            ))}
            <Button
              size="sm"
              variant="outline"
              disabled={!!busy || missing}
              onClick={project}
            >
              {busy === "projection" ? (
                <Spinner data-icon="inline-start" />
              ) : null}
              {t("outputsPanel.reference.project")}
            </Button>
          </div>
          <Muted>{t("outputsPanel.reference.projectHint")}</Muted>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("outputsPanel.checksTitle")}</CardTitle>
          <CardDescription>
            {t("outputsPanel.checksDescription", { version })}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          {CHECKS.map((kind) => {
            const result =
              results[kind] ??
              (made?.reports[kind]
                ? { ...made.reports[kind]!, at: 0 }
                : undefined)
            return (
              <div key={kind} className="grid gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={!!busy}
                    onClick={() => check(kind)}
                  >
                    {busy === kind ? (
                      <Spinner data-icon="inline-start" />
                    ) : null}
                    {t(`outputsPanel.checks.${kind}.label`)}
                  </Button>
                  <Muted>{t(`outputsPanel.checks.${kind}.about`)}</Muted>
                </div>
                {kind === "print" ? (
                  <details className="text-sm">
                    <summary className="cursor-pointer text-muted-foreground">
                      {t("outputsPanel.print.options")}
                    </summary>
                    <div className="grid gap-3 pt-2 sm:grid-cols-2">
                      <div className="grid content-start gap-1.5">
                        <Label htmlFor="print-process">
                          {t("outputsPanel.print.printer")}
                        </Label>
                        <Choice
                          id="print-process"
                          value={print.process}
                          choices={[
                            {
                              value: "fdm",
                              label: t("outputsPanel.print.fdm"),
                            },
                            {
                              value: "resin",
                              label: t("outputsPanel.print.resin"),
                            },
                          ]}
                          onChange={(process) =>
                            setPrint({ ...print, process })
                          }
                        />
                      </div>
                      {text("height_mm", t("outputsPanel.print.height"))}
                      {text("parts", t("outputsPanel.print.parts"))}
                      {text("brim_mm", t("outputsPanel.print.brim"))}
                      <div className="grid gap-1.5 sm:col-span-2">
                        <Label htmlFor="print-assembly">
                          {t("outputsPanel.print.assembly")}
                        </Label>
                        <Input
                          id="print-assembly"
                          value={print.assembly}
                          placeholder="asset-id/v0001, …"
                          onChange={(e) =>
                            setPrint({ ...print, assembly: e.target.value })
                          }
                        />
                      </div>
                      {toggle("slice", t("outputsPanel.print.slice"))}
                      {toggle("supports", t("outputsPanel.print.supports"))}
                      <div className="grid gap-1.5">
                        <Label htmlFor="print-original">
                          {t("outputsPanel.print.against")}
                        </Label>
                        <Input
                          id="print-original"
                          value={print.against_version}
                          placeholder={t(
                            "outputsPanel.print.againstPlaceholder"
                          )}
                          onChange={(e) =>
                            setPrint({
                              ...print,
                              against_version: e.target.value,
                            })
                          }
                        />
                      </div>
                    </div>
                  </details>
                ) : null}
                {result ? <Report kind={kind} report={result.report} /> : null}
                {result?.images.length ? (
                  <div className="grid gap-2 md:grid-cols-2">
                    {result.images.map((path) => {
                      const url = apiUrl(
                        `${base}/review?path=${encodeURIComponent(path)}&t=${result.at}`
                      )
                      return (
                        <a key={path} href={url} target="_blank">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src={url} alt={path} className="rounded-md" />
                        </a>
                      )
                    })}
                  </div>
                ) : null}
              </div>
            )
          })}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("outputsPanel.download.title")}</CardTitle>
          <CardDescription>
            {t("outputsPanel.download.description")}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3">
          <div className="grid gap-2 sm:grid-cols-2">
            {FORMATS.map((format) => (
              <label key={format} className="flex items-center gap-2 text-sm">
                <Checkbox
                  checked={chosen.includes(format)}
                  onCheckedChange={(on) =>
                    setChosen((all) =>
                      on === true
                        ? [...all, format]
                        : all.filter((f) => f !== format)
                    )
                  }
                />
                <span>
                  {t(`outputsPanel.formats.${format}.label`)}{" "}
                  <span className="text-muted-foreground">
                    {t(`outputsPanel.formats.${format}.use`)}
                  </span>
                </span>
              </label>
            ))}
          </div>
          {chosen.includes("web") ? (
            <div className="grid content-start gap-1.5">
              <Label htmlFor="max-texture">
                {t("outputsPanel.download.maxTexture")}
              </Label>
              <Choice
                id="max-texture"
                value={maxTexture}
                choices={[
                  { value: "full", label: t("outputsPanel.download.asItIs") },
                  { value: "2048", label: "2048 px" },
                  { value: "1024", label: "1024 px" },
                  { value: "512", label: "512 px" },
                ]}
                onChange={setMaxTexture}
              />
            </div>
          ) : null}
          {chosen.includes("coupon") ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="grid content-start gap-1.5">
                <Label htmlFor="coupon-shape">
                  {t("outputsPanel.coupon.joint")}
                </Label>
                <Choice
                  id="coupon-shape"
                  value={coupon.shape}
                  choices={[
                    {
                      value: "diamond",
                      label: t("outputsPanel.coupon.diamond"),
                    },
                    { value: "round", label: t("outputsPanel.coupon.round") },
                  ]}
                  onChange={(shape) => setCoupon({ ...coupon, shape })}
                />
              </div>
              <div className="grid content-start gap-1.5">
                <Label htmlFor="coupon-peg">
                  {t("outputsPanel.coupon.pegSize")}
                </Label>
                <Input
                  id="coupon-peg"
                  type="number"
                  min="1"
                  step="any"
                  value={coupon.peg_mm}
                  onChange={(e) =>
                    setCoupon({ ...coupon, peg_mm: e.target.value })
                  }
                />
              </div>
            </div>
          ) : null}
          <Button
            size="sm"
            className="justify-self-start"
            disabled={!!busy || !chosen.length}
            onClick={() =>
              chosen.length === 1
                ? convert(chosen[0]!)
                : convert("bundle", chosen)
            }
          >
            {busy && (busy === "bundle" || busy === chosen[0]) ? (
              <Spinner data-icon="inline-start" />
            ) : (
              <DownloadIcon data-icon="inline-start" />
            )}
            {chosen.length > 1
              ? t("outputsPanel.download.makeZip")
              : t("outputsPanel.download.makeFile")}
          </Button>
          {Object.values(converted).map((file) => (
            <div key={file.name} className="grid gap-1 text-sm">
              {file.warnings?.map((w) => (
                <p key={w} className="text-amber-600 dark:text-amber-300">
                  {t("outputsPanel.arWarning", {
                    name: file.name,
                    warning: w,
                  })}
                </p>
              ))}
              {file.format === "usdz" ? (
                <Muted>
                  {!file.arkit_checked
                    ? t("outputsPanel.arNotChecked", { name: file.name })
                    : file.arkit_skipped?.length
                      ? t("outputsPanel.arCheckedExcept", {
                          name: file.name,
                          skipped: file.arkit_skipped.join(", "),
                        })
                      : t("outputsPanel.arChecked", { name: file.name })}
                </Muted>
              ) : null}
              {file.report ? (
                <p>
                  {t(
                    file.report.after.open_edges +
                      file.report.after.nonmanifold_edges
                      ? "outputsPanel.flattenedHoles"
                      : "outputsPanel.flattened",
                    {
                      name: file.name,
                      faces: file.report.regions_flattened,
                      percent: file.report.area_flattened_pct,
                      move: file.report.max_move_mm,
                    }
                  )}
                </p>
              ) : null}
            </div>
          ))}
          {made?.files.length ? (
            <ul className="grid gap-1">
              {made.files.map((file) => (
                <li key={file.name} className="flex items-center gap-2">
                  <a
                    href={download(file.name)}
                    download={file.name}
                    className="flex items-center gap-1.5 text-sm underline underline-offset-4"
                  >
                    <DownloadIcon className="size-3.5" /> {file.name}
                  </a>
                  <span className="text-xs text-muted-foreground">
                    {Math.ceil(file.bytes / 1024)} KB
                  </span>
                  {converted[file.name] ? (
                    <LicenceBadge
                      classification={converted[file.name]!.licence}
                    />
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
        </CardContent>
      </Card>
    </div>
  )
}
