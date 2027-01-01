import * as React from "react"
import { useTranslation } from "react-i18next"

import { done, failed } from "@workspace/studio-web/ui"
import { apiUrl, studio, useStudio } from "@workspace/studio-web/api"
import type { Checked, Converted, Kind, Made, PrintOptions } from "./types"

/** What can be checked and made from one version, and what has been. */
export function useOutputs({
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
  return {
    base,
    made,
    busy,
    results,
    converted,
    chosen,
    setChosen,
    maxTexture,
    setMaxTexture,
    coupon,
    setCoupon,
    print,
    setPrint,
    from,
    setFrom,
    reference,
    missing,
    setMissing,
    check,
    convert,
    project,
    upload,
    download,
  }
}

export type Outputs = ReturnType<typeof useOutputs>
