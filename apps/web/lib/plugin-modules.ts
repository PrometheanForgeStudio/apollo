/**
 * What of `studio-web` a plugin's pages may import, so that they are drawn with the app's own
 * copy, and what this app tells those pages. A plugin names the modules in `web.shared`.
 * Pages move into plugins from here, and `studio-web` follows when the last one has.
 */
import { share } from "@workspace/plugin-sdk/shared"
import * as Api from "@workspace/studio-web/api"
import * as Graph from "@workspace/flow-editor/model/workflow"
import * as Upload from "@workspace/studio-web/upload"
import * as Badges from "@workspace/studio-web/assets/badges"
import * as Files from "@workspace/studio-web/files/files-page"
import * as PageOptions from "@workspace/studio-web/page-options"
import * as Reviews from "@workspace/studio-web/reviews/reviews"
import * as Progress from "@workspace/studio-web/runs/progress"
import * as Ui from "@workspace/studio-web/ui"

import { downloadListing } from "@/components/studio/gates"

PageOptions.setPageOptions({
  files: {
    roots: [
      "source-assets",
      "docs",
      "tools/manifests",
      "unreal/game/Saved/Screenshots",
    ],
  },
  reviews: { evidence: downloadListing },
})

share("@workspace/studio-web/api", Api)
share("@workspace/flow-editor/model/workflow", Graph)
share("@workspace/studio-web/upload", Upload)
share("@workspace/studio-web/assets/badges", Badges)
share("@workspace/studio-web/files/files-page", Files)
share("@workspace/studio-web/page-options", PageOptions)
share("@workspace/studio-web/reviews/reviews", Reviews)
share("@workspace/studio-web/runs/progress", Progress)
share("@workspace/studio-web/ui", Ui)
