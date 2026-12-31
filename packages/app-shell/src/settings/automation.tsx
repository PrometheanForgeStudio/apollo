"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { PlayIcon, Trash2Icon } from "lucide-react"

import { errorMessage } from "@workspace/api-client"
import { api, type Schemas } from "@workspace/app-shell/api"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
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
import { Input } from "@workspace/ui/components/input"
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@workspace/ui/components/item"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@workspace/ui/components/select"
import { Switch } from "@workspace/ui/components/switch"
import { Textarea } from "@workspace/ui/components/textarea"

import { useAuth } from "@workspace/app-shell/auth-provider"

type Trigger = Schemas["TriggerOut"]

export function Automation() {
  const { t, i18n } = useTranslation("settings")
  const { user } = useAuth()
  const [triggers, setTriggers] = React.useState<Trigger[]>([])
  const [actions, setActions] = React.useState<Schemas["ActionOut"][]>([])
  const [error, setError] = React.useState<string | null>(null)
  const [webhook, setWebhook] = React.useState<string | null>(null)
  const [name, setName] = React.useState("")
  const [action, setAction] = React.useState("")
  const [prompt, setPrompt] = React.useState("")
  const [when, setWhen] = React.useState("schedule")
  const [cron, setCron] = React.useState("0 3 * * *")

  const load = React.useCallback(async () => {
    const { data } = await api.GET("/api/automation")
    setTriggers(data ?? [])
  }, [])

  React.useEffect(() => {
    if (!user.is_admin) return
    void load()
    void api.GET("/api/automation/actions").then(({ data }) => {
      setActions(data ?? [])
      setAction(data?.[0]?.id ?? "")
    })
  }, [load, user.is_admin])

  // While something runs, look again for how it ended.
  React.useEffect(() => {
    if (!triggers.some((x) => x.last_status === "running")) return
    const timer = setTimeout(() => void load(), 2000)
    return () => clearTimeout(timer)
  }, [triggers, load])

  if (!user.is_admin) return <p>{t("automation.adminOnly")}</p>

  const actionName = (id: string) =>
    id === "check_for_updates"
      ? t("automation.actions.check_for_updates")
      : id === "ask_assistant"
        ? t("automation.actions.ask_assistant")
        : id
  const needsPrompt = actions.find((a) => a.id === action)?.needs_prompt
  const whens = [
    { value: "schedule", label: t("automation.schedule") },
    { value: "webhook", label: t("automation.webhook") },
  ]

  async function done(failure: unknown) {
    setError(failure ? errorMessage(failure) : null)
    await load()
  }

  async function create(e: React.FormEvent) {
    e.preventDefault()
    setWebhook(null)
    const { data, error } = await api.POST("/api/automation", {
      body: {
        name,
        action,
        prompt: needsPrompt ? prompt : "",
        cron: when === "schedule" ? cron : null,
      },
    })
    if (data) {
      setName("")
      setPrompt("")
      if (data.webhook_path) {
        setWebhook(window.location.origin + data.webhook_path)
      }
    }
    await done(error)
  }

  const path = (id: number) => ({ params: { path: { trigger_id: id } } })

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("automation.title")}</CardTitle>
        <CardDescription>{t("automation.description")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <ItemGroup className="gap-2">
          {triggers.map((x) => (
            <Item key={x.id} variant="outline" size="sm">
              <ItemContent>
                <ItemTitle>{x.name}</ItemTitle>
                <ItemDescription>
                  {actionName(x.action)}
                  {" · "}
                  {x.cron ?? t("automation.webhook")}
                  {x.last_status && (
                    <>
                      {" · "}
                      {t(`automation.status.${x.last_status}`)}
                      {x.last_run_at &&
                        ` (${new Date(x.last_run_at).toLocaleString(i18n.language)})`}
                      {x.last_error && `: ${x.last_error}`}
                    </>
                  )}
                </ItemDescription>
              </ItemContent>
              <ItemActions>
                <Switch
                  aria-label={t("automation.enabled", { name: x.name })}
                  checked={x.enabled}
                  onCheckedChange={(enabled) =>
                    void api
                      .PATCH("/api/automation/{trigger_id}", {
                        ...path(x.id),
                        body: { enabled },
                      })
                      .then(({ error }) => done(error))
                  }
                />
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={t("automation.run", { name: x.name })}
                  onClick={() =>
                    void api
                      .POST("/api/automation/{trigger_id}/run", path(x.id))
                      .then(({ error }) => done(error))
                  }
                >
                  <PlayIcon />
                </Button>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={t("automation.remove", { name: x.name })}
                  onClick={() =>
                    void api
                      .DELETE("/api/automation/{trigger_id}", path(x.id))
                      .then(({ error }) => done(error))
                  }
                >
                  <Trash2Icon />
                </Button>
              </ItemActions>
            </Item>
          ))}
        </ItemGroup>
        {webhook && (
          <Field>
            <FieldLabel htmlFor="webhook-url">
              {t("automation.copyNow")}
            </FieldLabel>
            <Input
              id="webhook-url"
              readOnly
              value={webhook}
              className="font-mono"
              onFocus={(e) => e.target.select()}
            />
          </Field>
        )}
        <form onSubmit={(e) => void create(e)}>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="trigger-name">
                {t("automation.name")}
              </FieldLabel>
              <Input
                id="trigger-name"
                value={name}
                required
                maxLength={64}
                onChange={(e) => setName(e.target.value)}
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="trigger-action">
                {t("automation.action")}
              </FieldLabel>
              <Select
                items={actions.map((a) => ({
                  value: a.id,
                  label: actionName(a.id),
                }))}
                value={action}
                onValueChange={(v) => setAction(String(v))}
              >
                <SelectTrigger id="trigger-action" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {actions.map((a) => (
                    <SelectItem key={a.id} value={a.id}>
                      {actionName(a.id)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
            {needsPrompt && (
              <Field>
                <FieldLabel htmlFor="trigger-prompt">
                  {t("automation.prompt")}
                </FieldLabel>
                <Textarea
                  id="trigger-prompt"
                  value={prompt}
                  required
                  onChange={(e) => setPrompt(e.target.value)}
                />
                <FieldDescription>
                  {t("automation.promptHelp")}
                </FieldDescription>
              </Field>
            )}
            <Field>
              <FieldLabel htmlFor="trigger-when">
                {t("automation.when")}
              </FieldLabel>
              <Select
                items={whens}
                value={when}
                onValueChange={(v) => setWhen(String(v))}
              >
                <SelectTrigger id="trigger-when" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {whens.map((w) => (
                    <SelectItem key={w.value} value={w.value}>
                      {w.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
            {when === "schedule" && (
              <Field>
                <FieldLabel htmlFor="trigger-cron">
                  {t("automation.cron")}
                </FieldLabel>
                <Input
                  id="trigger-cron"
                  value={cron}
                  required
                  className="font-mono"
                  onChange={(e) => setCron(e.target.value)}
                />
                <FieldDescription>{t("automation.cronHelp")}</FieldDescription>
              </Field>
            )}
            {error && <p className="text-sm text-destructive">{error}</p>}
            <Button type="submit" className="self-start">
              {t("automation.create")}
            </Button>
          </FieldGroup>
        </form>
      </CardContent>
    </Card>
  )
}
