"use client"

import * as React from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"
import { Label } from "@workspace/ui/components/label"
import { Switch } from "@workspace/ui/components/switch"
import {
  Confirm,
  Muted,
  PageTitle,
  Problem,
  failed,
} from "@workspace/studio-web/ui"
import { studio, useStudio } from "@workspace/studio-web/api"
import type { Overview, PlayState } from "@/lib/studio/types"
import type { Kind } from "@/components/studio/play/outcome"
import { RunControls } from "@/components/studio/play/run-controls"
import { Shot } from "@/components/studio/play/shot"

function Play() {
  const { t } = useTranslation("studio")
  const [build, setBuild] = React.useState(useSearchParams().get("build") ?? "")
  const { data: overview } = useStudio<Overview>("/overview")
  const { data, error, reload } = useStudio<PlayState>("/play", 1000)
  const [shot, setShot] = React.useState<{
    name: string
    build: string | null
  }>()
  const [busy, setBusy] = React.useState(false)
  const [preset, setPreset] = React.useState("")
  const [installing, setInstalling] = React.useState(false)
  const [allowing, setAllowing] = React.useState(false)
  const [asking, setAsking] = React.useState<{
    kind: Kind
    version: string
  } | null>(null)
  if (!overview || !data) return <Problem error={error} />
  if (!overview.folder) return <Muted>{t("play.noFolder")}</Muted>
  if (
    !["godot", "threejs", "unreal", "unity"].includes(overview.engine?.id ?? "")
  ) {
    return <Muted>{t("play.onlyGodot")}</Muted>
  }
  // A branch can have other presets than the game.
  const presets = data.presets.map((p) => p.name)
  const chosen = presets.includes(preset) ? preset : (presets[0] ?? "")

  async function unattended(on: boolean) {
    await studio("/play/unattended", { method: "PUT", body: { on } })
    reload()
  }

  async function run(kind: Kind, confirm?: string) {
    const answer = await studio<{ confirm: string | null }>("/play", {
      method: "POST",
      body: {
        kind,
        build: build || null,
        confirm,
        preset: kind === "export" || kind === "build" ? chosen : undefined,
      },
    })
    if (answer.confirm) setAsking({ kind, version: answer.confirm })
    else setShot(undefined)
    reload()
  }

  return (
    <div className="flex flex-col gap-4">
      <Problem error={error} />
      <RunControls
        overview={overview}
        data={data}
        build={build}
        setBuild={setBuild}
        presets={presets}
        chosen={chosen}
        setPreset={setPreset}
        run={run}
        reload={reload}
        onInstall={() => setInstalling(true)}
        busy={busy}
        setBusy={setBusy}
        setShot={setShot}
      />
      <div className="grid gap-1">
        <Label>
          <Switch
            checked={data.unattended}
            onCheckedChange={(on) =>
              on ? setAllowing(true) : unattended(false).catch(failed)
            }
          />
          {t("play.unattended")}
        </Label>
        {data.unattended ? <Muted>{t("play.unattendedHint")}</Muted> : null}
        {overview.engine?.id === "threejs" ? null : (
          <Muted>{t("play.saves")}</Muted>
        )}
      </div>
      {overview.engine?.id === "unity" ? (
        <Muted>{t("play.unity")}</Muted>
      ) : null}
      {data.needs_install ? <Muted>{t("play.needsInstall")}</Muted> : null}
      {data.has_tests ? null : <Muted>{t("play.noTests")}</Muted>}
      {presets.length ? null : <Muted>{t("play.noPresets")}</Muted>}
      {data.run?.output ? (
        <p className="text-sm break-all">
          {t("play.output")} <code>{data.run.output}</code>
        </p>
      ) : null}
      {shot ? <Shot key={shot.name} {...shot} /> : null}
      {data.log ? (
        <pre
          aria-label={t("play.log")}
          tabIndex={0}
          // Reversed, so it stays at the newest line.
          className="flex max-h-[40vh] flex-col-reverse overflow-auto rounded-lg border p-3 font-mono text-xs break-words whitespace-pre-wrap"
        >
          <code>{data.log}</code>
        </pre>
      ) : null}
      {build ? (
        <Link href={`/build/?id=${build}`} className="text-sm underline">
          {t("play.review")}
        </Link>
      ) : null}
      <Confirm
        open={allowing}
        title={t("play.unattendedTitle")}
        description={t("play.unattendedHint")}
        action={t("play.unattendedAction")}
        onClose={() => setAllowing(false)}
        onConfirm={() => unattended(true)}
      />
      <Confirm
        open={installing}
        title={t("play.installTitle")}
        description={t("play.installDescription")}
        action={t("play.install")}
        onClose={() => setInstalling(false)}
        onConfirm={() => run("install")}
      />
      <Confirm
        open={!!asking}
        title={t("play.confirmTitle")}
        description={t("play.confirmDescription")}
        action={t("play.confirmAction")}
        onClose={() => setAsking(null)}
        onConfirm={() => run(asking!.kind, asking!.version)}
      />
    </div>
  )
}

export default function PlayPage() {
  const { t } = useTranslation("studio")
  return (
    <div className="flex flex-col gap-4">
      <PageTitle title={t("play.title")} description={t("play.description")} />
      <React.Suspense>
        <Play />
      </React.Suspense>
    </div>
  )
}
