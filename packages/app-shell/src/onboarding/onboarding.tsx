"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { useTranslation } from "react-i18next"

import { errorMessage } from "@workspace/api-client"
import { api } from "@workspace/app-shell/api"
import { Button } from "@workspace/ui/components/button"
import { Progress } from "@workspace/ui/components/progress"

import { useAuth } from "@workspace/app-shell/auth-provider"
import { ProvidersCard } from "@workspace/app-shell/settings/ai-settings"
import { AppearanceForm } from "@workspace/app-shell/settings/appearance-form"
import { LanguageCard } from "@workspace/app-shell/settings/language-card"
import { APP } from "@workspace/app-shell/app"

const STEPS = [
  { id: "language", content: <LanguageCard /> },
  { id: "appearance", content: <AppearanceForm /> },
  ...(APP.features.includes("assistant")
    ? [
        {
          id: "assistant",
          content: <ProvidersCard onChanged={() => {}} />,
        },
      ]
    : []),
] as const

export function Onboarding() {
  const { t } = useTranslation("settings")
  const { user } = useAuth()
  const router = useRouter()
  const [step, setStep] = React.useState(0)
  const [error, setError] = React.useState<string | null>(null)

  if (!user.is_admin) return <p>{t("onboarding.adminOnly")}</p>

  const current = STEPS[step]!
  const last = step === STEPS.length - 1

  async function finish() {
    const { error } = await api.PUT("/api/onboarding", {
      body: { completed: true },
    })
    if (error) setError(errorMessage(error))
    else router.replace("/")
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4">
      <div className="flex flex-col gap-2">
        <h2 className="font-heading text-xl font-bold">
          {t("onboarding.title")}
        </h2>
        <p className="text-muted-foreground">
          {t("onboarding.step", { step: step + 1, total: STEPS.length })}
        </p>
        <Progress value={((step + 1) / STEPS.length) * 100} />
      </div>
      <div key={current.id}>{current.content}</div>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <div className="flex flex-wrap justify-between gap-2">
        <Button variant="ghost" onClick={() => void finish()}>
          {t("onboarding.skip")}
        </Button>
        <div className="flex gap-2">
          {step > 0 && (
            <Button variant="outline" onClick={() => setStep(step - 1)}>
              {t("onboarding.back")}
            </Button>
          )}
          <Button onClick={() => (last ? void finish() : setStep(step + 1))}>
            {last ? t("onboarding.finish") : t("onboarding.next")}
          </Button>
        </div>
      </div>
    </div>
  )
}
