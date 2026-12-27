import * as React from "react"

// Colour for comments, strings, numbers and keywords, a line at a time: enough to read a
// script or a result by, without a highlighting library. A string over several lines is only
// coloured where its quotes are.

const WORDS = {
  python:
    "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield",
  script:
    "async await break case catch class const continue default else export extends false finally for from function if import in interface let new null of return switch this throw true try type typeof undefined var while yield",
  json: "true false null",
  shell:
    "case do done elif else esac exit export fi for function if in then while",
}

const LANGUAGES: Record<string, keyof typeof WORDS> = {
  py: "python",
  python: "python",
  js: "script",
  jsx: "script",
  ts: "script",
  tsx: "script",
  javascript: "script",
  typescript: "script",
  json: "json",
  sh: "shell",
  bash: "shell",
  zsh: "shell",
  shell: "shell",
}

const COLOURS = [
  "text-muted-foreground italic",
  "text-emerald-700 dark:text-emerald-400",
  "text-amber-700 dark:text-amber-400",
  "text-violet-700 dark:text-violet-400",
]

export const knows = (language?: string) =>
  !!language && language.toLowerCase() in LANGUAGES

export function highlight(line: string, language: string): React.ReactNode {
  const kind = LANGUAGES[language.toLowerCase()]
  if (!kind) return line
  const comment =
    kind === "python" || kind === "shell"
      ? "#.*"
      : kind === "script"
        ? "\\/\\/.*"
        : "(?!)"
  // Comment, string, number, keyword: one group each, tried in that order.
  const tokens = new RegExp(
    `(${comment})|("(?:[^"\\\\]|\\\\.)*"|'(?:[^'\\\\]|\\\\.)*')|\\b(\\d+(?:\\.\\d+)?)\\b|\\b(${WORDS[kind].split(" ").join("|")})\\b`,
    "g"
  )
  const found: React.ReactNode[] = []
  let done = 0
  for (const match of line.matchAll(tokens)) {
    found.push(line.slice(done, match.index))
    found.push(
      <span
        key={match.index}
        className={COLOURS[match.slice(1).findIndex((g) => g !== undefined)]}
      >
        {match[0]}
      </span>
    )
    done = match.index + match[0].length
  }
  found.push(line.slice(done))
  return found
}
