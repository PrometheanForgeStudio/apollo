import { isDrawn, type Part } from "@workspace/assistant/message-parts"
import { args, record } from "@workspace/assistant/results"

// What each `show_ui` call shows. A call may change the interface already there instead of
// sending a new one: a block with a known id takes that one's place, any other goes at the end,
// and `remove` names ids to take away. The server does the same (studio/agent_ui.py).

type Block = Record<string, unknown> & { id: string }

/** One interface the agent drew, whole. `root` is shared by it and the changes made to it. */
export type Surface = { id: string; root: string; call: string }

/** A call's list, also when the model sent it as JSON text, at times with a closing bracket
 * too many. The server does the same (studio/agent_ui.py). */
export function listed(value: unknown): unknown[] {
  if (Array.isArray(value)) return value
  if (typeof value !== "string") return []
  // What is after the last "]" or before it may be the extra brackets.
  let text = value.trim()
  while (/[\]}]$/.test(text)) {
    try {
      const found: unknown = JSON.parse(text)
      return Array.isArray(found) ? found : []
    } catch {
      text = text.slice(0, -1).trimEnd()
    }
  }
  return []
}
const idOf = (block: Record<string, unknown>) =>
  typeof block.id === "string" ? block.id : ""

/** Whether it is worth keeping beside the chat: a question alone stays in the thread. */
export const isSurface = (call: string) =>
  listed(args(call).blocks).some((b) => record(b).type !== "form")

function applied(surface: Block[], blocks: unknown[], remove: unknown[]) {
  const found = surface.filter((b) => !remove.includes(b.id))
  const given = blocks.map(record)
  const used = new Set([...found, ...given].map(idOf))
  for (const block of given) {
    let name = idOf(block)
    if (!name) {
      let number = 1
      while (used.has(`b${number}`)) number++
      name = `b${number}`
      used.add(name)
    }
    const at = found.findIndex((b) => b.id === name)
    found.splice(at < 0 ? found.length : at, 1, { ...block, id: name })
  }
  return found
}

/** The interfaces among a chat's parts, by the part's id, oldest first. */
export function surfacesOf(parts: Part[]) {
  const found = new Map<string, Surface>()
  let blocks: Block[] = []
  let root = ""
  for (const part of parts) {
    if (!isDrawn(part)) continue
    const given = args(part.args)
    const change = given.change === true && blocks.length > 0
    const whole = applied(
      change ? blocks : [],
      listed(given.blocks),
      listed(given.remove)
    )
    const call = JSON.stringify({ blocks: whole })
    const id = change ? root : part.id
    found.set(part.id, { id: part.id, root: id, call })
    if (isSurface(call)) {
      blocks = whole
      root = id
    }
  }
  return found
}
