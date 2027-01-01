"use client"

import * as React from "react"

import { Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { errorMessage } from "@workspace/api-client"
import { api, type Schemas } from "@workspace/app-shell/api"
import { refreshPlugins } from "@workspace/plugin-sdk/loader"
import { formatBytes } from "@workspace/app-shell/lib/format"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@workspace/ui/components/alert-dialog"
import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemTitle,
} from "@workspace/ui/components/item"
import { Skeleton } from "@workspace/ui/components/skeleton"
import { Spinner } from "@workspace/ui/components/spinner"
import { toast } from "@workspace/ui/components/toast"

type Installed = Schemas["InstalledPlugin"]
type Plan = Schemas["PluginPlan"]

/** What one plugin of an install is and brings. */
function Part({ part }: { part: Omit<Plan, "hash" | "also" | "missing"> }) {
  const { t } = useTranslation("settings")
  const python = part.python?.requirements ?? []
  return (
    <>
      {part.description ? <p>{part.description}</p> : null}
      <p className="text-muted-foreground">
        {part.address} · {part.ref}
      </p>
      <p className="text-muted-foreground">
        {t("plugins.details", {
          files: part.files,
          size: formatBytes(part.bytes),
          commit: part.commit.slice(0, 12),
        })}
      </p>
      {part.licence ? (
        <p>{t("plugins.licence", { licence: part.licence })}</p>
      ) : null}
      {part.server ? <p>{t("plugins.server")}</p> : null}
      {part.server?.startup ? <p>{t("plugins.restart")}</p> : null}
      {part.other?.length ? (
        <p>{t("plugins.other", { parts: part.other.join(", ") })}</p>
      ) : null}
      {python.length ? (
        <p>{t("plugins.python", { packages: python.join(", ") })}</p>
      ) : null}
      {part.installed_version ? (
        <p>{t("plugins.update", { version: part.installed_version })}</p>
      ) : null}
    </>
  )
}

/** What waits for a yes. */
type Asked =
  | { what: "install"; plan: Plan }
  | { what: "approve" | "remove"; plugin: Installed }

