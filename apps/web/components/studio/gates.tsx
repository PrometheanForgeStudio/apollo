"use client"

import {
  DecideDialog as StudioDecideDialog,
  type Evidence,
} from "@workspace/studio-web/reviews/gates"

import { MarketListing } from "./market/listing"

export {
  DecideButtons,
  type Deciding,
} from "@workspace/studio-web/reviews/gates"

/** What a waiting download is, from the marketplace it comes from. */
export const downloadListing: Evidence = (download, onRead) => (
  <MarketListing
    asset={download.asset}
    version={download.version}
    path="stages/listing/listing.json"
    onLoaded={onRead}
  />
)

export function DecideDialog(
  props: Omit<React.ComponentProps<typeof StudioDecideDialog>, "evidence">
) {
  return <StudioDecideDialog {...props} evidence={downloadListing} />
}
