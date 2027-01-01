"use client"

import { useTranslation } from "react-i18next"
import { useModels } from "@workspace/assistant/use-models"
import { ModelSelector } from "@workspace/chat/elements/model-selector"
import { Button } from "@workspace/ui/components/button"
import { Label } from "@workspace/ui/components/label"
import type { GraphNode } from "@workspace/flow-editor/model/workflow"

/** Which model or agent runs an agent node: its `agent` and `model` settings as one choice. */
export function AgentModel({
  id,
  node,
  onChange,
}: {
  id: string
  node: GraphNode
  /** Both undefined: the default model. */
  onChange: (agent: string | undefined, model: string | undefined) => void
}) {
  const { t } = useTranslation("flowEditor")
  const { providers } = useModels()
  const { agent, model } = node.params ?? {}
  const value =
    typeof agent === "string" && typeof model === "string"
      ? { provider_id: agent, model }
      : null
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id} className="font-mono text-xs">
        model
      </Label>
      <ModelSelector
        id={id}
        variant="field"
        providers={providers}
        value={value}
        onChange={(ref) => onChange(ref.provider_id, ref.model)}
      />
      {value ? (
        <Button
          variant="outline"
          size="sm"
          className="justify-self-start"
          onClick={() => onChange(undefined, undefined)}
        >
          {t("defaultModel")}
        </Button>
      ) : null}
    </div>
  )
}
