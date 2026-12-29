"use client"

import { useTranslation } from "react-i18next"
import { Cpu, HardDrive, MemoryStick } from "lucide-react"
import { Badge } from "@workspace/ui/components/badge"
import type { Hardware } from "@/lib/studio/types"
import { cn } from "@workspace/ui/lib/utils"

export function HardwareSummary({
  hw,
  className,
}: {
  hw: Hardware
  className?: string
}) {
  const { t } = useTranslation("studio")
  const gpus = hw.accelerators.map(
    (a) => `${a.name}${a.memory_gb ? ` · ${a.memory_gb} GB` : ""}`
  )
  return (
    <div className={cn("grid gap-2 text-sm", className)}>
      <div className="flex items-center gap-2">
        <Cpu className="size-4 text-muted-foreground" />
        {hw.cpu} · {t("panels.cores", { count: hw.cpu_count })} · {hw.os}{" "}
        {hw.os_version} ({hw.arch})
      </div>
      <div className="flex items-center gap-2">
        <MemoryStick className="size-4 text-muted-foreground" />
        {t(hw.unified_memory ? "panels.unifiedMemory" : "panels.ram", {
          size: hw.memory_gb ?? "?",
        })}
        {hw.gpu_memory_gb ? (
          <span className="text-muted-foreground">
            {t("panels.gpuMemory", { size: hw.gpu_memory_gb })}
          </span>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-xs text-muted-foreground">
          {t("panels.accelerators")}
        </span>
        {hw.accelerator_kinds.map((k) => (
          <Badge key={k} variant="outline" className="uppercase">
            {k}
          </Badge>
        ))}
        {gpus.length > 0 && (
          <span className="text-xs text-muted-foreground">
            {gpus.join(", ")}
          </span>
        )}
      </div>
      <div className="flex items-center gap-2">
        <HardDrive className="size-4 text-muted-foreground" />
        {t("panels.diskFree", { size: hw.disk_free_gb ?? "?" })}
      </div>
      {hw.notes.map((n) => (
        <p key={n} className="text-xs text-amber-600 dark:text-amber-300">
          {n}
        </p>
      ))}
    </div>
  )
}
