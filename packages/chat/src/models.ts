import type { ModelRef, ProviderModels } from "@workspace/chat/types"

export function sameModel(a?: ModelRef | null, b?: ModelRef | null): boolean {
  return !!a && !!b && a.provider_id === b.provider_id && a.model === b.model
}

/** The model's name, or the bare id when the provider is gone. */
export function modelLabel(
  ref: ModelRef,
  providers: ProviderModels[] | null
): string {
  const provider = providers?.find((p) => p.provider_id === ref.provider_id)
  const info = provider?.models.find((m) => m.id === ref.model)
  return info?.name || ref.model
}
