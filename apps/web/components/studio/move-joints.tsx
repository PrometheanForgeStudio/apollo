"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { BoneIcon, XIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"

import { studio, versionUrl } from "@workspace/studio-web/api"
import type { Run, VersionRecord } from "@/lib/studio/types"
import { Choice, Muted, failed } from "@workspace/studio-web/ui"
import { GlbView } from "@workspace/studio-web/files/file-preview"

// The model's own axes, which are also the order the pipeline reads them in.
const AXES = ["leftRight", "upDown", "forwardBack"] as const
type Point = [number, number, number]
// As typed, so that "-" or "1." on the way to a number is not wiped.
type Typed = [string, string, string]
const centimetres = (typed: Typed) => typed.map((v) => Number(v) || 0) as Point
type Bone = { name: string; point: Point }

/** Whether this version has a rig to correct. */
export const canMoveJoints = (v: VersionRecord) =>
  v.pipeline === "character-3d" &&
  Boolean(v.artifacts["rig:mesh"] && v.artifacts["rig:report"])

export function MoveJoints({
  asset,
  record,
  onStarted,
}: {
  asset: string
  record: VersionRecord
  onStarted: (run: string) => void
}) {
  const { t } = useTranslation("studio")
  const [open, setOpen] = React.useState(false)
  const [bones, setBones] = React.useState<Bone[]>([])
  const [chosen, setChosen] = React.useState("")
  const [moves, setMoves] = React.useState<Record<string, Typed>>({}) // in centimetres
  const [busy, setBusy] = React.useState(false)
  const found = React.useCallback((list: Bone[]) => {
    setBones(list)
    setChosen((name) => name || list[0]?.name || "")
  }, [])
  const mesh = record.artifacts["rig:mesh"]
  const bone = bones.find((b) => b.name === chosen)
  const typed: Typed = moves[chosen] ?? ["", "", ""]
  const marks = React.useMemo(() => {
    if (!bone) return []
    const offset = centimetres(moves[bone.name] ?? ["", "", ""])
    const at = bone.point.map((v, i) => v + offset[i]! / 100) as Point
    return [{ point: at, size: 0.015, through: true }]
  }, [bone, moves])
  if (!mesh) return null
  const moved = Object.entries(moves)
    .map(([name, value]) => [name, centimetres(value)] as const)
    .filter(([, d]) => d.some(Boolean))

  async function apply() {
    setBusy(true)
    try {
      const joints = moved
        .map(
          ([name, d]) =>
            `${name}=${d.map((v) => (v / 100).toFixed(4)).join(",")}`
        )
        .join("; ")
      const run = await studio<Run>(`/assets/${asset}/run`, {
        method: "POST",
        body: {
          pipeline: record.pipeline,
          from_version: record.version,
          params: { joint_version: record.version, joints },
        },
      })
      setOpen(false)
      setMoves({})
      onStarted(run.id)
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
        <BoneIcon data-icon="inline-start" /> {t("moveJoints.trigger")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {t("moveJoints.title", { version: record.version })}
            </DialogTitle>
            <DialogDescription>
              {t("moveJoints.description", { version: record.version })}
            </DialogDescription>
          </DialogHeader>
          <GlbView
            src={versionUrl(asset, record.version, mesh.path)}
            className="h-[50vh]"
            marks={marks}
            onBones={found}
          />
          {bones.length ? (
            <>
              <Choice
                value={chosen}
                choices={bones.map((b) => ({ value: b.name, label: b.name }))}
                onChange={setChosen}
              />
              <div className="grid gap-3 sm:grid-cols-3">
                {AXES.map((axis, i) => (
                  <Label key={axis} className="grid gap-1">
                    <span className="text-xs text-muted-foreground">
                      {t(`moveJoints.${axis}`)}
                    </span>
                    <Input
                      type="number"
                      step="0.5"
                      placeholder="0"
                      value={typed[i]}
                      onChange={(e) => {
                        const next = [...typed] as Typed
                        next[i] = e.target.value
                        setMoves((all) => ({ ...all, [chosen]: next }))
                      }}
                    />
                  </Label>
                ))}
              </div>
            </>
          ) : (
            <Muted>{t("moveJoints.reading")}</Muted>
          )}
          {moved.length ? (
            <ul className="flex flex-wrap gap-2">
              {moved.map(([name, d]) => (
                <li key={name}>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() =>
                      setMoves((all) =>
                        Object.fromEntries(
                          Object.entries(all).filter(([n]) => n !== name)
                        )
                      )
                    }
                    aria-label={t("moveJoints.putBack", { name })}
                  >
                    {name}: {d.join(", ")} cm <XIcon data-icon="inline-end" />
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <Muted>{t("moveJoints.none")}</Muted>
          )}
          <Button
            className="w-fit"
            onClick={apply}
            disabled={!moved.length || busy}
          >
            {t("moveJoints.apply")}
          </Button>
        </DialogContent>
      </Dialog>
    </>
  )
}
