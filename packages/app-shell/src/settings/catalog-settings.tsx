"use client"

import * as React from "react"

import { Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { errorMessage } from "@workspace/api-client"
import { api, type Schemas } from "@workspace/app-shell/api"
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
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@workspace/ui/components/collapsible"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemTitle,
} from "@workspace/ui/components/item"
import {
  NativeSelect,
  NativeSelectOption,
} from "@workspace/ui/components/native-select"
import { Skeleton } from "@workspace/ui/components/skeleton"
import { Spinner } from "@workspace/ui/components/spinner"
import { Switch } from "@workspace/ui/components/switch"
import { toast } from "@workspace/ui/components/toast"

type Installed = Schemas["Item"]
type Plan = Schemas["Plan"]
type Entry = Schemas["Entry"]
type Suggestion = Schemas["CatalogSuggestion"]

const KINDS = ["skills", "plugins", "mcp"] as const
const EMPTY = { kind: "skills", address: "", ref: "", name: "" }

/** What waits for a yes. `off` are the entries to switch off once it is installed. */
type Asked =
  | { what: "install"; plan: Plan; off: string[] }
  | { what: "remove"; item: Installed }

const path = (item: { kind: string; name: string }) => ({
  params: { path: { kind: item.kind, name: item.name } },
})

/** One thing of an item, with whatever goes beside it. */
function EntryRow({
  entry,
  children,
}: {
  entry: Entry
  children?: React.ReactNode
}) {
  const { t } = useTranslation("settings")
  return (
    <li className="flex items-start justify-between gap-3">
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-2 font-medium">
          {entry.name}
          <Badge variant="outline">{t(`catalog.types.${entry.type}`)}</Badge>
        </p>
        {entry.description ? (
          <p className="text-muted-foreground">{entry.description}</p>
        ) : null}
      </div>
      {children}
    </li>
  )
}

