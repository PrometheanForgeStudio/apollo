// Who this app is. The file lives with the server so it ships in the server's package.
import app from "../../../apps/server/src/prometheus/app.json"

export const APP = {
  ...app,
  repoUrl: `https://github.com/${app.repo}`,
  envPrefix: app.slug.toUpperCase().replaceAll("-", "_"),
}
