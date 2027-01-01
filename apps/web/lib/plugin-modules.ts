/**
 * What of `studio-web` a plugin's pages may import, so that they are drawn with the app's own
 * copy. A plugin names these in `web.shared`. Pages move into plugins from here, and
 * `studio-web` follows when the last one has.
 */
import { share } from "@workspace/plugin-sdk/shared"
import * as Api from "@workspace/studio-web/api"
import * as Badges from "@workspace/studio-web/assets/badges"
import * as Progress from "@workspace/studio-web/runs/progress"
import * as Ui from "@workspace/studio-web/ui"

share("@workspace/studio-web/api", Api)
share("@workspace/studio-web/assets/badges", Badges)
share("@workspace/studio-web/runs/progress", Progress)
share("@workspace/studio-web/ui", Ui)
