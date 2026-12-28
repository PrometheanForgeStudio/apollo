/**
 * Keeps loaded data fresh. While the page's stream is up (components/studio/page-link.tsx) the
 * server says what changed, and only that is loaded again. Without it, data is polled.
 */

/** Set when the person turned desktop notifications on. */
export const NOTIFY_KEY = "apollo.notify"
/** With the stream up, how often to look anyway, in case a change was missed. */
const SAFETY = 60_000
/** The longest a change waits because the data was loaded just before. */
const GAP = 5000

/** News of a chat reply of the person's: it ended, or waits for them. */
export type Reply = {
  number: number
  conversation: string
  title: string
  kind: "replied" | "failed" | "waiting"
}

const repliesTo = new Set<(reply: Reply) => void>()

export function onReply(listener: (reply: Reply) => void) {
  repliesTo.add(listener)
  return () => void repliesTo.delete(listener)
}

export function tellReply(reply: Reply) {
  repliesTo.forEach((listener) => listener(reply))
}

type Message = { changed: string[] } | "ready" | "lost"

let connected = false
const listeners = new Set<(message: Message) => void>()

export function tell(message: Message) {
  // A stream that stays down says so again and again.
  if (message === "lost" && !connected) return
  if (typeof message === "string") connected = message === "ready"
  listeners.forEach((listener) => listener(message))
}

/** What a studio path is made of. None: nothing watches it, so it is only polled. */
export function topicsFor(path: string): string[] {
  const [kind, id, rest] = path.split("?")[0]!.split("/").slice(1)
  if (kind === "runs") return id ? (rest ? [] : [`run:${id}`]) : ["runs"]
  if (kind === "assets")
    return id ? [`asset:${decodeURIComponent(id)}`] : ["assets"]
  if (kind === "preview") return id === "latest" ? ["assets"] : []
  if (kind === "reviews") return ["versions"]
  if (kind === "batches") return ["batches", "versions"]
  return []
}

/**
 * Loads now and again when a topic changes, or every `every` ms without the stream. A hidden tab
 * waits until it shows, unless `hidden` and the stream is up. Returns how to stop.
 */
export function keepFresh(
  load: () => Promise<unknown>,
  every: number,
  topics: string[],
  hidden = false
) {
  let stopped = false
  let running = false
  let again = false
  let missed = false
  let started = 0
  let timer: ReturnType<typeof setTimeout> | undefined

  const schedule = (ms: number) => {
    clearTimeout(timer)
    if (!stopped) timer = setTimeout(run, ms)
  }
  // Never more often than polling did, but at once after a quiet spell.
  const soon = () => {
    if (running) again = true
    else schedule(Math.max(0, started + Math.min(every, GAP) - Date.now()))
  }
  async function run() {
    clearTimeout(timer)
    missed = document.visibilityState !== "visible" && !(hidden && connected)
    if (!missed) {
      running = true
      started = Date.now()
      await load()
      running = false
    }
    if (again) {
      again = false
      soon()
    } else schedule(connected && topics.length ? SAFETY : every)
  }

  const listener = (message: Message) => {
    if (!topics.length) return
    if (message === "lost") {
      if (!running) schedule(every)
    } else if (
      message === "ready" ||
      message.changed.some((t) => topics.includes(t))
    )
      soon()
  }
  const shown = () => {
    if (missed && document.visibilityState === "visible") soon()
  }
  listeners.add(listener)
  document.addEventListener("visibilitychange", shown)
  void run()
  return () => {
    stopped = true
    clearTimeout(timer)
    listeners.delete(listener)
    document.removeEventListener("visibilitychange", shown)
  }
}
