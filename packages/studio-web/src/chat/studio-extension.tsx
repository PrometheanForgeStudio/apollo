"use client"

import * as React from "react"
import { usePathname } from "next/navigation"
import { useTranslation } from "react-i18next"
import { BoxIcon } from "lucide-react"

import type {
  AssistantExtension,
  ChatContext,
} from "@workspace/assistant/extension"
import { args, record } from "@workspace/assistant/results"
import type { ChatPart } from "@workspace/assistant/use-chat"
import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"

import { VersionFile, VersionFiles } from "@workspace/studio-web/files/version-files"
import { FileGrid } from "@workspace/studio-web/files/file-preview"
import { useStudio, versionUrl } from "@workspace/studio-web/api"
import { usePublishedContext } from "@workspace/studio-web/page-context"
import type { AssetSummary } from "@workspace/studio-web/types/assets"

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
  const { t } = useTranslation("studioWeb")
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

/** The page on screen, and the workflows and assets `@` can name. */
function useChatContext(appName: string): ChatContext {
  const { t } = useTranslation("studioWeb")
  const pathname = usePathname()
  const published = usePublishedContext()
  const { data: workflows } = useStudio<{
    workflows: { id: string; label: string }[]
  }>("/workflows", 10000)
  const { data: assets } = useStudio<{ assets: AssetSummary[] }>(
    "/assets",
    10000
  )
  return {
    current: published ?? {
      label: t("context.page", { name: pathname }),
      // The address is read when sent: it may have a query the path doesn't.
      attach: async () => ({
        name: `@page${pathname}`,
        text: `The person is on the page ${window.location.pathname}${window.location.search} of ${appName}'s web app. get_selection says more about what they see.`,
      }),
    },
    references: [
      ...(workflows?.workflows ?? []).map(({ id, label }) => ({
        name: `@${id}`,
        label,
        text: `@${id} is the project's standard workflow "${id}". Read it with read_workflow(workflow_id="${id}"), change it with edit_workflow.`,
      })),
      ...(assets?.assets ?? []).map(({ id, name }) => ({
        name: `@asset/${id}`,
        label: name,
        text: `@asset/${id} is the asset "${id}". show_asset describes it; its own workflow is read_workflow(asset_id="${id}").`,
      })),
    ],
  }
}

const text = (value: unknown) => (typeof value === "string" ? value : "")

/** A gallery block's files, from the model's text. */
const galleryOf = (files: unknown) =>
  (Array.isArray(files) ? files : []).slice(0, 48).map((file) => {
    const { asset_id, version, path, label } = record(file)
    return {
      name: text(path),
      label: text(label),
      note: `${text(asset_id)} ${text(version)}`,
      url: versionUrl(text(asset_id), text(version), text(path)),
    }
  })

/**
 * What the studio adds to the template's chat: the versions a reply made, the files the agent
 * draws, and `@` names for the project's workflows and assets. Make it once, outside a component.
 */
export const studioAssistant = (app: {
  name: string
  /** What an empty chat offers to do. */
  useSuggestions: () => string[]
}): AssistantExtension => ({
  ReplyExtras: Versions,
  useSuggestions: app.useSuggestions,
  useChatContext: () => useChatContext(app.name),
  renderFile: (block) =>
    block.type === "gallery" ? (
      <FileGrid
        files={galleryOf(block.files)}
        pageSize={12}
        // A few are there to be compared, so they are drawn larger.
        className={
          galleryOf(block.files).length < 4
            ? "grid-cols-[repeat(auto-fill,minmax(220px,1fr))]"
            : undefined
        }
      />
    ) : (
      <VersionFile
        asset={text(block.asset_id)}
        version={text(block.version)}
        path={text(block.path)}
      />
    ),
})
