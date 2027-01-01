"use client"

import { type Deciding } from "@/components/studio/gates"
import { AssetDetails } from "@/components/studio/meant"
import { Variants } from "@/components/studio/variants"
import { ChangeNotes } from "@workspace/studio-web/notes/change-notes"
import type { Draft } from "@workspace/studio-web/types/reviews"
import { AfterShot } from "@/components/studio/note-after-shot"
import { versionUrl } from "@workspace/studio-web/api"
import type {
  AssetDetail,
  Note,
  PlanRow,
  VersionRecord,
} from "@/lib/studio/types"
import { PendingApprovals } from "./pending-approvals"
import { StagesCard } from "./stages-card"
import type { mainGlb } from "./utils"

/** Decisions, notes, variations and stages: what sits beside the result. */
export function SideColumn({
  id,
  version,
  asset,
  rec,
  glb,
  status,
  running,
  pending,
  notes,
  reloadNotes,
  draft,
  setDraft,
  setPicked,
  setAgainst,
  setRun,
  setGate,
  setRunFrom,
  reload,
  onOpenFile,
}: {
  id: string
  version: string
  asset: AssetDetail
  rec: VersionRecord
  glb: ReturnType<typeof mainGlb>
  status: string
  running: boolean | undefined
  pending: VersionRecord["approvals"]
  notes: Note[] | undefined
  reloadNotes: () => void
  draft: Draft | null
  setDraft: (draft: Draft | null) => void
  setPicked: (version: string) => void
  setAgainst: (version: string) => void
  setRun: (run: string) => void
  setGate: (gate: Deciding) => void
  setRunFrom: (row: PlanRow) => void
  reload: () => void
  onOpenFile: (path: string) => void
}) {
  return (
    <div className="grid content-start gap-4">
      {pending.length ? (
        <PendingApprovals
          id={id}
          version={version}
          rec={rec}
          pending={pending}
          setGate={setGate}
        />
      ) : null}
      {glb ? (
        <ChangeNotes
          asset={id}
          request={(asset, version, notes) =>
            `Work on the open notes of asset ${asset} (version ${version}): ${notes.join(", ")}. Read them with list_notes and view_note, follow the change-asset skill, then answer each note with what you changed.`
          }
          renderAfter={(note, version) => (
            <AfterShot asset={id} note={note} version={version} />
          )}
          version={version}
          notes={notes ?? []}
          draft={draft}
          onDraft={setDraft}
          onChanged={reloadNotes}
          onCompare={(before, after) => {
            setPicked(after)
            setAgainst(before)
            setDraft(null)
          }}
        />
      ) : null}
      {glb && status === "completed" ? (
        <Variants
          key={version}
          asset={id}
          version={version}
          name={asset.name}
          src={versionUrl(id, version, glb.path)}
          onStarted={setRun}
        />
      ) : null}
      <AssetDetails key={asset.id} asset={asset} onSaved={reload} />
      <StagesCard
        rec={rec}
        running={running}
        setRunFrom={setRunFrom}
        onOpenFile={onOpenFile}
      />
    </div>
  )
}
