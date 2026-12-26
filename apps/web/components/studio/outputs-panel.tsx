"use client"

import * as React from "react"
import { DownloadIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Input } from "@workspace/ui/components/input"
import { Spinner } from "@workspace/ui/components/spinner"

import { apiUrl, studio } from "@/lib/studio/api"
import type { Classification } from "@/lib/studio/types"
import { LicenceBadge } from "./badges"
import { Muted, done, failed } from "./common"

type Kind = "views" | "uv" | "print" | "fidelity"
type Checked = { report: unknown; images: string[]; at: number }
type Converted = { name: string; bytes: number; licence: Classification }

const CHECKS: [Kind, string, string][] = [
  ["views", "Render views", "The model from every side, lit and in clay."],
  ["uv", "Check UVs", "Overlap, stretch and flipped faces."],
  ["print", "Check for printing", "Watertight, walls and overhangs (FDM)."],
  [
    "fidelity",
    "Compare with the picture",
    "Measures it against the reference.",
  ],
]
const FORMATS: [string, string][] = [
  ["glb", "GLB"],
  ["fbx", "FBX"],
  ["usdz", "USDZ"],
  ["stl", "STL"],
  ["3mf", "3MF"],
  ["stl-flat", "flattened STL"],
  ["coupon", "a fit test print"],
  ["lods", "LODs"],
  ["web", "a web copy"],
]

type UvReport = { object: string; status: string; notes: string[] }[]
type PrintReport = {
  verdict: string
  dims_mm: number[]
  fails: string[]
  warnings: string[]
}

function Report({ kind, report }: { kind: Kind; report: unknown }) {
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
  if (kind === "print") {
    const r = report as PrintReport
    return (
      <div className="grid gap-1 text-sm">
        <p>
          <b>{r.verdict}</b> · {r.dims_mm.join(" × ")} mm
        </p>
        {[...r.fails, ...r.warnings].map((line) => (
          <p key={line} className="text-muted-foreground">
            {line}
          </p>
        ))}
      </div>
    )
  }
  return kind === "fidelity" ? (
    <pre className="max-h-64 overflow-auto rounded-lg bg-muted/40 p-2 text-xs">
      {JSON.stringify(report, null, 2)}
    </pre>
  ) : null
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
  const [busy, setBusy] = React.useState("")
  const [results, setResults] = React.useState<Partial<Record<Kind, Checked>>>(
    {}
  )
  const [files, setFiles] = React.useState<Record<string, Converted>>({})
  const [reference, setReference] = React.useState(0)
  const [missing, setMissing] = React.useState(false)
  const base = `/assets/${asset}/versions/${version}`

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

  const check = (kind: Kind) =>
    work(kind, async () => {
      const out = await studio<Omit<Checked, "at">>(`${base}/check`, {
        method: "POST",
        body: { kind },
      })
      setResults((all) => ({ ...all, [kind]: { ...out, at: Date.now() } }))
    })

  const convert = (format: string) =>
    work(format, async () => {
      const out = await studio<Converted>(`${base}/convert`, {
        method: "POST",
        body: { format },
      })
      setFiles((all) => ({ ...all, [format]: out }))
    })

  const project = () =>
    work("projection", async () => {
      const run = await studio<{ id: string; warnings: string[] }>(
        `${base}/projection`,
        { method: "POST", body: {} }
      )
      for (const warning of run.warnings) done("Check the result", warning)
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

  return (
    <div className="grid gap-4">
      <Card>
        <CardHeader>
          <CardTitle>Reference picture</CardTitle>
          <CardDescription>
            What this asset should look like. The comparison needs a PNG with
            the background cut out.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2">
          {missing ? (
            <Muted>No picture yet.</Muted>
          ) : (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              key={reference}
              src={apiUrl(`/assets/${asset}/reference?t=${reference}`)}
              alt="Reference"
              onError={() => setMissing(true)}
              className="checker max-h-64 justify-self-start rounded-md"
            />
          )}
          <Input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            aria-label="Reference picture"
            disabled={!!busy}
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) void upload(file)
            }}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={!!busy || missing}
              onClick={project}
            >
              {busy === "projection" ? (
                <Spinner data-icon="inline-start" />
              ) : null}
              Put the picture’s details on the model
            </Button>
            <Muted>
              A new version. The model must already match the picture, seen from
              the front.
            </Muted>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Checks</CardTitle>
          <CardDescription>
            Each one opens {version} in Blender and can take a few minutes.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          {CHECKS.map(([kind, label, about]) => {
            const result = results[kind]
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
                    {label}
                  </Button>
                  <Muted>{about}</Muted>
                </div>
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
          <CardTitle>Download in another format</CardTitle>
          <CardDescription>
            STL and 3MF carry the shape only, without colour. The fit test is
            two pieces that measure your printer, not this model.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-2">
          {FORMATS.map(([format, label]) => {
            const file = files[format]
            return file ? (
              <span key={format} className="flex items-center gap-1">
                <Button
                  size="sm"
                  nativeButton={false}
                  render={
                    <a
                      href={apiUrl(
                        `${base}/output?path=${encodeURIComponent(file.name)}`
                      )}
                      download={file.name}
                    />
                  }
                >
                  <DownloadIcon data-icon="inline-start" /> {file.name}
                </Button>
                <LicenceBadge classification={file.licence} />
              </span>
            ) : (
              <Button
                key={format}
                size="sm"
                variant="outline"
                disabled={!!busy}
                onClick={() => convert(format)}
              >
                {busy === format ? <Spinner data-icon="inline-start" /> : null}
                Make {label}
              </Button>
            )
          })}
        </CardContent>
      </Card>
    </div>
  )
}
