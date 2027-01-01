"use client"

import * as React from "react"
import { Input } from "@workspace/ui/components/input"
import { Textarea } from "@workspace/ui/components/textarea"

/** A field saved when it is left, if it changed. */
export function Field({
  value,
  save,
  multiline,
  ...props
}: {
  value: string
  save: (value: string) => Promise<boolean>
  multiline?: boolean
  "aria-label": string
  maxLength: number
}) {
  const [text, setText] = React.useState<string | null>(null)
  const shared = {
    ...props,
    placeholder: props["aria-label"],
    value: text ?? value,
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setText(e.target.value),
    onBlur: async () => {
      if (text === null) return
      if (text === value || (await save(text))) setText(null)
    },
  }
  return multiline ? (
    <Textarea {...shared} className="min-h-24" />
  ) : (
    <Input {...shared} />
  )
}
