/**
 * What an app tells the pages a plugin draws, such as which folders its Files page shows.
 * The app sets it before any plugin script loads; a page reads it as it draws.
 */
import type { Evidence } from "@workspace/studio-web/reviews/gates"

export type PageOptions = {
  /** The project folders the Files page shows. */
  files: { roots: string[] }
  /** What a download waiting for approval shows to be read. */
  reviews: { evidence: Evidence }
}

let options: PageOptions = {
  files: { roots: ["source-assets", "docs"] },
  reviews: { evidence: () => null },
}

export function setPageOptions(next: PageOptions) {
  options = next
}

export function pageOptions() {
  return options
}
