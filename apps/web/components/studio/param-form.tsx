"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { UploadIcon } from "lucide-react"

import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import { Spinner } from "@workspace/ui/components/spinner"
import { Switch } from "@workspace/ui/components/switch"
import { Textarea } from "@workspace/ui/components/textarea"

import { uploadModel } from "@workspace/studio-web/upload"
import type { ParamSpec } from "@/lib/studio/types"
import { Choice, failed } from "@workspace/studio-web/ui"

export type ParamValues = Record<string, string>

export function defaults(params: ParamSpec[]): ParamValues {
  return Object.fromEntries(
    params.map((p) => [
      p.name,
      p.default === null || p.default === undefined ? "" : String(p.default),
    ])
  )
}

export function visible(p: ParamSpec, values: ParamValues): boolean {
  return Object.entries(p.show_when ?? {}).every(([k, allowed]) =>
    allowed.includes(values[k] ?? "")
  )
}

export function FileField({
  id,
  value,
  onChange,
}: {
  id: string
  value: string
  onChange: (v: string) => void
}) {
  const { t } = useTranslation("studio")
  const [busy, setBusy] = React.useState(false)
  async function upload(files: File[]) {
    setBusy(true)
    try {
      onChange(await uploadModel(files))
    } catch (e) {
      failed(e, t("paramForm.uploadFailed"))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="flex gap-2">
      <Input
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={t("paramForm.placeholder")}
        className="font-mono text-xs"
      />
      <label className="inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border px-3 text-xs hover:bg-muted">
        {busy ? <Spinner /> : <UploadIcon className="size-3.5" />}{" "}
        {t("paramForm.upload")}
        <input
          type="file"
          className="sr-only"
          multiple
          accept=".png,.jpg,.jpeg,.webp,.gif,.glb,.gltf,.bin,.fbx,.obj,.mtl,.stl,.blend,.wav,.ogg,.pdf,.md,.txt,.bvh,.exr,.mp4,.mov,.webm"
          onChange={(e) =>
            e.target.files?.length && void upload([...e.target.files])
          }
        />
      </label>
    </div>
  )
}

/** A form drawn from a pipeline's parameters; fields appear only when their condition holds. */
export function ParamForm({
  params,
  values,
  onChange,
}: {
  params: ParamSpec[]
  values: ParamValues
  onChange: (v: ParamValues) => void
}) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {params
        .filter((p) => visible(p, values))
        .map((p) => {
          const id = `p-${p.name}`
          const value = values[p.name] ?? ""
          const set = (v: string) => onChange({ ...values, [p.name]: v })
          const wide =
            p.kind === "textarea" || p.kind === "file" || p.name === "source"
          return (
            <div
              key={p.name}
              className={
                wide
                  ? "grid gap-1.5 sm:col-span-2"
                  : "grid content-start gap-1.5"
              }
            >
              <Label htmlFor={id}>
                {p.label}
                {p.required ? " *" : ""}
              </Label>
              {p.kind === "choice" && p.choices ? (
                <Choice
                  id={id}
                  value={value}
                  choices={p.choices.map((c) => ({ value: c, label: c }))}
                  onChange={set}
                />
              ) : p.kind === "textarea" ? (
                <Textarea
                  id={id}
                  value={value}
                  onChange={(e) => set(e.target.value)}
                  rows={6}
                  className="font-mono text-xs"
                />
              ) : p.kind === "file" ? (
                <FileField id={id} value={value} onChange={set} />
              ) : p.kind === "bool" ? (
                <Switch
                  id={id}
                  checked={value === "true"}
                  onCheckedChange={(on) => set(on ? "true" : "false")}
                />
              ) : (
                <Input
                  id={id}
                  type={p.kind === "number" ? "number" : "text"}
                  step="any"
                  value={value}
                  onChange={(e) => set(e.target.value)}
                />
              )}
              {p.help ? (
                <p className="text-xs text-muted-foreground">{p.help}</p>
              ) : null}
            </div>
          )
        })}
    </div>
  )
}
