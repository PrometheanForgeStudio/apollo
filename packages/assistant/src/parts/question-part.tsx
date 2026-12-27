"use client"

import { useTranslation } from "react-i18next"
import { CircleHelpIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Questionnaire,
  QuestionnaireActions,
  QuestionnaireChoice,
  QuestionnaireChoiceDescription,
  QuestionnaireChoices,
  QuestionnaireError,
  QuestionnaireInput,
  QuestionnaireItem,
  QuestionnaireNext,
  QuestionnairePrevious,
  QuestionnaireProgress,
  QuestionnaireSubmit,
  QuestionnaireTitle,
} from "@workspace/ui/components/questionnaire"

import type { Answers, ChatPart } from "@workspace/assistant/use-chat"

/** What the assistant asks before it goes on. The model writes these questions, so
 * the card says who is asking. */
export function QuestionPart({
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
  const questions = part.questions ?? []

  function answer(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    onAnswer(
      questions.map((q) => {
        const given = form.getAll(q.header).map(String)
        const offered = q.options.map((o) => o.label)
        return {
          header: q.header,
          selected: given.filter((value) => offered.includes(value)),
          // Anything that isn't one of the choices was typed.
          custom:
            given.find((value) => !offered.includes(value))?.trim() || null,
        }
      })
    )
  }

  return (
    <div className="flex w-full flex-col gap-4 rounded-lg border p-3">
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <CircleHelpIcon className="size-4 shrink-0" />
        {t("question.title")}
      </p>
      <Questionnaire
        items={questions.map((q) => ({ name: q.header, required: true }))}
        onSubmit={answer}
      >
        {questions.length > 1 && (
          <QuestionnaireProgress
            render={(props, { current, total }) => (
              <div {...props}>{t("question.progress", { current, total })}</div>
            )}
          />
        )}
        {questions.map((q) => (
          <QuestionnaireItem
            key={q.header}
            name={q.header}
            multiple={q.multi_select}
            required
          >
            <QuestionnaireTitle className="text-sm">
              {q.question}
            </QuestionnaireTitle>
            <QuestionnaireChoices>
              {q.options.map((option) => (
                <QuestionnaireChoice key={option.label} value={option.label}>
                  <span className="font-medium">{option.label}</span>
                  {option.description && (
                    <QuestionnaireChoiceDescription>
                      {option.description}
                    </QuestionnaireChoiceDescription>
                  )}
                </QuestionnaireChoice>
              ))}
              {q.custom !== false && (
                <QuestionnaireInput
                  aria-label={t("question.other")}
                  placeholder={t("question.other")}
                  maxLength={1000}
                />
              )}
            </QuestionnaireChoices>
            <QuestionnaireError>{t("question.required")}</QuestionnaireError>
          </QuestionnaireItem>
        ))}
        <QuestionnaireActions>
          <QuestionnairePrevious size="sm">
            {t("question.previous")}
          </QuestionnairePrevious>
          {/* Skips the whole card, where QuestionnaireSkip skips one question. */}
          <Button
            type="button"
            size="sm"
            variant={choice === null ? "secondary" : "ghost"}
            aria-pressed={choice === null}
            className="col-start-2 row-start-1"
            onClick={() => onAnswer(null)}
          >
            {t("question.skip")}
          </Button>
          <QuestionnaireNext size="sm">{t("question.next")}</QuestionnaireNext>
          <QuestionnaireSubmit size="sm">
            {t("question.answer")}
          </QuestionnaireSubmit>
        </QuestionnaireActions>
      </Questionnaire>
    </div>
  )
}
