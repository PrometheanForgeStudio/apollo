"use client"

import * as React from "react"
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

const facts = (m: Listing) =>
  [
    m.author,
    m.licence || "no licence stated",
    m.faces ? `${m.faces} faces` : "",
    m.size ? formatBytes(m.size) : "",
  ]
    .filter(Boolean)
    .join(" · ")

/** Search Sketchfab or Poly Pizza and make an asset from a result. The download waits for approval. */
export function MarketSearch() {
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
        <StoreIcon data-icon="inline-start" /> From a marketplace
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>Find a model</DialogTitle>
            <DialogDescription>
              Your search words are sent to the marketplace. Nothing is
              downloaded until you approve it on the asset’s page.
            </DialogDescription>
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
              placeholder="wooden barrel"
              aria-label="Search words"
              className="min-w-40 flex-1"
            />
            <Button type="submit" disabled={busy || !query.trim()}>
              Search
            </Button>
          </form>
          {found?.length === 0 ? <Muted>Nothing found.</Muted> : null}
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
                    {facts(model)}
                  </span>
                </span>
                <Button
                  size="xs"
                  variant="outline"
                  disabled={busy}
                  onClick={() => add(model)}
                >
                  Add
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
  if (!listing) return <Muted>Loading…</Muted>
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
      <span className="text-muted-foreground">{facts(listing)}</span>
      <Muted>
        The licence is what the uploader declared. Nobody has checked it.
      </Muted>
    </div>
  )
}

const SERVICES: Record<string, { label: string; about: string }> = {
  sketchfab: {
    label: "Sketchfab",
    about:
      "Searching needs no key; downloading needs your API token. Downloads have not been tried with a real account.",
  },
  polypizza: {
    label: "Poly Pizza",
    about:
      "Searching and downloading need your API key. Neither has been tried with a real account.",
  },
  huggingface: {
    label: "Hugging Face",
    about:
      "Optional. Without a token, its online models allow very little use per day. It is sent only to Hugging Face, only on runs you opt in to.",
  },
}

type KeyState = {
  source: string
  variable: string
  key: "apollo" | "environment" | null
}

/** The person's own marketplace keys. They are stored encrypted and never shown again. */
export function MarketKeys() {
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
      setTyped((t) => ({ ...t, [source]: "" }))
      done(key ? "Key saved" : "Key forgotten")
    } catch (e) {
      failed(e)
    }
  }

  return (
    <section className="grid gap-2">
      <h2 className="text-sm font-semibold">Online services</h2>
      <Problem error={error} />
      <div className="grid gap-3 md:grid-cols-2">
        {rows?.map((row) => (
          <Card key={row.source}>
            <CardHeader>
              <CardTitle className="text-sm">
                {SERVICES[row.source]?.label}
              </CardTitle>
              <CardDescription>{SERVICES[row.source]?.about}</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-2">
              <Muted>
                {row.key === "apollo"
                  ? "A key is saved."
                  : row.key === "environment"
                    ? `Taken from ${row.variable}.`
                    : "No key."}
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
                    setTyped((t) => ({ ...t, [row.source]: e.target.value }))
                  }
                  aria-label={`${row.source} key`}
                />
                <Button
                  type="submit"
                  variant="outline"
                  disabled={!typed[row.source]?.trim()}
                >
                  Save
                </Button>
                {row.key === "apollo" ? (
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => save(row.source, "")}
                  >
                    Forget
                  </Button>
                ) : null}
              </form>
            </CardContent>
          </Card>
        ))}
      </div>
    </section>
  )
}
