"use client"

import { useTranslation } from "react-i18next"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Spinner } from "@workspace/ui/components/spinner"
import { failed } from "@workspace/studio-web/ui"
import { studio } from "@workspace/studio-web/api"
import type { Overview, PlayState } from "@/lib/studio/types"
import { outcome, type Kind } from "./outcome"

/** What to run and on which branch, the screenshot button and how the last run went. */
export function RunControls({
  overview,
  data,
  build,
  setBuild,
  presets,
  chosen,
  setPreset,
  run,
  reload,
  onInstall,
  busy,
  setBusy,
  setShot,
}: {
  overview: Overview
  data: PlayState
  build: string
  setBuild: (build: string) => void
  presets: string[]
  chosen: string
  setPreset: (preset: string) => void
  run: (kind: Kind) => Promise<void>
  reload: () => void
  onInstall: () => void
  busy: boolean
  setBusy: (busy: boolean) => void
  setShot: (shot: { name: string; build: string | null }) => void
}) {
  const { t } = useTranslation("studio")
  const branches = overview.tasks.filter((task) => task.build)
  const running = data.run?.running
  const game =
    running && (data.run?.kind === "game" || data.run?.kind === "build")
  // Unity's "Run" already builds and plays; Unreal builds can't be played here.
  const playsBuilds = ["godot", "threejs"].includes(overview.engine?.id ?? "")

  // The other engines are tested, simulated and exported by their command-line tools.
  const live = ["godot", "threejs", "unreal", "unity"].includes(
    overview.engine?.id ?? ""
  )

  return (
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
        <Button onClick={onInstall}>{t("play.install")}</Button>
      ) : (
        <>
          {live ? (
            <Button onClick={() => run("game").catch(failed)}>
              {t("play.run")}
            </Button>
          ) : null}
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
          {data.errors ? ` · ${t("play.errors", { count: data.errors })}` : ""}
        </Badge>
      ) : null}
    </div>
  )
}
