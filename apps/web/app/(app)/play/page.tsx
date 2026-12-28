"use client"

import * as React from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useTranslation } from "react-i18next"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Label } from "@workspace/ui/components/label"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Spinner } from "@workspace/ui/components/spinner"
import { Switch } from "@workspace/ui/components/switch"

import {
  Confirm,
  Muted,
  PageTitle,
  Problem,
  done,
  failed,
} from "@/components/studio/common"
import { apiUrl, studio, useStudio } from "@/lib/studio/api"
import type { Overview, PlayState, Task } from "@/lib/studio/types"

type Pin = { x: number; y: number }
type Kind = NonNullable<PlayState["run"]>["kind"]

/** A picture of the running game: click a spot, say what is wrong. */
function Shot({ name, build }: { name: string; build: string | null }) {
  const { t } = useTranslation("studio")
  const [pin, setPin] = React.useState<Pin | null>(null)
  const [text, setText] = React.useState("")
  const [saved, setSaved] = React.useState<{ href: string; label: string }>()
  return (
    <div className="grid gap-2">
      <button
        type="button"
        className="relative w-fit cursor-crosshair"
        aria-label={t("play.pin")}
        onClick={(e) => {
          const box = e.currentTarget.getBoundingClientRect()
          // From the keyboard there is no spot: take the middle.
          setPin(
            e.detail
              ? {
                  x: (e.clientX - box.left) / box.width,
                  y: (e.clientY - box.top) / box.height,
                }
              : { x: 0.5, y: 0.5 }
          )
          setSaved(undefined)
        }}
      >
        {/* A file from the server: next/image does nothing for a static export. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={apiUrl(`/play/shots/${name}`)}
          alt={t("play.shot")}
          className="max-h-[60vh] max-w-full rounded-lg border"
        />
        {pin ? (
          <span
            className="absolute size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-background bg-destructive"
            style={{ left: `${pin.x * 100}%`, top: `${pin.y * 100}%` }}
          />
        ) : null}
      </button>
      {pin ? (
        <form
          className="flex gap-2"
          onSubmit={async (e) => {
            e.preventDefault()
            try {
              const made = await studio<{
                task: Task
                conversation_id: string | null
                path: string
              }>("/play/notes", {
                method: "POST",
                body: { shot: name, ...pin, text, build },
              })
              const ask = t("play.noteAsk", {
                text: text.trim(),
                path: made.path,
                x: Math.round(pin.x * 100),
                y: Math.round(pin.y * 100),
              })
              setSaved(
                made.conversation_id
                  ? {
                      href: `/assistant/?${new URLSearchParams({ chat: made.conversation_id, ask })}`,
                      label: t("play.tellAgent"),
                    }
                  : { href: "/", label: t("play.seeTasks") }
              )
              done(t("play.noted"))
              setText("")
              setPin(null)
            } catch (err) {
              failed(err)
            }
          }}
        >
          <Input
            autoFocus
            aria-label={t("play.note")}
            placeholder={t("play.note")}
            value={text}
            maxLength={2000}
            onChange={(e) => setText(e.target.value)}
          />
          <Button type="submit" variant="outline" disabled={!text.trim()}>
            {t("play.save")}
          </Button>
        </form>
      ) : (
        <Muted>{t("play.pinHint")}</Muted>
      )}
      {saved ? (
        // A full load: the assistant reads the address as it starts.
        <a href={saved.href} className="text-sm underline">
          {saved.label}
        </a>
      ) : null}
    </div>
  )
}

/** The message for how a run stands. */
function outcome({ kind, running, exit_code }: NonNullable<PlayState["run"]>) {
  if (running) return "play.running"
  if (kind === "game" || exit_code === null) return "play.stopped"
  if (kind === "tests") return exit_code ? "play.failed" : "play.passed"
  if (kind === "build") {
    return exit_code ? "play.buildFailed" : "play.buildPassed"
  }
  if (kind === "script") {
    return exit_code ? "play.scriptFailed" : "play.scriptRan"
  }
  if (kind === "simulate") {
    return exit_code ? "play.simulationFailed" : "play.simulated"
  }
  if (kind === "install") {
    return exit_code ? "play.installFailed" : "play.installed"
  }
  return exit_code ? "play.exportFailed" : "play.exported"
}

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
  const branches = overview.tasks.filter((task) => task.build)
  const running = data.run?.running
  const game =
    running && (data.run?.kind === "game" || data.run?.kind === "build")
  // Unity's "Run" already builds and plays; Unreal builds can't be played here.
  const playsBuilds = ["godot", "threejs"].includes(overview.engine?.id ?? "")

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
      <div className="flex flex-wrap items-center gap-2">
        <NativeSelect
          aria-label={t("play.what")}
          value={build}
          disabled={data.busy}
          onChange={(e) => setBuild(e.target.value)}
        >
          <NativeSelectOption value="">{t("play.game")}</NativeSelectOption>
          {branches.map((task) => (
            <NativeSelectOption key={task.build} value={task.build!}>
              {t("play.branchOf", { title: task.title })}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        {data.busy ? (
          <Button
            variant="destructive"
            onClick={() =>
              studio("/play/stop", { method: "POST" }).then(reload, failed)
            }
          >
            {t("play.stop")}
          </Button>
        ) : data.needs_install ? (
          <Button onClick={() => setInstalling(true)}>
            {t("play.install")}
          </Button>
        ) : (
          <>
            <Button onClick={() => run("game").catch(failed)}>
              {t("play.run")}
            </Button>
            {data.has_tests ? (
              <Button
                variant="outline"
                onClick={() => run("tests").catch(failed)}
              >
                {t("play.tests")}
              </Button>
            ) : null}
            {data.has_simulation ? (
              <Button
                variant="outline"
                onClick={() => run("simulate").catch(failed)}
              >
                {t("play.simulate")}
              </Button>
            ) : null}
            {chosen ? (
              <>
                <NativeSelect
                  aria-label={t("play.preset")}
                  value={chosen}
                  onChange={(e) => setPreset(e.target.value)}
                >
                  {presets.map((name) => (
                    <NativeSelectOption key={name} value={name}>
                      {name}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
                <Button
                  variant="outline"
                  onClick={() => run("export").catch(failed)}
                >
                  {t("play.export")}
                </Button>
                {playsBuilds ? (
                  <Button
                    variant="outline"
                    onClick={() => run("build").catch(failed)}
                  >
                    {t("play.playBuild")}
                  </Button>
                ) : null}
              </>
            ) : null}
          </>
        )}
        <Button
          variant="outline"
          disabled={!game || busy}
          onClick={async () => {
            setBusy(true)
            try {
              setShot(await studio("/play/shots", { method: "POST" }))
            } catch (e) {
              failed(e)
            } finally {
              setBusy(false)
            }
          }}
        >
          {busy ? <Spinner data-icon="inline-start" /> : null}
          {t("play.screenshot")}
        </Button>
        {data.run ? (
          <Badge variant={data.errors ? "destructive" : "outline"}>
            {t(outcome(data.run))}
            {data.errors
              ? ` · ${t("play.errors", { count: data.errors })}`
              : ""}
          </Badge>
        ) : null}
      </div>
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
