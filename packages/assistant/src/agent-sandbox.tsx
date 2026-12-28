"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { CodeIcon, PlayIcon, SquareIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { CodeViewer } from "@workspace/chat/code-viewer"

// Runs a page the agent wrote, shut off from the app, and from the network as far as a browser
// allows: WebRTC still gets out (ADR 0012).
//
// Two frames. Both are sandboxed without `allow-same-origin`, so neither can read the app, its
// cookies or its storage. The outer one holds only the policy: the inner page inherits it, and
// `frame-src 'none'` also stops the inner page from leaving for another address, which its own
// policy could not. Nothing comes back out: there is no message channel.

const POLICY = [
  "default-src 'none'",
  "script-src 'unsafe-inline'",
  "style-src 'unsafe-inline'",
  "img-src data: blob:",
  "media-src data: blob:",
  "font-src data:",
  "frame-src 'none'",
  "form-action 'none'",
  "base-uri 'none'",
].join("; ")

const attribute = (text: string) =>
  text.replaceAll("&", "&amp;").replaceAll('"', "&quot;")

// Run before the agent's page. Chromium has no policy against WebRTC, so its constructors are
// taken away; a page set on it can get them back from a frame of its own (see the ADR).
// A link to `#part` would count as leaving for the app's address, and blank the page.
const PRELUDE = `for (const name of ["RTCPeerConnection", "webkitRTCPeerConnection", "RTCDataChannel", "WebTransport"]) delete window[name]
addEventListener("click", (e) => {
  const link = e.target.closest?.('a[href^="#"]')
  if (!link) return
  e.preventDefault()
  document.getElementById(link.getAttribute("href").slice(1))?.scrollIntoView()
})`

export function sandboxDocument(page: string) {
  const inner = `<!doctype html><meta charset="utf-8"><script>${PRELUDE}</script><style>body{margin:8px;font:14px system-ui,sans-serif;color:#111;background:#fff}</style>${page}`
  return `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${POLICY}"><style>html,body,iframe{display:block;margin:0;width:100%;height:100%;border:0}</style><iframe sandbox="allow-scripts" srcdoc="${attribute(inner)}"></iframe>`
}

export function AgentSandbox({
  page,
  title,
  height,
}: {
  page: string
  title: string
  height: number
}) {
  const { t } = useTranslation("assistant")
  // Code the agent wrote runs when the person says, not because it was shown.
  const [running, setRunning] = React.useState(false)
  const [reading, setReading] = React.useState(false)
  return (
    <div className="flex flex-col items-start gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          aria-pressed={running}
          onClick={() => setRunning(!running)}
        >
          {running ? (
            <SquareIcon data-icon="inline-start" />
          ) : (
            <PlayIcon data-icon="inline-start" />
          )}
          {t(running ? "custom.stop" : "custom.run")}
        </Button>
        <Button
          variant="ghost"
          size="sm"
          aria-expanded={reading}
          onClick={() => setReading(!reading)}
        >
          <CodeIcon data-icon="inline-start" />
          {t("custom.code")}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">{t("custom.note")}</p>
      {reading && (
        <div className="max-h-80 w-full overflow-auto">
          <CodeViewer code={page} language="html" />
        </div>
      )}
      {running && (
        <iframe
          sandbox="allow-scripts"
          referrerPolicy="no-referrer"
          srcDoc={sandboxDocument(page)}
          title={title}
          className="w-full rounded-lg border bg-white"
          style={{ height }}
        />
      )}
    </div>
  )
}