/** Settings → Catalog (admins only): skills, MCP servers and plugins others wrote. */
export function CatalogSettings() {
  const { t } = useTranslation("settings")
  const [items, setItems] = React.useState<Installed[] | null>(null)
  const [suggestions, setSuggestions] = React.useState<Suggestion[]>([])
  const [loadError, setLoadError] = React.useState<string | null>(null)
  const [source, setSource] = React.useState(EMPTY)
  const [picked, setPicked] = React.useState<Suggestion | null>(null)
  const [asked, setAsked] = React.useState<Asked | null>(null)
  // One change at a time: the server keeps one looked-at item only.
  const [busy, setBusy] = React.useState<string | null>(null)
  const address = React.useRef<HTMLInputElement>(null)

  const load = React.useCallback(async () => {
    const [listed, suggested] = await Promise.all([
      api.GET("/api/catalog"),
      api.GET("/api/catalog/suggested"),
    ])
    if (Array.isArray(suggested.data)) setSuggestions(suggested.data)
    if (Array.isArray(listed.data)) {
      setItems(listed.data)
      setLoadError(null)
    } else setLoadError(errorMessage(listed.error, t("catalog.loadFailed")))
  }, [t])

  React.useEffect(() => {
    void load()
  }, [load])

  const failed = (error: unknown) =>
    toast.add({
      type: "error",
      title: t("catalog.failed"),
      description: errorMessage(error, ""),
    })

  // An app can have kinds of its own, which have no translation.
  const kindName = (kind: string) => {
    const known = KINDS.find((k) => k === kind)
    return known ? t(`catalog.kinds.${known}`) : kind
  }

  const done = (title: string) => toast.add({ type: "success", title })

  async function inspect(
    key: string,
    body: Schemas["CatalogSource"],
    off: string[]
  ) {
    setBusy(key)
    const { data, error } = await api.POST("/api/catalog/inspect", { body })
    setBusy(null)
    if (data) setAsked({ what: "install", plan: data, off })
    else failed(error)
  }

  function look(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = {
      kind: source.kind,
      address: source.address.trim(),
      ref: source.ref.trim(),
      name: source.name.trim(),
    }
    const suggested =
      picked?.kind === body.kind && picked.address === body.address
    void inspect("look", body, suggested ? (picked.off ?? []) : [])
  }

  function fill(suggestion: Suggestion) {
    setPicked(suggestion)
    setSource({
      kind: suggestion.kind,
      address: suggestion.address,
      ref: suggestion.ref,
      name: suggestion.name,
    })
    address.current?.focus()
  }

  async function yes(asked: Asked) {
    setAsked(null)
    setBusy("yes")
    if (asked.what === "remove") {
      const { error } = await api.DELETE(
        "/api/catalog/{kind}/{name}",
        path(asked.item)
      )
      if (error) failed(error)
    } else {
      const { data, error } = await api.POST("/api/catalog", {
        body: { hash: asked.plan.hash },
      })
      if (error) failed(error)
      else {
        setSource(EMPTY)
        setPicked(null)
        const switched = asked.off.length
          ? await api.PATCH("/api/catalog/{kind}/{name}", {
              ...path(data),
              body: { off: [...new Set([...data.off, ...asked.off])] },
            })
          : null
        if (switched?.error) failed(switched.error)
        else done(t("catalog.installed", { name: data.name }))
      }
    }
    await load()
    setBusy(null)
  }

  async function change(item: Installed, work: () => Promise<void>) {
    setBusy(`${item.kind}/${item.name}`)
    await work()
    await load()
    setBusy(null)
  }

  const update = (item: Installed) =>
    change(item, async () => {
      const { data, error } = await api.POST(
        "/api/catalog/{kind}/{name}/update",
        path(item)
      )
      if (!data) return void failed(error)
      toast.add({
        type: data.outcome === "failed" ? "error" : "success",
        title: t(`catalog.outcome.${data.outcome}`, { name: item.name }),
      })
    })

  const rollback = (item: Installed) =>
    change(item, async () => {
      const { error } = await api.POST(
        "/api/catalog/{kind}/{name}/rollback",
        path(item)
      )
      if (error) failed(error)
      else done(t("catalog.rolledBack", { name: item.name }))
    })

  const configure = (item: Installed, body: Schemas["CatalogSettings"]) =>
    change(item, async () => {
      const { error } = await api.PATCH("/api/catalog/{kind}/{name}", {
        ...path(item),
        body,
      })
      if (error) failed(error)
    })

  const licence = (value: string) =>
    t("catalog.licence", {
      licence: value === "unknown" ? t("catalog.unknown") : value,
    })

  const offered = suggestions.filter(
    (suggestion) =>
      !items?.some(
        (item) =>
          item.kind === suggestion.kind && item.address === suggestion.address
      )
  )

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("catalog.title")}</CardTitle>
        <CardDescription>{t("catalog.description")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <form onSubmit={look}>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="catalog-kind">{t("catalog.kind")}</FieldLabel>
              <NativeSelect
                id="catalog-kind"
                value={source.kind}
                onChange={(e) => setSource({ ...source, kind: e.target.value })}
              >
                {KINDS.map((kind) => (
                  <NativeSelectOption key={kind} value={kind}>
                    {t(`catalog.kinds.${kind}`)}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            </Field>
            <Field>
              <FieldLabel htmlFor="catalog-address">
                {t("catalog.address")}
              </FieldLabel>
              <Input
                ref={address}
                id="catalog-address"
                required
                placeholder="https://github.com/owner/skills"
                autoComplete="off"
                value={source.address}
                onChange={(e) =>
                  setSource({ ...source, address: e.target.value })
                }
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="catalog-ref">{t("catalog.ref")}</FieldLabel>
              <Input
                id="catalog-ref"
                autoComplete="off"
                value={source.ref}
                onChange={(e) => setSource({ ...source, ref: e.target.value })}
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="catalog-name">{t("catalog.name")}</FieldLabel>
              <Input
                id="catalog-name"
                autoComplete="off"
                maxLength={64}
                pattern="[a-z0-9][a-z0-9\-]*"
                value={source.name}
                onChange={(e) => setSource({ ...source, name: e.target.value })}
              />
            </Field>
          </FieldGroup>
          <Button type="submit" className="mt-3" disabled={busy !== null}>
            {busy === "look" ? <Spinner data-icon="inline-start" /> : null}
            {t("catalog.look")}
          </Button>
        </form>

        {items && offered.length ? (
          <>
            <h3 className="text-sm font-medium">{t("catalog.suggested")}</h3>
            {offered.map((suggestion) => (
              <Item
                key={`${suggestion.kind} ${suggestion.address}`}
                variant="muted"
              >
                <ItemContent>
                  <ItemTitle>
                    {suggestion.title}
                    <Badge variant="outline">
                      {kindName(suggestion.kind)}
                    </Badge>
                  </ItemTitle>
                  <ItemDescription className="break-all">
                    {suggestion.address}
                  </ItemDescription>
                </ItemContent>
                <ItemActions>
                  <Button
                    variant="outline"
                    size="sm"
                    aria-label={t("catalog.fillName", { name: suggestion.title })}
                    onClick={() => fill(suggestion)}
                  >
                    {t("catalog.fill")}
                  </Button>
                </ItemActions>
              </Item>
            ))}
          </>
        ) : null}

        {loadError ? (
          <p className="text-sm text-destructive">{loadError}</p>
        ) : !items ? (
          <Skeleton className="h-16 w-full" />
        ) : !items.length ? (
          <p className="text-sm text-muted-foreground">{t("catalog.empty")}</p>
        ) : (
          items.map((item) => {
            const key = `${item.kind}/${item.name}`
            return (
              <Item key={key} variant="outline" className="flex-wrap">
                <ItemContent>
                  <ItemTitle className="flex-wrap">
                    {item.name}
                    <Badge variant="secondary">
                      {kindName(item.kind)}
                    </Badge>
                    <Badge variant="outline">
                      {item.reviewed
                        ? t("catalog.reviewed")
                        : t("catalog.notReviewed")}
                    </Badge>
                    {item.pinned ? (
                      <Badge variant="outline">{t("catalog.pinned")}</Badge>
                    ) : null}
                    {item.state === "changed" ? (
                      <Badge variant="destructive">{t("catalog.changed")}</Badge>
                    ) : null}
                  </ItemTitle>
                  <ItemDescription className="break-all">
                    {item.address} · {item.commit.slice(0, 12)}
                  </ItemDescription>
                  <p className="text-sm text-muted-foreground">
                    {licence(item.licence)}
                  </p>
                  {item.held ? (
                    <p className="text-sm wrap-anywhere">
                      {t("catalog.held", { why: item.held.why })}
                    </p>
                  ) : null}
                  {item.error ? (
                    <p className="text-sm wrap-anywhere text-destructive">
                      {t("catalog.updateError", { error: item.error })}
                    </p>
                  ) : null}
                </ItemContent>
                <ItemActions className="flex-wrap">
                  {busy === key ? <Spinner /> : null}
                  {item.held ? (
                    <Button
                      size="sm"
                      disabled={busy !== null}
                      onClick={() =>
                        void inspect(
                          key,
                          {
                            kind: item.kind,
                            address: item.address,
                            ref: item.held!.ref,
                            name: item.name,
                          },
                          []
                        )
                      }
                    >
                      {t("catalog.lookHeld")}
                    </Button>
                  ) : null}
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busy !== null || item.pinned}
                    onClick={() => void update(item)}
                  >
                    {t("catalog.update")}
                  </Button>
                  {item.previous_commit ? (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busy !== null}
                      onClick={() => void rollback(item)}
                    >
                      {t("catalog.rollback")}
                    </Button>
                  ) : null}
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busy !== null}
                    onClick={() =>
                      void configure(item, { pinned: !item.pinned })
                    }
                  >
                    {item.pinned ? t("catalog.unpin") : t("catalog.pin")}
                  </Button>
                  <Button
                    variant="outline"
                    size="icon-sm"
                    disabled={busy !== null}
                    onClick={() => setAsked({ what: "remove", item })}
                  >
                    <Trash2Icon />
                    <span className="sr-only">
                      {t("catalog.remove", { name: item.name })}
                    </span>
                  </Button>
                </ItemActions>
                <Collapsible className="basis-full">
                  <CollapsibleTrigger render={<Button variant="ghost" size="sm" />}>
                    {t("catalog.contents", { total: item.entries.length })}
                  </CollapsibleTrigger>
                  <CollapsibleContent>
                    <ul className="flex flex-col gap-2 pt-2 text-sm wrap-anywhere">
                      {item.entries.map((entry) => (
                        <EntryRow
                          key={`${entry.type} ${entry.name} ${entry.path}`}
                          entry={entry}
                        >
                          {entry.type === "left-out" ? null : (
                            <Switch
                              aria-label={t("catalog.use", {
                                name: entry.name,
                              })}
                              checked={!item.off.includes(entry.name)}
                              disabled={busy !== null}
                              onCheckedChange={(on) =>
                                void configure(item, {
                                  off: on
                                    ? item.off.filter((n) => n !== entry.name)
                                    : [...item.off, entry.name],
                                })
                              }
                            />
                          )}
                        </EntryRow>
                      ))}
                    </ul>
                  </CollapsibleContent>
                </Collapsible>
              </Item>
            )
          })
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
                ? t("catalog.installTitle", { name: asked.plan.name })
                : t("catalog.removeTitle", { name: asked?.item.name })}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {asked?.what === "remove"
                ? t("catalog.removeDescription")
                : t("catalog.warning")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {asked?.what === "install" ? (
            <div className="flex max-h-[50svh] flex-col gap-3 overflow-y-auto text-sm wrap-anywhere">
              <p className="text-muted-foreground">
                {asked.plan.address}
                {asked.plan.ref ? ` · ${asked.plan.ref}` : null}
              </p>
              <p className="text-muted-foreground">
                {t("catalog.details", {
                  files: asked.plan.files,
                  size: formatBytes(asked.plan.bytes),
                  commit: asked.plan.commit.slice(0, 12),
                })}
              </p>
              <p>{licence(asked.plan.licence)}</p>
              {asked.plan.installed_commit ? (
                <p>
                  {t("catalog.replaces", {
                    commit: asked.plan.installed_commit.slice(0, 12),
                  })}
                </p>
              ) : null}
              <ul className="flex flex-col gap-2">
                {asked.plan.entries.map((entry) => (
                  <EntryRow
                    key={`${entry.type} ${entry.name} ${entry.path}`}
                    entry={entry}
                  >
                    {asked.off.includes(entry.name) ? (
                      <Badge variant="secondary">{t("catalog.off")}</Badge>
                    ) : null}
                  </EntryRow>
                ))}
              </ul>
            </div>
          ) : null}
          <AlertDialogFooter>
            <AlertDialogCancel>
              {t("cancel", { ns: "common" })}
            </AlertDialogCancel>
            <AlertDialogAction
              variant={asked?.what === "remove" ? "destructive" : "default"}
              onClick={() => asked && void yes(asked)}
            >
              {asked?.what === "install"
                ? t("catalog.install")
                : t("catalog.removeConfirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Card>
  )
}
