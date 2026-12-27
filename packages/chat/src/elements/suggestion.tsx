"use client"

import { Button } from "@workspace/ui/components/button"

/** Short prompts you can send in one click. */
export function Suggestions({
  items,
  disabled,
  onPick,
}: {
  items: { label: string; message: string }[]
  disabled?: boolean
  onPick: (message: string) => void
}) {
  return (
    <div className="scrollbar-none flex scroll-fade-x gap-2 overflow-x-auto overscroll-x-contain">
      {items.map((item, i) => (
        <Button
          key={i}
          variant="outline"
          size="sm"
          className="shrink-0"
          // What it sends, which the label may not say.
          title={item.message}
          disabled={disabled}
          onClick={() => onPick(item.message)}
        >
          {item.label}
        </Button>
      ))}
    </div>
  )
}
