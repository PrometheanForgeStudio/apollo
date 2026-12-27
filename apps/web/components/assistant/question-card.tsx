"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { CircleHelpIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"

import type { Answers, ChatPart } from "@/components/assistant/use-chat"

/** What the assistant asks before it goes on. The model writes these questions, so
 * the card says who is asking. */
export function QuestionCard({
  part,
  choice,
  onAnswer,
}: {
  part: ChatPart
  /** Set once answered or skipped (null), while other calls still wait. */
  choice?: Answers | null
  onAnswer: (answers: Answers | null) => void
}) {
  const { t } = useTranslation("assistant")
  const [selected, setSelected] = React.useState<Record<string, string[]>>({})
  const [custom, setCustom] = React.useState<Record<string, string>>({})
  const questions = part.questions ?? []
  const complete = questions.every(
    (q) => selected[q.header]?.length || custom[q.header]?.trim()
  )

  function pick(header: string, label: string, multiple: boolean) {
    const now = selected[header] ?? []
    const next = now.includes(label)
      ? now.filter((l) => l !== label)
      : multiple
        ? [...now, label]
        : [label]
    setSelected({ ...selected, [header]: next })
    setCustom({ ...custom, [header]: "" })
  }

  return (
    <form
      className="flex w-full flex-col gap-4 rounded-lg border p-3"
      onSubmit={(e) => {
        e.preventDefault()
        if (!complete) return
        onAnswer(
          questions.map((q) => ({
            header: q.header,
            selected: selected[q.header] ?? [],
            custom: custom[q.header]?.trim() || null,
          }))
        )
      }}
    >
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <CircleHelpIcon className="size-4 shrink-0" />
        {t("question.title")}
      </p>
      {questions.map((q) => (
        <fieldset key={q.header} className="flex flex-col gap-2">
          <legend className="mb-2 text-sm font-medium">{q.question}</legend>
          <div className="flex flex-wrap gap-2">
            {q.options.map((option) => {
              const on = selected[q.header]?.includes(option.label) ?? false
              return (
                <Button
                  key={option.label}
                  type="button"
                  size="sm"
                  variant={on ? "default" : "outline"}
                  aria-pressed={on}
                  title={option.description ?? undefined}
                  onClick={() => pick(q.header, option.label, q.multi_select)}
                >
                  {option.label}
                </Button>
              )
            })}
          </div>
          {q.custom !== false && (
          <Input
            aria-label={t("question.other")}
            placeholder={t("question.other")}
            maxLength={1000}
            value={custom[q.header] ?? ""}
            onChange={(e) => {
              setCustom({ ...custom, [q.header]: e.target.value })
              setSelected({ ...selected, [q.header]: [] })
            }}
          />
          )}
        </fieldset>
      ))}
      <div className="flex gap-2">
        <Button type="submit" size="sm" disabled={!complete}>
          {t("question.answer")}
        </Button>
        <Button
          type="button"
          size="sm"
          variant={choice === null ? "secondary" : "ghost"}
          aria-pressed={choice === null}
          onClick={() => onAnswer(null)}
        >
          {t("question.skip")}
        </Button>
      </div>
    </form>
  )
}
