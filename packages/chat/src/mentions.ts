// `@name` in a message: what it names goes along with it.

type Named = { name: string; text: string }

/** The `@…` being typed just before the caret. */
export function typing(text: string, caret: number) {
  const found = /(?:^|\s)(@[\w./-]*)$/.exec(text.slice(0, caret))
  return found?.[1]
    ? { from: caret - found[1].length, query: found[1].slice(1) }
    : null
}

/** The references a message names, one of each. */
export function mentioned(text: string, references: Named[]) {
  const named = new Set(
    [...text.matchAll(/(?:^|\s)(@[\w./-]+)/g)].map((m) =>
      // A full stop after a name ends the sentence.
      m[1]!.replace(/[./-]+$/, "")
    )
  )
  return references
    .filter((r) => named.delete(r.name))
    .map(({ name, text }) => ({ name, text }))
}
