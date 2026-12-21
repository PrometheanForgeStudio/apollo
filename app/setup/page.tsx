"use client";

import { ArrowRight, Check } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";

type ScanData = {
  project: { name: string; repoRoot: string; configured: boolean; rootExists: boolean };
  hardware: unknown;
  providers: { total: number; suitable: number; reduced: number; notInstalled: number; external: number; other: number };
  configured: boolean;
};

type Step = "scan" | "repository" | "review" | "done";

export default function SetupPage() {
  const router = useRouter();
  const params = useSearchParams();
  const project = params.get("project") ?? undefined;
  const proj = project ? `?project=${project}` : "";

  const [step, setStep] = useState<Step>("scan");
  const [scan, setScan] = useState<ScanData | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);
  const [repoRoot, setRepoRoot] = useState("");
  const [repoError, setRepoError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [projectName, setProjectName] = useState("");
  const mounted = useRef(false);

  const scanUrl = `/api/setup/scan${proj ? `&project=${project}` : "?project=" + project}`;

  useEffect(() => {
    if (mounted.current) return;
    mounted.current = true;
    (async () => {
      try {
        const res = await fetch(scanUrl, { cache: "no-store" });
        if (!res.ok) throw new Error(`scan failed (${res.status})`);
        const data = (await res.json()) as ScanData;
        setScan(data);
        setScanError(null);
        if (data.configured) setStep("done");
      } catch (error) {
        setScanError((error as Error).message);
      }
    })();
  }, [scanUrl]);

  async function rescan() {
    setScanError(null);
    try {
      const res = await fetch(scanUrl, { cache: "no-store" });
      if (!res.ok) throw new Error(`scan failed (${res.status})`);
      const data = (await res.json()) as ScanData;
      setScan(data);
      setScanError(null);
      if (data.configured) setStep("done");
    } catch (error) {
      setScanError((error as Error).message);
    }
  }

  async function validateRoot() {
    if (!repoRoot.trim()) { setRepoError("give the game repository a path"); return; }
    setBusy(true); setRepoError(null);
    try {
      const res = await fetch("/api/setup/validate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repoRoot }),
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok) { setRepoError(json.error || "invalid repository root"); return; }
      const guess = repoRoot.split(/[/\\]/).filter(Boolean).pop() || "project";
      setProjectName(guess.replace(/[^a-z0-9_-]/gi, "-").toLowerCase());
      setStep("review");
    } catch (error) {
      setRepoError((error as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function finish() {
    if (!scan?.project.repoRoot) return;
    setBusy(true);
    try {
      const res = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: projectName || "default", repoRoot: scan.project.repoRoot }),
      });
      if (!res.ok) {
        const json = await res.json().catch(() => ({}));
        if (json.error?.includes("already exists")) {
          router.push(`/assets${proj}`);
          return;
        }
        toast.error(json.error || "could not create project");
        return;
      }
      toast.success("Project created");
      router.push(`/assets${project ? `?project=${project}` : ""}`);
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const hw = scan?.hardware as { os?: string; os_version?: string; arch?: string; cpu?: string; cpu_count?: number; memory_gb?: number; disk_free_gb?: number; python?: string; notes?: string[] } | null;
  const prov = scan?.providers;
  const configured = scan?.configured ?? false;

  return (
    <>
      <PageHeader
        title={step === "done" ? "Setup complete" : "Set up Apollo"}
        description={step === "done"
          ? "Your machine and game repository are ready. Start making assets."
          : "Apollo needs to know where your game repository is and what this machine can run."}
      >
        {step !== "done" && (
          <Button size="sm" variant="outline" asChild>
            <Link href={`/${proj.startsWith("?") ? "" : ""}`}>Skip</Link>
          </Button>
        )}
      </PageHeader>
      <div className="grid gap-4 p-4 max-w-2xl">
        {step === "scan" && (
          <Card>
            <CardHeader><CardTitle>Scanning your machine</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {scanError && <div className="rounded-md border border-destructive/50 bg-destructive/10 p-3 text-sm text-destructive">{scanError}</div>}
              {!scan && <div className="flex items-center gap-2 text-sm text-muted-foreground">Contacting the backend…</div>}
              {scan && (
                <>
                  <div className="grid gap-2 sm:grid-cols-3 text-sm">
                    <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">OS</div><div className="font-mono">{hw?.os ?? "—"} {hw?.arch ?? ""}</div></div>
                    <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">CPU</div><div className="font-mono truncate">{hw?.cpu ?? "—"}</div></div>
                    <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Memory</div><div className="font-mono">{hw?.memory_gb ?? "—"} GB</div></div>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-4 text-sm">
                    <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Providers ready</div><div className="font-mono text-success-foreground">{prov?.suitable ?? "—"}</div></div>
                    <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Limited</div><div className="font-mono text-warning-foreground">{prov?.reduced ?? "—"}</div></div>
                    <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Not installed</div><div className="font-mono">{prov?.notInstalled ?? "—"}</div></div>
                    <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">External / other</div><div className="font-mono">{prov?.external ?? "—"}</div></div>
                  </div>
                  {hw?.notes?.length && <p className="text-xs text-muted-foreground">{hw.notes.join(" · ")}</p>}
                </>
              )}
              <div className="flex items-center justify-end gap-2">
                {!scan && <Button onClick={() => void rescan()}>Scan again</Button>}
                {scan && !configured && <Button onClick={() => setStep("repository")}>Continue to repository</Button>}
                {scan && configured && <Button onClick={() => setStep("review")}>Review and finish</Button>}
              </div>
            </CardContent>
          </Card>
        )}
        {step === "repository" && (
          <Card>
            <CardHeader><CardTitle>Game repository</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <p className="text-sm text-muted-foreground">Apollo reads assets from your game repository. Point it at the folder that contains your source assets.</p>
              <Label>Repository root</Label>
              <Input
                value={repoRoot}
                onChange={(e) => { setRepoRoot(e.target.value); setRepoError(null); }}
                placeholder="e.g. ~/Projects/my-game"
                disabled={busy}
              />
              {repoError && <div className="rounded-md border border-destructive/50 bg-destructive/10 p-2 text-sm text-destructive">{repoError}</div>}
              <div className="flex items-center justify-end gap-2">
                <Button variant="outline" onClick={() => setStep("scan")}>Back</Button>
                <Button onClick={validateRoot} disabled={busy}>{busy ? "Checking…" : "Validate"}</Button>
              </div>
            </CardContent>
          </Card>
        )}
        {step === "review" && (
          <Card>
            <CardHeader><CardTitle>Review before finishing</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="grid gap-2 sm:grid-cols-2 text-sm">
                <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Project</div><div className="font-mono">{projectName || "default"}</div></div>
                <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Repository</div><div className="font-mono truncate text-[11px]">{scan?.project.repoRoot ?? "—"}</div></div>
              </div>
              <div className="grid gap-2 sm:grid-cols-4 text-sm">
                <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Ready</div><div className="font-mono text-success-foreground">{prov?.suitable ?? "—"}</div></div>
                <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Limited</div><div className="font-mono text-warning-foreground">{prov?.reduced ?? "—"}</div></div>
                <div className="rounded-md border p-3"><div className="text-xs text-muted-foreground">Install later</div><div className="font-mono">{prov?.notInstalled ?? "—"}</div></div>
              </div>
              <p className="text-xs text-muted-foreground">Providers marked &quot;limited&quot; or &quot;not installed&quot; can be added from the Providers page later. Nothing is downloaded without your say-so.</p>
              <div className="flex items-center justify-end gap-2">
                <Button variant="outline" onClick={() => setStep("repository")}>Back</Button>
                <Button onClick={finish} disabled={busy}>{busy ? "Finishing…" : "Finish setup"}</Button>
              </div>
            </CardContent>
          </Card>
        )}
        {step === "done" && (
          <Card className="border-success/20">
            <CardHeader><CardTitle>Set up complete</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-center gap-3"><Check className="size-5 text-success-foreground shrink-0" /><div>
                <div className="font-medium">Apollo is ready.</div>
                <div className="text-xs text-muted-foreground">{hw?.os ?? "This machine"} · {prov?.suitable ?? 0} providers ready to run</div>
              </div></div>
              <div className="flex items-center justify-end gap-2">
                <Button asChild><Link href={`/assets${proj}`}>Go to assets <ArrowRight /></Link></Button>
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </>
  );
}
