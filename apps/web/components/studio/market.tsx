"use client"

import * as React from "react"
import type { TFunction } from "i18next"
import { useTranslation } from "react-i18next"
import { useRouter } from "next/navigation"
import { StoreIcon } from "lucide-react"

import { Button } from "@workspace/ui/components/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@workspace/ui/components/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"

import { formatBytes } from "@/lib/format"
import { assetHref, studio, useStudio, versionUrl } from "@/lib/studio/api"
import { Choice, Muted, Problem, done, failed } from "./common"

const SOURCES = [
  { value: "sketchfab", label: "Sketchfab" },
  { value: "polypizza", label: "Poly Pizza" },
  { value: "fab", label: "Fab (free)" },
]

type Listing = {
  source: string
  id: string
  name: string
  author: string
  url: string
  licence: string
  faces?: number | null
  size?: number | null
}

const facts = (m: Listing, t: TFunction<"studio">) =>
  [
    m.author,
    m.licence || t("market.noLicence"),
    m.faces ? t("market.faces", { count: m.faces }) : "",
    m.size ? formatBytes(m.size) : "",
  ]
    .filter(Boolean)
    .join(" · ")

/** Search Sketchfab, Poly Pizza or Fab and make an asset from a result. The download waits for approval. */
export function MarketSearch() {
  const { t } = useTranslation("studio")
  const router = useRouter()
  const [open, setOpen] = React.useState(false)
  const [source, setSource] = React.useState("sketchfab")
  const [query, setQuery] = React.useState("")
  const [found, setFound] = React.useState<Listing[] | null>(null)
  const [busy, setBusy] = React.useState(false)

  async function search() {
    setBusy(true)
    setFound(null)
    try {
      setFound(
        await studio<Listing[]>(
          `/market/${source}/search?query=${encodeURIComponent(query)}`
        )
      )
    } catch (e) {
      failed(e)
    } finally {
      setBusy(false)
    }
  }

  async function add(model: Listing) {
    setBusy(true)
    try {
      const made = await studio<{ asset_id: string; run_id: string }>(
        `/market/${model.source}/models`,
        {
          method: "POST",
          body: { model_id: model.id, name: model.name || model.id },
        }
      )
      router.push(assetHref(made.asset_id, { run: made.run_id }))
    } catch (e) {
      failed(e)
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        <StoreIcon data-icon="inline-start" /> {t("market.open")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>{t("market.title")}</DialogTitle>
            <DialogDescription>{t("market.description")}</DialogDescription>
          </DialogHeader>
          <form
            className="flex flex-wrap gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              if (query.trim()) search()
            }}
          >
            <div className="w-36">
              <Choice
                value={source}
                choices={SOURCES}
                onChange={(v) => {
                  setSource(v)
                  setFound(null)
                }}
              />
            </div>
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t("market.placeholder")}
              aria-label={t("market.searchWords")}
              className="min-w-40 flex-1"
            />
            <Button type="submit" disabled={busy || !query.trim()}>
              {t("market.search")}
            </Button>
          </form>
          {found?.length === 0 ? <Muted>{t("market.nothing")}</Muted> : null}
          <div className="grid max-h-96 gap-2 overflow-y-auto">
            {found?.map((model) => (
              <div
                key={model.id}
                className="flex items-center justify-between gap-2"
              >
                <span className="grid min-w-0">
                  <a
                    href={model.url}
                    target="_blank"
                    rel="noreferrer"
                    className="truncate text-sm underline underline-offset-4"
                  >
                    {model.name}
                  </a>
                  <span className="truncate text-xs text-muted-foreground">
                    {facts(model, t)}
                  </span>
                </span>
                <Button
                  size="xs"
                  variant="outline"
                  disabled={busy}
                  onClick={() => add(model)}
                >
                  {t("market.add")}
                </Button>
              </div>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}

/** What a waiting download is: read it before approving. */
export function MarketListing({
  asset,
  version,
  path,
}: {
  asset: string
  version: string
  path: string
}) {
  const { t } = useTranslation("studio")
  const [listing, setListing] = React.useState<Listing>()
  React.useEffect(() => {
    let cancelled = false
    fetch(versionUrl(asset, version, path))
      .then((r) => (r.ok ? (r.json() as Promise<Listing>) : undefined))
      .catch(() => undefined)
      .then((data) => !cancelled && setListing(data))
    return () => {
      cancelled = true
    }
  }, [asset, version, path])
  if (!listing) return <Muted>{t("market.loading")}</Muted>
  return (
    <div className="grid gap-1 rounded-lg bg-muted/40 p-3 text-sm">
      <a
        href={listing.url}
        target="_blank"
        rel="noreferrer"
        className="underline underline-offset-4"
      >
        {listing.name}
      </a>
      <span className="text-muted-foreground">{facts(listing, t)}</span>
      <Muted>{t("market.declared")}</Muted>
    </div>
  )
}

const SERVICES = {
  sketchfab: { label: "Sketchfab", about: "market.aboutSketchfab" },
  polypizza: { label: "Poly Pizza", about: "market.aboutPolypizza" },
  fab: { label: "Fab", about: "market.aboutFab" },
  huggingface: { label: "Hugging Face", about: "market.aboutHuggingface" },
} as const

type KeyState = {
  source: string
  variable: string
  key: "apollo" | "environment" | null
}

/** Fab has no key: the person accepts its licence, or has not. */
function FabLicence({
  accepted,
  save,
}: {
  accepted: boolean
  save: (key: string) => void
}) {
  const { t } = useTranslation("studio")
  return (
    <div className="grid gap-2">
      <a
        href="https://www.fab.com/eula"
        target="_blank"
        rel="noreferrer"
        className="text-sm underline underline-offset-4"
      >
        {t("market.fabEula")}
      </a>
      <Button
        variant={accepted ? "ghost" : "outline"}
        className="w-fit"
        onClick={() => save(accepted ? "" : "accepted")}
      >
        {t(accepted ? "market.fabWithdraw" : "market.fabAccept")}
      </Button>
    </div>
  )
}

/** The person's own marketplace keys. They are stored encrypted and never shown again. */
export function MarketKeys() {
  const { t } = useTranslation("studio")
  const [changed, setChanged] = React.useState<KeyState[]>()
  const [typed, setTyped] = React.useState<Record<string, string>>({})
  const { data, error } = useStudio<KeyState[]>("/market")
  const rows = changed ?? data

  async function save(source: string, key: string) {
    try {
      setChanged(
        await studio<KeyState[]>(`/market/${source}/key`, {
          method: "PUT",
          body: { key },
        })
      )
      setTyped((all) => ({ ...all, [source]: "" }))
      done(t(key ? "market.keySaved" : "market.keyForgotten"))
    } catch (e) {
      failed(e)
    }
  }

  return (
    <section className="grid gap-2">
      <h2 className="text-sm font-semibold">{t("market.services")}</h2>
      <Problem error={error} />
      <div className="grid gap-3 md:grid-cols-2">
        {rows?.map((row) => {
          const service = SERVICES[row.source as keyof typeof SERVICES] as
            (typeof SERVICES)[keyof typeof SERVICES] | undefined
          return (
            <Card key={row.source}>
              <CardHeader>
                <CardTitle className="text-sm">{service?.label}</CardTitle>
                <CardDescription>
                  {service ? t(service.about) : null}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-2">
                {row.source === "fab" ? (
                  <FabLicence
                    accepted={row.key !== null}
                    save={(key) => save("fab", key)}
                  />
                ) : (
                  <>
                    <Muted>
                      {row.key === "apollo"
                        ? t("market.hasKey")
                        : row.key === "environment"
                          ? t("market.fromEnvironment", {
                              variable: row.variable,
                            })
                          : t("market.noKey")}
                    </Muted>
                    <form
                      className="flex gap-2"
                      onSubmit={(e) => {
                        e.preventDefault()
                        if (typed[row.source]?.trim())
                          save(row.source, typed[row.source]!)
                      }}
                    >
                      <Input
                        type="password"
                        autoComplete="off"
                        value={typed[row.source] ?? ""}
                        onChange={(e) =>
                          setTyped((all) => ({
                            ...all,
                            [row.source]: e.target.value,
                          }))
                        }
                        aria-label={t("market.keyLabel", {
                          source: row.source,
                        })}
                      />
                      <Button
                        type="submit"
                        variant="outline"
                        disabled={!typed[row.source]?.trim()}
                      >
                        {t("save", { ns: "common" })}
                      </Button>
                      {row.key === "apollo" ? (
                        <Button
                          type="button"
                          variant="ghost"
                          onClick={() => save(row.source, "")}
                        >
                          {t("market.forget")}
                        </Button>
                      ) : null}
                    </form>
                  </>
                )}
              </CardContent>
            </Card>
          )
        })}
      </div>
    </section>
  )
}
