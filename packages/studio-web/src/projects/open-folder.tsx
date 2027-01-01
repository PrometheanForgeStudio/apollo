"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { ArrowUpIcon, FolderIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import { Spinner } from "@workspace/ui/components/spinner"

import { useStudio } from "@workspace/studio-web/api"
import type { Folders } from "@workspace/studio-web/types/projects"
import { Muted, Problem, failed } from "@workspace/studio-web/ui"

/**
 * Chooses a folder on the server: the browser's own picker only sees this computer,
 * and never says where a folder is. Mount it only while it's open.
 */
export function FolderDialog({
  title,
  description,
  action,
  onChoose,
  onClose,
}: {
  title: string
  description: (folders: Folders | undefined) => React.ReactNode
  action: string
  onChoose: (path: string) => Promise<void>
  onClose: () => void
}) {
  const { t } = useTranslation("studioWeb")
  const [path, setPath] = React.useState("")
  const [typed, setTyped] = React.useState<string | null>(null)
  const [busy, setBusy] = React.useState(false)
  const { data, error } = useStudio<Folders>(
    `/folders${path ? `?path=${encodeURIComponent(path)}` : ""}`
  )
  const go = (to: string) => {
    setTyped(null)
    setPath(to)
  }
  return (
    <Dialog open onOpenChange={(next) => !next && !busy && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description(data)}</DialogDescription>
        </DialogHeader>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            if (typed) go(typed)
          }}
        >
          <Button
            type="button"
            size="icon"
            variant="outline"
            aria-label={t("openFolder.up")}
            disabled={!data?.parent}
            onClick={() => data?.parent && go(data.parent)}
          >
            <ArrowUpIcon />
          </Button>
          <Input
            aria-label={t("openFolder.path")}
            className="font-mono text-xs"
            value={typed ?? data?.path ?? path}
            // The first listing fills the box: text typed before it lands after the home folder.
            readOnly={!path && typed === null && !data && !error}
            onChange={(e) => setTyped(e.target.value)}
          />
        </form>
        <Problem error={error} />
        <ul className="h-64 overflow-y-auto rounded-md border p-1">
          {data?.folders.map((f) => (
            <li key={f.path}>
              <Button
                variant="ghost"
                size="sm"
                className="w-full justify-start"
                onClick={() => go(f.path)}
              >
                <FolderIcon data-icon="inline-start" />
                <span className="truncate">{f.name}</span>
              </Button>
            </li>
          ))}
          {data && !data.folders.length ? (
            <li className="p-2">
              <Muted>{t("openFolder.empty")}</Muted>
            </li>
          ) : null}
        </ul>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={busy}>
            {t("cancel", { ns: "common" })}
          </Button>
          <Button
            // What is typed but not gone to isn't what is shown: don't act on either.
            disabled={busy || !data || typed !== null}
            onClick={async () => {
              setBusy(true)
              try {
                await onChoose(data!.path)
                onClose()
              } catch (e) {
                failed(e)
              } finally {
                setBusy(false)
              }
            }}
          >
            {busy ? <Spinner data-icon="inline-start" /> : null}
            {action}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
