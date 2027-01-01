"use client"

import * as React from "react"
import { useTranslation } from "react-i18next"
import { useRouter } from "next/navigation"
import { StoreIcon } from "lucide-react"
import { Button } from "@workspace/ui/components/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import { assetHref, studio } from "@workspace/studio-web/api"
import { Choice, Muted, failed } from "@workspace/studio-web/ui"
import { facts, type Listing } from "./listing-facts"

const SOURCES = [
  { value: "sketchfab", label: "Sketchfab" },
  { value: "polypizza", label: "Poly Pizza" },
  { value: "fab", label: "Fab (free)" },
]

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
