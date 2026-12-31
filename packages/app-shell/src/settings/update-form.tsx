"use client"

import * as React from "react"

import { CheckCircle2Icon, CopyIcon, RefreshCwIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { api, type Schemas } from "@workspace/app-shell/api"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@workspace/ui/components/field"
import { Switch } from "@workspace/ui/components/switch"
import { toast } from "@workspace/ui/components/toast"

import { copyText } from "@workspace/app-shell/lib/clipboard"

type UpdateStatus = Schemas["UpdateStatus"]

const UPDATE_COMMAND = "docker compose pull && docker compose up -d"

/** Settings → Updates: whether you are told about new releases, and when it last checked. */
export function UpdateForm() {
  const { t } = useTranslation("settings")
  const [status, setStatus] = React.useState<UpdateStatus | null>(null)
  const [checking, setChecking] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)

  async function load() {
    setError(null)
    const { data, error: err } = await api.GET(
      "/api/settings/update"
    )
    if (err) {
      setError(t("updates.readFailed"))
      return
    }
    if (data) setStatus(data)
  }

  React.useEffect(() => {
    void load()
  }, [])

  async function setEnabled(next: boolean) {
    setError(null)
    const { error: err } = await api.PUT("/api/settings/update", {
      body: { enabled: next },
    })
    if (err) {
      setError(t("updates.readFailed"))
      return
    }
    if (status) setStatus({ ...status, enabled: next })
  }

  async function check() {
    setChecking(true)
    setError(null)
    const { data, error: err } = await api.POST(
      "/api/settings/update/check"
    )
    setChecking(false)
    if (err) {
      setError(t("updates.checkFailed"))
      return
    }
    if (data) {
      setStatus(data)
      void toast.add({
        type: "success",
        title: t("updates.checked"),
      })
    }
  }

  if (!status) return null

  async function copy() {
    if (await copyText(UPDATE_COMMAND)) {
      void toast.add({ type: "success", title: t("updates.copied") })
    }
  }

  return (
    <div className="flex flex-col gap-4 md:gap-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("updates.title")}</CardTitle>
          <CardDescription>{t("updates.description")}</CardDescription>
        </CardHeader>
        <CardContent>
          <FieldGroup>
            <Field orientation="horizontal">
              <FieldLabel>{t("updates.title")}</FieldLabel>
              <Switch
                checked={status.enabled}
                onCheckedChange={setEnabled}
                aria-checked={status.enabled}
              />
            </Field>
            {!status.enabled && (
              <FieldDescription>{t("updates.noticeOff")}</FieldDescription>
            )}
          </FieldGroup>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("updates.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          <FieldGroup>
            <Field>
              <FieldLabel>{t("updates.installed")}</FieldLabel>
              <p className="text-sm">{status.installed}</p>
            </Field>
            <Field>
              <FieldLabel>{t("updates.latest")}</FieldLabel>
              <p className="text-sm">
                {status.latest ?? t("updates.unknown")}
              </p>
            </Field>
            <Field>
              <FieldLabel>{t("updates.lastChecked")}</FieldLabel>
              <p className="text-sm">
                {!status.last_checked
                  ? t("updates.never")
                  : new Date(status.last_checked).toLocaleString()}
              </p>
            </Field>
            <Field orientation="horizontal">
              <Button
                type="button"
                onClick={check}
                disabled={checking}
                variant="outline"
              >
                {checking ? (
                  <RefreshCwIcon data-icon="inline-start" className="animate-spin" />
                ) : (
                  <RefreshCwIcon data-icon="inline-start" />
                )}
                {t("updates.checkNow")}
              </Button>
            </Field>
          </FieldGroup>
        </CardContent>
        {status.latest !== null && (
          <CardAction>
            {status.update_available ? (
              <div className="flex items-center gap-2 text-sm text-foreground">
                <XIcon data-icon="inline-start" />
                {t("updates.updateAvailable")}
              </div>
            ) : (
              <div className="flex items-center gap-2 text-sm text-success-foreground">
                <CheckCircle2Icon data-icon="inline-start" />
                {t("updates.upToDate")}
              </div>
            )}
          </CardAction>
        )}
      </Card>

      {status.update_available && (
        <Card>
          <CardHeader>
            <CardTitle>{t("updates.installTitle")}</CardTitle>
            <CardDescription>{t("updates.installDescription")}</CardDescription>
          </CardHeader>
          <CardContent>
            <Field orientation="horizontal">
              <code className="min-w-0 flex-1 overflow-x-auto rounded-md bg-muted px-3 py-2 text-xs">
                {UPDATE_COMMAND}
              </code>
              <Button type="button" onClick={copy} variant="outline">
                <CopyIcon data-icon="inline-start" />
                {t("updates.copy")}
              </Button>
            </Field>
          </CardContent>
        </Card>
      )}

      {error && (
        <div className="rounded-md border border-destructive/50 bg-destructive/10 p-3 text-[12px] text-destructive">
          <XIcon data-icon="inline-start" className="mr-2 size-4 shrink-0" />
          {error}
        </div>
      )}
    </div>
  )
}
