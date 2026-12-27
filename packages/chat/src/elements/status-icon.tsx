import {
  CircleAlertIcon,
  CircleCheckIcon,
  LoaderCircleIcon,
  type LucideIcon,
} from "lucide-react"

export type Status = "running" | "error" | undefined

/** The icon of a trace line: spinning while it runs, else how it ended. */
export function StatusIcon({
  status,
  done: Done = CircleCheckIcon,
}: {
  status: Status
  done?: LucideIcon
}) {
  if (status === "running") return <LoaderCircleIcon className="animate-spin" />
  return status === "error" ? <CircleAlertIcon /> : <Done />
}
