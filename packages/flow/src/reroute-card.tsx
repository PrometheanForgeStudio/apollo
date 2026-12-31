import { Handle, Position } from "@xyflow/react"

import { cn } from "@workspace/ui/lib/utils"

/** A bend in a connection: a dot with a port on each side, `in` and `out`. */
export function RerouteCard({
  tint,
  selected,
}: {
  tint: string
  selected?: boolean
}) {
  const style = { width: 11, height: 11, background: tint, borderColor: tint }
  return (
    <div
      className={cn(
        "flex h-6 w-12 items-center justify-center rounded-full border bg-card",
        selected && "border-primary ring-1 ring-primary"
      )}
    >
      <Handle id="in" type="target" position={Position.Left} style={style} />
      <span className="size-2 rounded-full" style={{ background: tint }} />
      <Handle id="out" type="source" position={Position.Right} style={style} />
    </div>
  )
}
