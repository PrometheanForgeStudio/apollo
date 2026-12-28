import type { Attached } from "@workspace/chat/attachments"
import { args, family } from "@workspace/assistant/results"
import type { ChatMessage } from "@workspace/assistant/use-chat"
import { isSurface, isUiCall } from "@workspace/assistant/agent-ui"

/** An interface the agent asked for that can be shown: whole, or what of it has arrived. */
export const isDrawn = (part: ChatMessage["parts"][number]) =>
  isUiCall(part.name ?? "") &&
  (part.status === "done" || part.status === "streaming")

/** The chat's interfaces that can go on the canvas, oldest first. */
export const surfacesOf = (messages: ChatMessage[]) =>
  messages
    .flatMap((m) => m.parts)
    .filter((p) => isDrawn(p) && isSurface(p.args ?? ""))
    .map((p) => ({ id: p.id, call: p.args ?? "" }))

/** The parts to draw: not the plan's calls, which show above the message box, and
 * thinking from either side of one as a single block. */
function visible(parts: ChatMessage["parts"]) {
  const shown: ChatMessage["parts"] = []
  for (const part of parts) {
    if (part.name === "write_plan") continue
    const last = shown.at(-1)
    if (part.type === "thinking" && last?.type === "thinking") {
      shown[shown.length - 1] = {
        ...last,
        text: `${last.text}\n\n${part.text}`,
      }
    } else shown.push(part)
  }
  return shown
}

type Block =
  { steps: ChatMessage["parts"] } | { part: ChatMessage["parts"][number] }

/** Thinking and tool calls in a row make one chain. Text stands alone, and so does a call
 * that waits for the person: they have to see it. */
export function blocks(
  parts: ChatMessage["parts"],
  waits: (id: string) => boolean
) {
  const found: Block[] = []
  for (const part of visible(parts)) {
    const step =
      part.type === "thinking" ||
      (part.type === "tool" &&
        !waits(part.id) &&
        // What the agent shows the person is not a step on the way.
        !isDrawn(part))
    const last = found.at(-1)
    if (!step) found.push({ part })
    else if (last && "steps" in last) last.steps.push(part)
    else found.push({ steps: [part] })
  }
  return found
}

export type Part = ChatMessage["parts"][number]

export const EMPTY_PART = {
  text: "",
  id: "",
  name: "",
  args: "",
  result: null,
  status: null,
  questions: null,
  sources: null,
  steps: null,
  url: "",
  seconds: null,
  agent: "",
}

/** Tool calls of one kind in a row make one task. */
export function tasks(steps: Part[]) {
  const found: Part[][] = []
  for (const part of steps) {
    const last = found.at(-1)?.at(-1)
    if (
      part.type === "tool" &&
      last?.type === "tool" &&
      family(part.name ?? "") === family(last.name ?? "")
    )
      found.at(-1)!.push(part)
    else found.push([part])
  }
  return found
}

export const textOf = (message: ChatMessage) =>
  message.parts
    .filter((p) => p.type === "text")
    .map((p) => p.text)
    .join("\n\n")

/** The files a reply's calls wrote, each with what the call gave back. */
export function changedFiles(parts: Part[]) {
  const found = new Map<string, string>()
  for (const part of parts) {
    const given = args(part.args)
    const path = given.file_path ?? given.path
    if (
      part.status === "done" &&
      typeof path === "string" &&
      /edit|write|create_file|patch/i.test(part.name)
    )
      found.set(path, part.result ?? "")
  }
  return found
}

/** A message's files, as they can be attached again. */
export function attachedTo(message: ChatMessage): Attached[] {
  return message.parts
    .filter((p) => p.type === "file")
    .map((p, i) => {
      if (!p.url) return { name: p.name ?? "", text: p.text ?? "" }
      const [head = "", data = ""] = p.url.split(",")
      return { name: `${i + 1}`, media_type: head.slice(5, -7), data }
    })
}
