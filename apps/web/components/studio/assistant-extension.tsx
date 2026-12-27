"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { BoxIcon } from "lucide-react"

import type { AssistantExtension } from "@workspace/assistant/extension"
import { args } from "@workspace/assistant/results"
import type { ChatPart } from "@workspace/assistant/use-chat"
import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"

import { VersionFile, VersionFiles } from "@/components/studio/asset-files"

type Version = { asset: string; version: string }

/** The asset versions a reply's calls named. */
function versionsOf(parts: ChatPart[]) {
  const found = new Map<string, Version>()
  for (const part of parts) {
    const { asset_id: asset, version } = args(part.args)
    if (
      part.status === "done" &&
      typeof asset === "string" &&
      typeof version === "string" &&
      /^v\d{4}$/.test(version)
    )
      found.set(`${asset} ${version}`, { asset, version })
  }
  return [...found.values()]
}

/** To look at what a reply made, from the chat. */
function Versions({ parts }: { parts: ChatPart[] }) {
  const { t } = useTranslation("assistant")
  const [viewing, setViewing] = React.useState<Version | null>(null)
  const versions = versionsOf(parts)
  if (!versions.length) return null
  return (
    <>
      {versions.map((v) => (
        <Button
          key={`${v.asset} ${v.version}`}
          variant="outline"
          size="sm"
          className="self-start"
          onClick={() => setViewing(v)}
        >
          <BoxIcon data-icon="inline-start" />
          {t("actions.view", v)}
        </Button>
      ))}
      <Dialog
        open={!!viewing}
        onOpenChange={(open) => !open && setViewing(null)}
      >
        <DialogContent className="max-h-[95vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>{viewing?.asset}</DialogTitle>
            <DialogDescription>{viewing?.version}</DialogDescription>
          </DialogHeader>
          {viewing && <VersionFiles {...viewing} />}
        </DialogContent>
      </Dialog>
    </>
  )
}

/** What an empty chat offers to do. */
function useSuggestions() {
  const { t } = useTranslation("assistant")
  return [
    t("suggestions.make"),
    t("suggestions.latest"),
    t("suggestions.library"),
  ]
}

const text = (value: unknown) => (typeof value === "string" ? value : "")

export const studioAssistant: AssistantExtension = {
  ReplyExtras: Versions,
  useSuggestions,
  renderFile: (block) => (
    <VersionFile
      asset={text(block.asset_id)}
      version={text(block.version)}
      path={text(block.path)}
    />
  ),
}
