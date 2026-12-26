"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { DownloadIcon, RefreshCwIcon, Trash2Icon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@workspace/ui/components/card"

import { runHref, studio, useStudio } from "@/lib/studio/api"
import type { Component, Run } from "@/lib/studio/types"
import { AddOns } from "./addons"
import { MarketKeys } from "./market"
import { Confirm, Muted, Problem, failed } from "./common"

const GROUPS: { title: string; kinds: Component["kind"][] }[] = [
  { title: "Models", kinds: ["model"] },
  { title: "Dependencies", kinds: ["python", "tool"] },
]

/** Every model, tool and dependency: what is here, and installing or removing the rest after consent. */
export function Downloads() {
  const router = useRouter()
  const [refresh, setRefresh] = React.useState(0)
  const { data, error } = useStudio<Component[]>(`/components${refresh ? `?n=${refresh}` : ""}`)
  const [installing, setInstalling] = React.useState<Component | null>(null)
  const [removing, setRemoving] = React.useState<Component | null>(null)
  const [agreeing, setAgreeing] = React.useState<Component | null>(null)
  const [country, setCountry] = React.useState("")
  const name = (id: string) => data?.find((c) => c.id === id)?.name ?? id
  const waitsFor = (c: Component) => c.needs.filter((id) => !data?.find((n) => n.id === id)?.installed)

  return (
    <div className="grid gap-4">
      <div className="flex justify-end">
        <Button variant="outline" size="sm" onClick={() => setRefresh((n) => n + 1)}><RefreshCwIcon data-icon="inline-start" /> Check again</Button>
      </div>
      <Problem error={error} />
      {!data && !error ? <Muted>Checking what is installed…</Muted> : null}
      {data ? GROUPS.map((group) => (
        <section key={group.title} className="grid gap-2">
          <h2 className="text-sm font-semibold">{group.title}</h2>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data.filter((c) => group.kinds.includes(c.kind)).map((c) => (
              <Card key={c.id}>
                <CardHeader>
                  <CardTitle className="flex flex-wrap items-center gap-2 text-sm">
                    {c.name}
                    <Badge variant={c.installed ? "secondary" : "outline"}>{c.installed ? "Installed" : "Not installed"}</Badge>
                  </CardTitle>
                  <CardDescription>{c.purpose}</CardDescription>
                  <CardAction className="flex gap-2">
                    {c.terms && !c.agreed ? (
                      <Button size="sm" variant="outline" onClick={() => { setCountry(""); setAgreeing(c) }}>Read terms</Button>
                    ) : null}
                    {!c.installed && c.installable ? (
                      <Button size="sm" variant="outline" disabled={waitsFor(c).length > 0} onClick={() => setInstalling(c)}>
                        <DownloadIcon data-icon="inline-start" /> Install
                      </Button>
                    ) : null}
                    {c.removable ? (
                      <Button size="sm" variant="ghost" aria-label={`Remove ${c.name}`} onClick={() => setRemoving(c)}><Trash2Icon /></Button>
                    ) : null}
                  </CardAction>
                </CardHeader>
                <CardContent className="grid gap-1 text-xs break-words text-muted-foreground">
                  <span>
                    {[c.used_gb != null ? `${c.used_gb} GB on disk` : !c.installed && c.size_gb ? `about ${c.size_gb} GB to download` : "", c.licence]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                  {!c.installed && c.missing ? <span>Missing: {c.missing}</span> : null}
                  {!c.installed && waitsFor(c).length ? <span>Install {waitsFor(c).map(name).join(", ")} first.</span> : null}
                  {c.hint && (!c.installed || !c.removable) ? <span>{c.hint}</span> : null}
                  {c.agreed ? (
                    <span>
                      You agreed to its terms from {c.agreed}.{" "}
                      <button type="button" className="underline underline-offset-4" onClick={async () => {
                        try {
                          await studio(`/components/${c.id}/revoke`, { method: "POST" })
                          setRefresh((n) => n + 1)
                        } catch (e) {
                          failed(e)
                        }
                      }}>Turn off</button>
                    </span>
                  ) : null}
                  {c.source ? <a href={c.source} target="_blank" rel="noreferrer" className="underline underline-offset-4">{c.source}</a> : null}
                  {c.location ? <span className="truncate font-mono" title={c.location}>{c.location}</span> : null}
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      )) : null}
      <MarketKeys />
      <AddOns />
      <Confirm
        open={!!agreeing}
        title={`Terms for ${agreeing?.name}`}
        description={agreeing?.terms}
        action="I accept the risk and approve"
        onClose={() => setAgreeing(null)}
        onConfirm={async () => {
          await studio(`/components/${agreeing?.id}/accept`, { method: "POST", body: { country: country.trim() } })
          setRefresh((n) => n + 1)
        }}
      >
        <div className="grid gap-2 text-sm">
          <a href={agreeing?.source} target="_blank" rel="noreferrer" className="underline underline-offset-4">Read the whole licence</a>
          <label htmlFor="optin-country">Country you are in (two-letter code, such as US or BR)</label>
          <Input id="optin-country" value={country} onChange={(e) => setCountry(e.target.value)} maxLength={2} className="w-24 uppercase" />
        </div>
      </Confirm>
      <Confirm
        open={!!installing}
        title={`Install ${installing?.name}?`}
        description={`${installing?.size_gb ? `Downloads about ${installing.size_gb} GB` : "Downloads"} from ${installing?.source}. Licence: ${installing?.licence || "its own"}. By installing you agree to it.${installing?.command ? ` This runs: ${installing.command}` : ""}`}
        action="Download and install"
        onClose={() => setInstalling(null)}
        onConfirm={async () => {
          const run = await studio<Run>(`/components/${installing?.id}/install`, { method: "POST" })
          router.push(runHref(run.id))
        }}
      />
      <Confirm
        open={!!removing}
        destructive
        title={`Remove ${removing?.name}?`}
        description={`Deletes ${removing?.location}. Files shared with another installed set stay with it. Downloading it again takes the same time as before.`}
        action="Remove"
        onClose={() => setRemoving(null)}
        onConfirm={async () => {
          await studio(`/components/${removing?.id}/remove`, { method: "POST" })
          setRefresh((n) => n + 1)
        }}
      />
    </div>
  )
}
