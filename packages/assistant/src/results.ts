/** Reading what a tool was given and what it returned. All of it is untrusted text. */

import type { Check, TaskKind, Traceback } from "@workspace/chat/types"

export function json(text: string | null | undefined): unknown {
  if (!text) return undefined
  try {
    return JSON.parse(text)
  } catch {
    return undefined
  }
}

export function record(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {}
}

export const args = (text: string) => record(json(text))

/** The validation report somewhere inside a result, if there is one. */
export function checks(value: unknown, depth = 0): Check[] | null {
  if (depth > 4 || !value || typeof value !== "object") return null
  const list = (value as { checks?: unknown }).checks
  if (Array.isArray(list)) {
    const found = list.map(record).filter((c) => typeof c.status === "string")
    if (found.length)
      return found.map((c) => ({
        label: String(c.label ?? c.name ?? c.id ?? ""),
        status: String(c.status),
        severity: String(c.severity ?? "error"),
        message: String(c.message ?? ""),
      }))
  }
  for (const inner of Object.values(value)) {
    const found = checks(inner, depth + 1)
    if (found) return found
  }
  return null
}

/** A Python traceback in a result: its error and its frames. */
export function traceback(result: string | null): Traceback | null {
  if (!result?.includes("Traceback (most recent call last)")) return null
  // Inside JSON the line breaks are written out.
  const lines = result.replaceAll("\\n", "\n").split("\n")
  const start = lines.findIndex((l) => l.includes("Traceback (most recent"))
  const rest = lines.slice(start + 1)
  const error = rest.find((l) =>
    /^[A-Za-z_][\w.]*(Error|Exception|Exit|Interrupt)\b/.test(l)
  )
  return {
    error: error?.replace(/["}\]]+$/, "") ?? "Error",
    frames: rest
      .map((l) => l.trim())
      .filter((l) => l.startsWith('File "') || l.startsWith('File \\"')),
  }
}

/** The command or script a call runs, if it runs one. */
export function command(text: string): string | null {
  const given = args(text)
  const found = given.command ?? given.code
  return typeof found === "string" ? found : null
}

/** What kind of work a tool is, by its name. */
export function family(name: string): TaskKind {
  const tool = name.replace(/^mcp__.+?__/, "")
  if (/blender/i.test(name)) return "blender"
  if (/^(list|show|read|view|get|inspect|check|search|plan|studio)_/.test(tool))
    return "look"
  if (
    /^(create|run|update|add|import|export|publish|make|propose|duplicate|reply|log|project)_/.test(
      tool
    )
  )
    return "change"
  if (/^(open|set|play|compare|present)/.test(tool)) return "page"
  return "other"
}
