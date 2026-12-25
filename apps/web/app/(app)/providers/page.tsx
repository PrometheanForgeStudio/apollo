"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { RefreshCwIcon } from "lucide-react"

import { Badge } from "@workspace/ui/components/badge"
import { Button } from "@workspace/ui/components/button"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { cn } from "@workspace/ui/lib/utils"

import { FitBadge, LicenceBadge, StatusBadge } from "@/components/studio/badges"
import { Confirm, Muted, PageTitle, Problem } from "@/components/studio/common"
import { Downloads } from "@/components/studio/downloads"
import { HardwareSummary } from "@/components/studio/panels"
import { runHref, studio, useStudio } from "@/lib/studio/api"
import type { AssessmentLevel, Classification, Hardware, Integration, LicenceRecord, Provider, Run } from "@/lib/studio/types"

const ORDER: AssessmentLevel[] = ["suitable", "reduced", "not-installed", "external", "other-machine", "unsupported"]
const WORST: Classification[] = ["non-commercial", "territory-restricted", "unknown", "conditional", "commercial-clear", "not-applicable"]
const worst = (licences: LicenceRecord[]) => WORST.find((c) => licences.some((l) => l.classification === c)) ?? "unknown"

function Providers() {
  const router = useRouter()
  const [refresh, setRefresh] = React.useState(0)
  const { data, error } = useStudio<{ hardware: Hardware; providers: Provider[] }>(`/providers${refresh ? `?refresh=true&n=${refresh}` : ""}`)
  const [installing, setInstalling] = React.useState<Provider | null>(null)
  const providers = [...(data?.providers ?? [])].sort((a, b) => ORDER.indexOf(a.assessment.level) - ORDER.indexOf(b.assessment.level))
  const capabilities = new Map<string, Provider[]>()
  for (const p of providers) for (const c of p.capabilities) capabilities.set(c.id, [...(capabilities.get(c.id) ?? []), p])

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
      <div className="grid content-start gap-3">
        <Problem error={error} />
        {!data && !error ? <Muted>Checking every provider…</Muted> : null}
        {providers.map((p) => {
          const reasons = p.assessment.reasons.filter(Boolean)
          return (
            <Card key={p.id}>
              <CardHeader>
                <CardTitle className="flex flex-wrap items-center gap-2">
                  {p.name}
                  <FitBadge level={p.assessment.level} />
                  <LicenceBadge classification={worst(p.licences)} />
                  {p.status.version ? <span className="font-mono text-xs font-normal text-muted-foreground">{p.status.version}</span> : null}
                </CardTitle>
                <CardDescription className="font-mono text-xs">{p.id} · {p.kind}{p.remote ? " · remote" : ""}</CardDescription>
                <CardAction className="flex gap-2">
                  {p.homepage.startsWith("http") ? <a href={p.homepage} target="_blank" rel="noreferrer" className="text-sm underline underline-offset-4">Homepage</a> : null}
                  {!p.status.installed && p.installable ? <Button size="sm" variant="outline" onClick={() => setInstalling(p)}>Install</Button> : null}
                </CardAction>
              </CardHeader>
              <CardContent className="grid gap-2 text-sm">
                <div className="flex flex-wrap gap-1.5">{p.capabilities.map((c) => <Badge key={c.id} variant="outline" title={c.summary} className="font-mono">{c.id}</Badge>)}</div>
                {reasons.length ? (
                  <ul className={cn("list-disc pl-4 text-xs", p.assessment.level === "suitable" ? "text-muted-foreground" : "text-amber-600 dark:text-amber-300")}>
                    {reasons.map((r) => <li key={r}>{r}</li>)}
                  </ul>
                ) : null}
                <div className="grid gap-1 text-xs text-muted-foreground sm:grid-cols-2">
                  <span>OS: {p.requirements.os.join(", ")}</span>
                  <span>Accelerators: {p.requirements.accelerators.join(", ")}</span>
                  {p.requirements.min_memory_gb ? <span>Memory: ≥ {p.requirements.min_memory_gb} GB{p.requirements.recommended_memory_gb ? ` (≥ ${p.requirements.recommended_memory_gb} recommended)` : ""}</span> : null}
                  {p.requirements.disk_gb ? <span>Disk: ≈ {p.requirements.disk_gb} GB</span> : null}
                  <span>Network: {p.requirements.network ? "needed" : "offline"}{p.requirements.uploads_user_data ? " · uploads your data" : ""}</span>
                  <span>Cost: {p.requirements.cost}</span>
                </div>
                {!p.status.installed && !p.installable && p.install_hint ? <p className="text-xs">To install: {p.install_hint}</p> : null}
                {p.requirements.evidence ? <p className="text-xs text-muted-foreground">Evidence: {p.requirements.evidence}</p> : null}
                {p.status.location ? <p className="truncate font-mono text-xs text-muted-foreground">{p.status.location}</p> : null}
                {p.licences.length ? (
                  <details className="text-xs">
                    <summary className="cursor-pointer text-muted-foreground">Licences ({p.licences.length})</summary>
                    <ul className="mt-1 grid gap-1">
                      {p.licences.map((l) => (
                        <li key={l.component}>
                          <span className="font-medium">{l.component}</span>: {l.classification}
                          {l.code_licence ? ` · code ${l.code_licence}` : ""}{l.weights_licence ? ` · weights ${l.weights_licence}` : ""}
                          {l.conditions?.length ? ` · ${l.conditions.join("; ")}` : ""}{l.verified_on ? ` · verified ${l.verified_on}` : " · not verified"}
                        </li>
                      ))}
                    </ul>
                  </details>
                ) : null}
              </CardContent>
            </Card>
          )
        })}
      </div>
      <div className="grid content-start gap-4">
        <Button variant="outline" onClick={() => setRefresh((n) => n + 1)}><RefreshCwIcon data-icon="inline-start" /> Check again</Button>
        <Card>
          <CardHeader><CardTitle>This machine</CardTitle></CardHeader>
          <CardContent>{data ? <HardwareSummary hw={data.hardware} /> : <Muted>Checking…</Muted>}</CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Capabilities</CardTitle><CardDescription>A pipeline asks for a capability, not a tool.</CardDescription></CardHeader>
          <CardContent className="grid gap-2 text-xs">
            {[...capabilities].map(([capability, ps]) => (
              <div key={capability}>
                <div className="font-mono">{capability}</div>
                <div className="text-muted-foreground">{ps.map((p) => `${p.name}${["suitable", "reduced"].includes(p.assessment.level) ? "" : ` (${p.assessment.level})`}`).join(" · ")}</div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
      <Confirm
        open={!!installing}
        title={`Install ${installing?.name}?`}
        description="This runs the provider's installer on the server and downloads from the internet."
        action="Install"
        onClose={() => setInstalling(null)}
        onConfirm={async () => {
          const run = await studio<Run>(`/providers/${installing?.id}/install`, { method: "POST" })
          router.push(runHref(run.id))
        }}
      />
    </div>
  )
}

function Connected() {
  const { data, error } = useStudio<Integration[]>("/connected", 15000)
  const [open, setOpen] = React.useState<string | null>(null)
  const embedded = data?.find((t) => t.id === open && t.url)
  return (
    <div className="grid gap-4">
      <Problem error={error} />
      {!data && !error ? <Muted>Checking…</Muted> : null}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {data?.map((t) => (
          <Card key={t.id}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">{t.name} <StatusBadge status={t.state} /></CardTitle>
              <CardDescription>{t.role}</CardDescription>
              {t.url ? <CardAction><Button size="sm" variant="outline" onClick={() => setOpen(open === t.id ? null : t.id)}>{open === t.id ? "Close" : "Open"}</Button></CardAction> : null}
            </CardHeader>
            <CardContent className="grid gap-1 text-xs break-words text-muted-foreground">
              <span>{t.detail}</span>
              {t.state !== "running" && t.start ? <span>Start it: <code>{t.start}</code></span> : null}
            </CardContent>
          </Card>
        ))}
      </div>
      {embedded?.url ? (
        <Card>
          <CardHeader>
            <CardTitle>{embedded.name}</CardTitle>
            <CardAction><a href={embedded.url} target="_blank" rel="noreferrer" className="text-sm underline underline-offset-4">New tab</a></CardAction>
          </CardHeader>
          <CardContent><iframe src={embedded.url} title={embedded.name} className="h-[75vh] w-full rounded-lg border" /></CardContent>
        </Card>
      ) : null}
    </div>
  )
}

export default function ProvidersPage() {
  return (
    <div className="flex flex-col gap-4">
      <PageTitle title="Providers" description="Every tool and model Apollo can use: what it does, whether it runs on this machine, and under which licence." />
      <Tabs defaultValue="providers">
        <TabsList>
          <TabsTrigger value="providers">Providers</TabsTrigger>
          <TabsTrigger value="downloads">Models and dependencies</TabsTrigger>
          <TabsTrigger value="connected">Connected apps</TabsTrigger>
        </TabsList>
        <TabsContent value="providers" className="pt-2"><Providers /></TabsContent>
        <TabsContent value="downloads" className="pt-2"><Downloads /></TabsContent>
        <TabsContent value="connected" className="pt-2"><Connected /></TabsContent>
      </Tabs>
    </div>
  )
}
