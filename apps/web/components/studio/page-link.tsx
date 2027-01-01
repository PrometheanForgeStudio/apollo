"use client"

import * as React from "react"
import { useRouter } from "next/navigation"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { apiUrl, assetHref, currentProject, studio } from "@workspace/studio-web/api"
import { NOTIFY_KEY } from "@/lib/studio/notify"
import { tell, tellReply, type Reply } from "@workspace/studio-web/live"
import { TAB, page, report } from "@/lib/studio/page-link"

type Command = { id: number; kind: string; args: Record<string, unknown> }

/** Where this tab's count of ended chat replies stands, so none is missed or told twice. */
const REPLIES = "apollo.replies"

const wait = (ms: number) => new Promise((done) => setTimeout(done, ms))

/**
 * The page's one stream from the server. Lets agents see and drive this tab: says what it shows
 * and carries out what they ask (nothing it does changes a file; the worst it can do is turn the
 * view). Also passes on what changed, so data is loaded again (lib/studio/live).
 */
export function PageLink() {
  const router = useRouter()
  // Only an admin's page: the studio refuses everyone else.
  const admin = useAuth().user.is_admin

  React.useEffect(() => {
    if (!admin) return
    async function handle({ kind, args }: Command) {
      if (kind === "open") {
        const asset = String(args.asset)
        const version = String(args.version)
        // Already on this asset: the address may not change, so tell the page itself.
        if (page.viewer?.asset === asset) page.viewer.open(version)
        else router.push(assetHref(asset, { v: version }))
        for (let i = 0; i < 100; i++) {
          await wait(100)
          if (page.viewer?.asset === asset && page.viewer.version === version)
            return { asset, version }
        }
        throw new Error(
          "The page opened, but the model did not load. Is the window visible?"
        )
      }
      const viewer = page.viewer
      if (!viewer)
        throw new Error(
          "No model is on screen: open one first with open_model."
        )
      const here = { asset: viewer.asset, version: viewer.version }
      const { controller } = viewer
      if (kind === "shot") return { ...here, image: controller.shot() }
      if (kind === "camera") return { ...here, camera: controller.camera(args) }
      if (kind === "view") controller.look(args)
      else if (kind === "clip") controller.clip(args)
      else if (kind === "present") controller.present(args.on !== false)
      else if (kind === "compare")
        viewer.compare(String(args.against ?? ""), args.mode as "slider")
      else throw new Error(`The page does not know ${kind}`)
      await wait(150)
      return { ...here, ...page.viewer?.controller.state() }
    }

    // Each open stream takes one of the browser's few connections to the server, so a tab that
    // stays hidden gives its up and takes a new one when it shows again. With notifications on,
    // one tab per project keeps its stream, to hear of finished runs.
    let source: EventSource | null = null
    let idle: ReturnType<typeof setTimeout> | undefined
    let retry: ReturnType<typeof setTimeout> | undefined
    let keeper = false
    let release: (() => void) | undefined
    const keeps = () => keeper && localStorage.getItem(NOTIFY_KEY) === "on"
    const disconnect = () => {
      source?.close()
      source = null
      tell("lost")
    }
    const open = () => {
      clearTimeout(retry)
      const seen = sessionStorage.getItem(REPLIES)
      const after = seen ? `&replies_after=${seen}` : ""
      source = new EventSource(apiUrl(`/page/commands?tab=${TAB}${after}`))
      source.addEventListener("cursor", (event) =>
        sessionStorage.setItem(REPLIES, (event as MessageEvent).data)
      )
      source.addEventListener("reply", (event) => {
        const reply = JSON.parse((event as MessageEvent).data) as Reply
        sessionStorage.setItem(REPLIES, String(reply.number))
        tellReply(reply)
      })
      source.addEventListener("ready", () => tell("ready"))
      source.addEventListener("change", (event) => {
        const changed = JSON.parse((event as MessageEvent).data) as string[]
        tell({ changed })
      })
      source.addEventListener("error", () => {
        tell("lost")
        // The browser reconnects by itself, but not after a refusal.
        if (source?.readyState !== EventSource.CLOSED) return
        source = null
        retry = setTimeout(connect, 10_000)
      })
      source.addEventListener("command", (event) => {
        const command = JSON.parse((event as MessageEvent).data) as Command
        void handle(command)
          .catch((e: unknown) => ({
            error: e instanceof Error ? e.message : String(e),
          }))
          .then((result) =>
            studio(`/page/results/${command.id}?tab=${TAB}`, {
              method: "POST",
              body: { result },
            })
          )
          .catch(() => undefined) // the agent has stopped waiting
      })
    }
    const connect = () => {
      clearTimeout(idle)
      const hidden = document.visibilityState === "hidden"
      if (hidden)
        idle = setTimeout(() => {
          if (!keeps()) disconnect()
        }, 5 * 60_000)
      if (!source && (!hidden || keeps())) open()
    }
    connect()
    document.addEventListener("visibilitychange", connect)
    // Not there over plain HTTP from another machine: then hidden tabs all let go.
    const abort = new AbortController()
    navigator.locks
      ?.request(
        `apollo.stream.${currentProject() ?? ""}`,
        { signal: abort.signal },
        () =>
          new Promise<void>((done) => {
            keeper = true
            release = done
            connect()
          })
      )
      .catch(() => undefined) // left the page before its turn

    const used = () => report(true)
    // A hidden tab that has given up its stream stops saying it is there.
    const beat = setInterval(() => source && report(), 2000)
    window.addEventListener("focus", used)
    window.addEventListener("pointerup", used)
    report()
    return () => {
      abort.abort()
      release?.()
      disconnect()
      clearTimeout(idle)
      clearTimeout(retry)
      clearInterval(beat)
      document.removeEventListener("visibilitychange", connect)
      window.removeEventListener("focus", used)
      window.removeEventListener("pointerup", used)
    }
  }, [router, admin])

  return null
}
