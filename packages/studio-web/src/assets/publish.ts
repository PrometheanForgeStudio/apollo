import type { AssetSummary } from "@workspace/studio-web/types/assets"

/** The app's button that publishes an asset's packaged version. */
export type Publish = (
  asset: AssetSummary,
  reload: () => void
) => React.ReactNode
