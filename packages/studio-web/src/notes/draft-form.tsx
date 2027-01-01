"use client"

import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Textarea } from "@workspace/ui/components/textarea"
import { Muted } from "@workspace/studio-web/ui"
import type { Draft } from "@workspace/studio-web/types/reviews"

export function DraftForm({
  draft,
  onDraft,
  addNote,
  busy,
}: {
  draft: Draft
  onDraft: (draft: Draft | null) => void
  addNote: (draft: Draft) => Promise<void>
  busy: boolean
}) {
  const { t } = useTranslation("studioWeb")
  const { t: common } = useTranslation("common")
  return (
    <form
      className="grid gap-2"
      onSubmit={async (e) => {
        e.preventDefault()
        await addNote(draft)
      }}
    >
      <Textarea
        autoFocus
        value={draft.text}
        onChange={(e) => onDraft({ ...draft, text: e.target.value })}
        placeholder={t("changeNotes.whatShouldChangeQuestion")}
        aria-label={t("changeNotes.whatShouldChange")}
      />
      <Muted>
        {draft.point ? t("changeNotes.pinned") : t("changeNotes.pin")}
      </Muted>
      <div className="flex gap-2">
        <Button type="submit" size="sm" disabled={busy || !draft.text.trim()}>
          {t("changeNotes.addTheNote")}
        </Button>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={() => onDraft(null)}
        >
          {common("cancel")}
        </Button>
      </div>
    </form>
  )
}