/** Settings → Plugins (admins only): install from a Git address, approve and remove. */
export function PluginsSettings() {
  const { t } = useTranslation("settings")
  const [plugins, setPlugins] = React.useState<Installed[] | null>(null)
  const [loadError, setLoadError] = React.useState<string | null>(null)
  const [looking, setLooking] = React.useState(false)
  const [asked, setAsked] = React.useState<Asked | null>(null)
  // A removed part of the app is not listed, and still runs until the app starts again.
  const [removed, setRemoved] = React.useState(false)
  const [restarting, setRestarting] = React.useState(false)

  const load = React.useCallback(async () => {
    const { data, error } = await api.GET("/api/plugins")
    if (Array.isArray(data)) {
      setPlugins(data)
      setLoadError(null)
    } else setLoadError(errorMessage(error, t("plugins.loadFailed")))
  }, [t])

  React.useEffect(() => {
    void load()
  }, [load])

  const failed = (error: unknown) =>
    toast.add({
      type: "error",
      title: t("plugins.failed"),
      description: errorMessage(error, ""),
    })

  async function restart() {
    setRestarting(true)
    const { error } = await api.POST("/api/system/restart")
    if (error) {
      setRestarting(false)
      return failed(error)
    }
    // Time for the server to stop answering, then wait for it to answer again.
    for (let tries = 0; tries < 60; tries++) {
      await new Promise((done) => setTimeout(done, 1500))
      const back = await fetch("/api/auth/status").catch(() => null)
      if (back?.ok) return window.location.reload()
    }
    setRestarting(false)
    failed(null)
  }

  async function look(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setLooking(true)
    const { data, error } = await api.POST("/api/plugins/inspect", {
      body: {
        address: String(form.get("address") ?? "").trim(),
        ref: String(form.get("ref") ?? "").trim(),
      },
    })
    setLooking(false)
    if (data) setAsked({ what: "install", plan: data })
    else failed(error)
  }

  async function yes(asked: Asked) {
    setAsked(null)
    const { error } =
      asked.what === "install"
        ? await api.POST("/api/plugins", { body: { hash: asked.plan.hash } })
        : asked.what === "approve"
          ? await api.POST("/api/plugins/{name}/approve", {
              params: { path: { name: asked.plugin.name } },
              body: { hash: asked.plugin.hash },
            })
          : await api.DELETE("/api/plugins/{name}", {
              params: { path: { name: asked.plugin.name } },
            })
    if (error) failed(error)
    else if (asked.what === "install")
      toast.add({
        type: "success",
        title: t("plugins.installed", { name: asked.plan.title }),
      })
    // What is part of the app stays until it starts again, and a removed one is not listed.
    else if (asked.what === "remove" && asked.plugin.server?.startup)
      setRemoved(true)
    await Promise.all([load(), refreshPlugins()])
  }

  const subject = asked?.what === "install" ? asked.plan : asked?.plugin
  const missing = asked?.what === "install" ? (asked.plan.missing ?? []) : []

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("plugins.title")}</CardTitle>
        <CardDescription>{t("plugins.description")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <form onSubmit={look}>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="plugin-address">
                {t("plugins.address")}
              </FieldLabel>
              <Input
                id="plugin-address"
                name="address"
                required
                placeholder="https://github.com/owner/plugin"
                autoComplete="off"
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="plugin-ref">{t("plugins.ref")}</FieldLabel>
              <Input
                id="plugin-ref"
                name="ref"
                required
                placeholder="v1.0.0"
                autoComplete="off"
              />
            </Field>
          </FieldGroup>
          <Button type="submit" className="mt-3" disabled={looking}>
            {looking ? <Spinner data-icon="inline-start" /> : null}
            {t("plugins.look")}
          </Button>
        </form>

        {removed || plugins?.some((plugin) => plugin.restart) ? (
          <Item variant="muted">
            <ItemContent>
              <ItemTitle>{t("plugins.restart")}</ItemTitle>
              <ItemDescription>{t("plugins.restartStops")}</ItemDescription>
            </ItemContent>
            <ItemActions>
              <Button size="sm" disabled={restarting} onClick={() => void restart()}>
                {restarting ? <Spinner data-icon="inline-start" /> : null}
                {t("plugins.restartNow")}
              </Button>
            </ItemActions>
          </Item>
        ) : null}

        {loadError ? (
          <p className="text-sm text-destructive">{loadError}</p>
        ) : !plugins ? (
          <Skeleton className="h-16 w-full" />
        ) : !plugins.length ? (
          <p className="text-sm text-muted-foreground">{t("plugins.empty")}</p>
        ) : (
          plugins.map((plugin) => (
            <Item key={plugin.name} variant="outline" className="flex-wrap">
              <ItemContent>
                <ItemTitle>
                  {plugin.title}
                  <Badge variant="secondary">{plugin.version}</Badge>
                  {plugin.state === "changed" ? (
                    <Badge variant="destructive">{t("plugins.changed")}</Badge>
                  ) : null}
                  {plugin.restart ? (
                    <Badge variant="outline">{t("plugins.restart")}</Badge>
                  ) : null}
                </ItemTitle>
                <ItemDescription className="break-all">
                  {plugin.address} · {plugin.ref}
                </ItemDescription>
                {plugin.error ? (
                  <p className="text-sm break-all text-destructive">
                    {t("plugins.serverFailed", { error: plugin.error })}
                  </p>
                ) : null}
              </ItemContent>
              <ItemActions>
                {plugin.state === "changed" && plugin.hash ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setAsked({ what: "approve", plugin })}
                  >
                    {t("plugins.approve")}
                  </Button>
                ) : null}
                <Button
                  variant="outline"
                  size="icon-sm"
                  onClick={() => setAsked({ what: "remove", plugin })}
                >
                  <Trash2Icon />
                  <span className="sr-only">
                    {t("plugins.remove", { name: plugin.title })}
                  </span>
                </Button>
              </ItemActions>
            </Item>
          ))
        )}
      </CardContent>

      <AlertDialog
        open={asked !== null}
        onOpenChange={(open) => !open && setAsked(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {asked?.what === "install"
                ? `${subject?.title} ${subject?.version}`
                : asked?.what === "approve"
                  ? t("plugins.approveTitle", { name: subject?.title })
                  : t("plugins.removeTitle", { name: subject?.title })}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {asked?.what === "remove"
                ? t("plugins.removeDescription")
                : t("plugins.warning")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {asked?.what === "install" ? (
            <div className="flex max-h-[50svh] flex-col gap-3 overflow-y-auto text-sm wrap-anywhere">
              <Part part={asked.plan} />
              {asked.plan.also?.length ? (
                <>
                  <p className="font-medium">{t("plugins.also")}</p>
                  {asked.plan.also.map((part) => (
                    <div key={part.name} className="flex flex-col gap-2 border-l-2 pl-3">
                      <p className="font-medium">
                        {part.title} {part.version}
                      </p>
                      <Part part={part} />
                    </div>
                  ))}
                </>
              ) : null}
              {missing.length ? (
                <p className="text-destructive">
                  {t("plugins.missing", {
                    names: missing
                      .map((m) => `${m.name} ${m.version} ${m.address ?? ""}`)
                      .join(", "),
                  })}
                </p>
              ) : null}
            </div>
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel>
              {t("cancel", { ns: "common" })}
            </AlertDialogCancel>
            <AlertDialogAction
              variant={asked?.what === "remove" ? "destructive" : "default"}
              disabled={missing.length > 0}
              onClick={() => asked && void yes(asked)}
            >
              {asked?.what === "install"
                ? t("plugins.install")
                : asked?.what === "approve"
                  ? t("plugins.approve")
                  : t("plugins.removeConfirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Card>
  )
}
