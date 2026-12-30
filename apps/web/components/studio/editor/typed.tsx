"use client"

import * as React from "react"
import "@xyflow/react/dist/style.css"
import { Input } from "@workspace/ui/components/input"
import { Textarea } from "@workspace/ui/components/textarea"

/** A setting that is typed: kept when the field is left, so it is one step to undo. */
export function Typed({
  id,
  type,
  value,
  placeholder,
  label,
  onCommit,
}: {
  id: string
  /** `lines` keeps line breaks, which a one-line field would drop. */
  type: "text" | "number" | "lines"
  value: string
  placeholder: string
  /** For a field with no label of its own on screen. */
  label?: string
  onCommit: (value: string) => void
}) {
  // Only what was typed is kept: a field may show a value differently from how it was written.
  const edited = React.useRef(false)
  const field = {
    id,
    defaultValue: value,
    placeholder,
    "aria-label": label,
    onChange: () => {
      edited.current = true
    },
    onBlur: (e: React.FocusEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      if (edited.current && e.target.value !== value) onCommit(e.target.value)
      edited.current = false
    },
  }
  // Undo changes the value underneath: the key starts the field over from it.
  return type === "lines" ? (
    <Textarea
      key={value}
      {...field}
      className="nowheel max-h-48 font-mono text-xs"
    />
  ) : (
    <Input
      key={value}
      type={type}
      {...field}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
    />
  )
}
