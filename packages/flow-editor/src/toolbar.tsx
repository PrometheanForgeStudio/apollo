"use client"

import { useTranslation } from "react-i18next"
import { PackageIcon, PlayIcon, SlidersHorizontalIcon } from "lucide-react"

import {
  FlowToolbar,
  ToolbarButton,
} from "@workspace/flow/toolbar"
import { Button } from "@workspace/ui/components/button"

/** The shared controls, with what a workflow adds: subgraphs, settings on nodes and running. */
export function EditorToolbar({
  onSubgraph,
  settings,
  onSettings,
  onRun,
  ...shared
}: Omit<React.ComponentProps<typeof FlowToolbar>, "actions" | "toggles" | "end"> & {
  /** Absent while no node is selected. */
  onSubgraph?: () => void
  /** Whether nodes show their settings. */
  settings: boolean
  onSettings: () => void
  /** Absent while the workflow cannot run. */
  onRun?: () => void
}) {
  const { t } = useTranslation("flowEditor")
  return (
    <FlowToolbar
      {...shared}
      actions={
        <ToolbarButton
          label={t("makeSubgraph")}
          onClick={onSubgraph}
          disabled={!onSubgraph}
        >
          <PackageIcon />
        </ToolbarButton>
      }
      toggles={
        <ToolbarButton
          label={t("settingsOnNodes")}
          pressed={settings}
          onClick={onSettings}
        >
          <SlidersHorizontalIcon />
        </ToolbarButton>
      }
      end={
        <Button size="sm" onClick={onRun} disabled={!onRun}>
          <PlayIcon data-icon="inline-start" /> {t("run")}
        </Button>
      }
    />
  )
}
