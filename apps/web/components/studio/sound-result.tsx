"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { RepeatIcon, SquareIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"

import { formatBytes } from "@workspace/app-shell/lib/format"
import { versionUrl } from "@workspace/studio-web/api"
import type { VersionRecord } from "@/lib/studio/types"

/** The finished sounds of an audio version, one per processing stage. */
export const soundsOf = (v: VersionRecord | null | undefined) =>
  Object.entries(v?.artifacts ?? {})
    .filter(([key]) => /^process(-\d+)?:audio$/.test(key))
    .sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }))

/** Repeats a file sample for sample. The audio element leaves a gap when it loops, which would
 *  hide whether the loop itself is clean. */
function LoopButton({ url }: { url: string }) {
  const { t } = useTranslation("studio")
  const [playing, setPlaying] = React.useState(false)
  const [problem, setProblem] = React.useState<string>()
  const context = React.useRef<AudioContext | null>(null)

  const stop = React.useCallback(() => {
    void context.current?.close()
    context.current = null
  }, [])
  React.useEffect(() => stop, [stop])

  async function toggle() {
    if (context.current) {
      stop()
      setPlaying(false)
      return
    }
    const audio = new AudioContext()
    context.current = audio
    setPlaying(true)
    setProblem(undefined)
    try {
      const response = await fetch(url)
      if (!response.ok) throw new Error(response.statusText)
      const buffer = await audio.decodeAudioData(await response.arrayBuffer())
      if (context.current !== audio) return
      const source = audio.createBufferSource()
      source.buffer = buffer
      source.loop = true
      source.connect(audio.destination)
      source.start()
    } catch (e) {
      stop()
      setPlaying(false)
      setProblem(e instanceof Error ? e.message : String(e))
    }
  }

  return (
    <>
      <Button variant="outline" size="sm" className="w-fit" onClick={toggle}>
        {playing ? (
          <SquareIcon data-icon="inline-start" />
        ) : (
          <RepeatIcon data-icon="inline-start" />
        )}
        {playing ? t("soundResult.stop") : t("soundResult.repeat")}
      </Button>
      {problem ? (
        <p className="text-xs text-destructive">
          {t("soundResult.problem", { problem })}
        </p>
      ) : null}
    </>
  )
}

export function SoundResult({
  asset,
  record,
}: {
  asset: string
  record: VersionRecord
}) {
  const loops = record.pipeline === "music" && record.params.loop !== "no"
  return (
    <ul className="grid gap-4">
      {soundsOf(record).map(([key, a]) => {
        const url = versionUrl(asset, record.version, a.path)
        return (
          <li key={key} className="grid min-w-0 gap-2">
            <audio src={url} controls preload="metadata" className="w-full" />
            {loops ? <LoopButton url={url} /> : null}
            <span className="font-mono text-xs text-muted-foreground">
              {a.path} · {formatBytes(a.bytes)}
            </span>
          </li>
        )
      })}
    </ul>
  )
}
