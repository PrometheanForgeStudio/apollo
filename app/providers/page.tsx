"use client";

import { ExternalLink, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { useState } from "react";
import { PageHeader } from "@/components/page-header";
import { FitBadge, LicenceBadge } from "@/components/studio/badges";
import { HardwareSummary } from "@/components/studio/panels";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { usePoll } from "@/hooks/use-poll";
import { useProjectUrl } from "@/hooks/use-project-url";
import type { AssessmentLevel, Classification, Hardware, Provider } from "@/lib/studio-types";
import { cn } from "@/lib/utils";

const ORDER: AssessmentLevel[] = ["suitable", "reduced", "not-installed", "external", "other-machine", "unsupported"];
const WORST: Classification[] = ["not-applicable", "commercial-clear", "conditional", "unknown", "non-commercial", "territory-restricted"];

function worst(p: Provider): Classification {
  const meaningful = p.licences.filter((l) => l.classification !== "not-applicable");
  if (!p.licences.length) return "unknown";
  if (!meaningful.length) return "not-applicable";
  return meaningful.reduce((w, l) => (WORST.indexOf(l.classification) > WORST.indexOf(w) ? l.classification : w), "commercial-clear" as Classification);
}

export default function ProvidersPage() {
  const url = useProjectUrl();
  const [refresh, setRefresh] = useState(0);
  const [installing, setInstalling] = useState<{ [id: string]: "running" | "done" | "failed" }>({});
  const { data, error } = usePoll<{ hardware: Hardware; providers: Provider[] }>(url(`/api/studio/providers${refresh ? `?refresh=${refresh}` : ""}`), 0);
  async function installProvider(id: string) {
    setInstalling((prev) => ({ ...prev, [id]: "running" }));
    try {
      const res = await fetch(url(`/api/studio/providers/${id}/install`), { method: "POST" });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? "install failed");
      setInstalling((prev) => ({ ...prev, [id]: "done" }));
      setRefresh((r) => r + 1);
      toast.success(`${id} installed. Press "Check again" to see it suitable.`);
    } catch (e) {
      setInstalling((prev) => ({ ...prev, [id]: "failed" }));
      toast.error((e as Error).message);
    }
  }

  const providers = [...(data?.providers ?? [])].sort((a, b) => ORDER.indexOf(a.assessment.level) - ORDER.indexOf(b.assessment.level));
  const caps = new Map<string, Provider[]>();
  for (const p of providers) for (const c of p.capabilities) caps.set(c.id, [...(caps.get(c.id) ?? []), p]);

  return (
    <>
      <PageHeader title="Providers" description="Every tool and model Apollo can use: what it does, whether it runs on this machine, and under which licence">
        <Button size="sm" variant="outline" onClick={() => setRefresh(Date.now())}><RefreshCw /> Check again</Button>
      </PageHeader>
      <div className="grid gap-4 p-4 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="grid content-start gap-3">
          {error && <p className="text-sm text-red-300">{error}</p>}
          {!data && !error && <p className="text-sm text-muted-foreground">Checking every provider…</p>}
          {providers.map((p) => (
              <Card key={p.id} id={p.id} className="scroll-mt-20">
                {p.status.installed ? null : (
                  <div className="grid gap-2 text-sm">
                    <Button
                      size="sm"
                      disabled={installing[p.id] === "running"}
                      onClick={() => installProvider(p.id)}
                      className="justify-self-start"
                    >
                      {installing[p.id] === "running" ? "Installing…" : "Install provider"}
                    </Button>
                    {installing[p.id] === "done" && (
                      <p className="text-xs text-green-300">Installed. Check again to refresh.</p>
                    )}
                    {installing[p.id] === "failed" && (
                      <p className="text-xs text-red-300">Install failed. See the job log.</p>
                    )}
                  </div>
                )}
                <CardHeader>
                  <CardTitle className="flex flex-wrap items-center gap-2 text-sm">
                    {p.name}
                    <FitBadge level={p.assessment.level} />
                    <LicenceBadge classification={worst(p)} />
                    {p.status.version && <span className="font-mono text-xs font-normal text-muted-foreground">{p.status.version}</span>}
                    <a href={p.homepage.startsWith("http") ? p.homepage : undefined} target="_blank" rel="noreferrer" className={cn("ml-auto text-muted-foreground", !p.homepage.startsWith("http") && "hidden")}><ExternalLink className="size-3.5" /></a>
                  </CardTitle>
                  <CardDescription className="font-mono text-xs">{p.id} · {p.kind}{p.remote ? " · remote" : ""}</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-3 text-sm">
                  <div className="flex flex-wrap gap-1.5">{p.capabilities.map((c) => <Badge key={c.id} variant="outline" title={c.summary} className="font-mono text-[10px]">{c.id}</Badge>)}</div>
                  {p.assessment.reasons.filter(Boolean).length > 0 && (
                    <ul className={cn("list-disc pl-4 text-xs", p.assessment.level === "suitable" ? "text-muted-foreground" : "text-amber-300")}>
                      {p.assessment.reasons.filter(Boolean).map((r) => <li key={r}>{r}</li>)}
                    </ul>
                  )}
                  <div className="grid gap-1 text-xs text-muted-foreground sm:grid-cols-2">
                    <span>OS: {p.requirements.os.join(", ")}</span>
                    <span>Accelerators: {p.requirements.accelerators.join(", ")}</span>
                    {p.requirements.min_memory_gb && <span>Memory: ≥ {p.requirements.min_memory_gb} GB{p.requirements.recommended_memory_gb ? ` (≥ ${p.requirements.recommended_memory_gb} recommended)` : ""}</span>}
                    {p.requirements.disk_gb && <span>Disk: ≈ {p.requirements.disk_gb} GB</span>}
                    <span>Network: {p.requirements.network ? "needed" : "offline"}{p.requirements.uploads_user_data ? " · uploads your data" : ""}</span>
                    <span>Cost: {p.requirements.cost}</span>
                  </div>
                  {p.requirements.evidence && <p className="text-xs text-muted-foreground">Evidence: {p.requirements.evidence}</p>}
                  {p.status.location && <p className="truncate font-mono text-[11px] text-muted-foreground">{p.status.location}</p>}
                  {p.licences.length > 0 && (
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
                  )}
                </CardContent>
              </Card>
          ))}
        </div>
        <div className="grid content-start gap-4">
          <Card>
            <CardHeader><CardTitle className="text-sm">This machine</CardTitle></CardHeader>
            <CardContent>{data && <HardwareSummary hw={data.hardware} />}</CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="text-sm">Capabilities</CardTitle><CardDescription>Which providers can do what. A pipeline asks for a capability, not a tool.</CardDescription></CardHeader>
            <CardContent className="grid gap-2 text-xs">
              {[...caps.entries()].map(([cap, ps]) => (
                <div key={cap}>
                  <div className="font-mono">{cap}</div>
                  <div className="text-muted-foreground">{ps.map((p) => `${p.name}${p.assessment.level === "suitable" || p.assessment.level === "reduced" ? "" : ` (${p.assessment.level})`}`).join(" · ")}</div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}
