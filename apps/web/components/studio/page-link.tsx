"use client"

import * as React from "react"
import { useRouter } from "next/navigation"

import { useAuth } from "@/components/auth-provider"
import { apiUrl, assetHref, studio } from "@/lib/studio/api"
import { TAB, page, report } from "@/lib/studio/page-link"

type Command = { id: number; kind: string; args: Record<string, unknown> }

const wait = (ms: number) => new Promise((done) => setTimeout(done, ms))

/**
 * Lets agents see and drive this tab: says what it shows and carries out what they ask.
 * Nothing it does changes a file; the worst it can do is turn the view.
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
    // stays hidden gives its up and takes a new one when it shows again.
    let source: EventSource | null = null
    let idle: ReturnType<typeof setTimeout> | undefined
    const connect = () => {
      clearTimeout(idle)
      if (document.visibilityState === "hidden") {
        idle = setTimeout(() => {
          source?.close()
          source = null
        }, 5 * 60_000)
      }
      if (source || document.visibilityState === "hidden") return
      source = new EventSource(apiUrl(`/page/commands?tab=${TAB}`))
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
    connect()
    document.addEventListener("visibilitychange", connect)

    const used = () => report(true)
    // A hidden tab that has given up its stream stops saying it is there.
    const beat = setInterval(() => source && report(), 2000)
    window.addEventListener("focus", used)
    window.addEventListener("pointerup", used)
    report()
    return () => {
      source?.close()
      clearTimeout(idle)
      clearInterval(beat)
      document.removeEventListener("visibilitychange", connect)
      window.removeEventListener("focus", used)
      window.removeEventListener("pointerup", used)
    }
  }, [router, admin])

  return null
}
