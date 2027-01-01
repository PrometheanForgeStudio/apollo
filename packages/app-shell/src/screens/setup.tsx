"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { useTranslation } from "react-i18next"

import { errorMessage, setCsrfToken } from "@workspace/api-client"
import { api } from "@workspace/app-shell/api"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Button } from "@workspace/ui/components/button"

import { CredentialsForm } from "@workspace/app-shell/credentials-form"

export function SetupPage() {
  const router = useRouter()
  const { t } = useTranslation("auth")
  const [step, setStep] = React.useState<"choose" | "account">("choose")

  React.useEffect(() => {
    api.GET(
      "/api/auth/status"
    ).then(({ data }) => {
      if (!data?.setup_required) router.replace("/login/")
    })
  }, [router])

  if (step === "account")
    return (
      <Card>
        <CardHeader className="text-center">
          <CardTitle className="text-xl">{t("setup.createAccount")}</CardTitle>
          <CardDescription>{t("setup.welcomeDescription")}</CardDescription>
        </CardHeader>
        <CardContent>
          <CredentialsForm
            mode="setup"
            submitLabel={t("setup.createAccount")}
            onSubmit={async (credentials) => {
              const { data, error } = await api.POST(
                "/api/auth/setup",
                { body: credentials }
              )
              if (!data) return errorMessage(error, t("setup.createFailed"))
              setCsrfToken(data.csrf_token ?? null)
              router.replace("/")
              return null
            }}
          />
        </CardContent>
      </Card>
    )

  return (
    <Card>
      <CardHeader className="text-center">
        <CardTitle className="text-xl">{t("setup.welcome")}</CardTitle>
        <CardDescription>{t("setup.welcomeDescription")}</CardDescription>
      </CardHeader>
      <CardContent>
        <Button
          onClick={() => setStep("account")}
          className="w-full"
        >
          {t("setup.createAccount")}
        </Button>
      </CardContent>
      <CardFooter>
        <p className="px-6 text-center text-sm text-balance text-muted-foreground">
          {t("setup.haveAccount")}{" "}
          <a href="/login/" className="font-medium underline underline-offset-4">
            {t("setup.signIn")}
          </a>
        </p>
      </CardFooter>
    </Card>
  )
}
