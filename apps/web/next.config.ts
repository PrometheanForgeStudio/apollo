import type { NextConfig } from "next"
import { PHASE_DEVELOPMENT_SERVER } from "next/constants"

import { APP } from "./lib/app"

// Where the server listens in development (see apps/server/README.md).
const API_DEV_ORIGIN =
  process.env[`${APP.envPrefix}_API_ORIGIN`] ??
  "http://localhost:8420"

const shared: NextConfig = {
  transpilePackages: [
    "@workspace/ui",
    "@workspace/chat",
    "@workspace/assistant",
    "@workspace/i18n",
    "@workspace/viewer",
    "@workspace/api-client",
    "@workspace/app-shell",
    "@workspace/plugin-sdk",
    "@workspace/flow",
    "@workspace/flow-editor",
    "@workspace/studio-web",
  ],
  // Every route becomes <route>/index.html, served as static files.
  trailingSlash: true,
  images: { unoptimized: true },
}

export default function config(phase: string): NextConfig {
  if (phase === PHASE_DEVELOPMENT_SERVER) {
    return {
      ...shared,
      // Otherwise trailingSlash would 381 before proxying /api calls.
      skipTrailingSlashRedirect: true,
      // gzip buffers proxied SSE until the stream ends. Dev only.
      compress: false,
      async rewrites() {
        return [
          {
            source: "/api/:path*",
            destination: `${API_DEV_ORIGIN}/api/:path*`,
          },
        ]
      },
    }
  }
  return { ...shared, output: "export" }
}
