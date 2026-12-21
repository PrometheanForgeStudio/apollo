"use client";

import { FolderOutput, GitBranch, Loader2, RotateCcw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { JobView } from "@/components/job-view";
import { LibraryFileDialog, LibraryFileList } from "@/components/studio/library-file";
import { ModelView } from "@/components/studio/model-view";
import { VersionCompare } from "@/components/studio/version-compare";
import { ApprovalRow } from "@/components/studio/approvals";
import { PageHeader } from "@/components/page-header";
import { LevelBadge, LicenceBadge, RunStatus } from "@/components/studio/badges";
import { LicencePanel, StageTimeline, ValidationTable } from "@/components/studio/panels";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { usePoll } from "@/hooks/use-poll";
import { useProjectUrl } from "@/hooks/use-project-url";
import { formatBytes } from "@/lib/files";
import { libraryUrl, type Approval, type AssetDetail, type ValidationReport, type VersionRecord } from "@/lib/studio-types";
import { cn } from "@/lib/utils";

export default function AssetPage() {
  const { id } = useParams<{ id: string }>();
  const search = useSearchParams();
  const url = useProjectUrl();
  const jobId = search.get("job");
  const { data: asset, error } = usePoll<AssetDetail>(url(`/api/assets/${id}`), 4000);
  const [picked, setPicked] = useState<string | null>(search.get("v"));
  const version: string = picked ?? asset?.latest ?? "";
  const running = asset?.versions_detail.some((v) => v.status === "running");
  const { data: rec } = usePoll<VersionRecord>(version ? url(`/api/assets/${id}/versions/${version}`) : null, running ? 2000 : 10000);
  const [tab, setTab] = useState("overview");
  const [versionRecords, setVersionRecords] = useState<VersionRecord[]>([]);

  // Full records of every version (artifacts included) for the compare tab, fetched on demand.
  if (tab === "compare" && asset && versionRecords.length === 0 && asset.versions_detail.length > 0) {
    (async () => {
      const recs = await Promise.all(
        asset.versions_detail.map((v) =>
          fetch(url(`/api/assets/${id}/versions/${v.version}`)).then((r) => (r.ok ? r.json() : null)),
        ),
      );
      setVersionRecords(recs.filter((r): r is VersionRecord => r !== null));
    })();
  }
  const lib = (rel: string) => url(libraryUrl(id, version ?? "", rel));
  const open = (rel: string) => setOpened({ name: rel, url: lib(rel) });
  const { data: validation } = usePoll<ValidationReport>(rec?.validation ? lib(rec.validation.report) : null, 0);
  const { data: engineReport } = usePoll<ValidationReport>(rec?.engine_validation ? lib(rec.engine_validation.report) : null, 0);
  const [opened, setOpened] = useState<{ name: string; url: string } | null>(null);
  const [dest, setDest] = useState("");
  const [exporting, setExporting] = useState(false);
  const router = useRouter();
  const [deleting, setDeleting] = useState(false);
  const [decideDialog, setDecideDialog] = useState<{ stage: string; when: string } | null>(null);
  const [decideNote, setDecideNote] = useState("");

  if (error) return <><PageHeader title="Asset" /><p className="p-4 text-sm text-red-300">{error}</p></>;
  if (!asset) return <PageHeader title="Asset" description="Loading…" />;

  const main = rec?.main_artifact ? rec.artifacts[rec.main_artifact] : null;
  const mainUrl = main && main.kind === "mesh.glb" ? lib(main.path) : null;
  const sourceArt = rec && Object.values(rec.artifacts).find((a) => a.stage === "source" && a.kind === "mesh.glb");
  // A version whose process died is interrupted: it needs the same resume as a failed one.
  const shown = rec?.interrupted ? "interrupted" : rec?.status;
  const canResume = rec && (shown === "failed" || shown === "cancelled" || shown === "interrupted")
    && !rec.error?.startsWith("plan:");
  const pendingApprovals: Approval[] = rec?.approvals.filter((a) => a.state === "pending") ?? [];

  async function decideStage(stageId: string, approve: boolean) {
    const res = await fetch(url(`/api/assets/${id}/approve`), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version, stage: stageId, approve, reject: !approve, note: decideNote || undefined }),
    });
    const body = await res.json();
    if (!res.ok) return toast.error(body.error || "Could not record the decision");
    toast.success(`Stage ${stageId} ${approve ? "approved" : "rejected"}`);
    setDecideDialog(null);
    setDecideNote("");
  }

  async function resume() {
    const res = await fetch(url(`/api/assets/${id}/resume`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ version }) });
    const body = await res.json();
    if (!res.ok) return toast.error(body.error);
    toast.success("Resuming from the first unfinished stage");
  }

  async function exportTo() {
    setExporting(true);
    try {
      const res = await fetch(url(`/api/assets/${id}/export`), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ version, to: dest }) });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error);
      toast.success(`Copied to ${body.copied.join(", ")}`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setExporting(false);
    }
  }
  async function deleteAsset() {
    if (!asset) return;
    if (!window.confirm(`Delete "${asset.name}" (${asset.id}) and all its versions? This cannot be undone.`)) return;
    setDeleting(true);
    try {
      const res = await fetch(url(`/api/assets/${id}/delete`), { method: "DELETE" });
      const body = await res.json();
      if (!res.ok) return toast.error(body.error ?? `Could not delete ${asset.name}`);
      toast.success(`Deleted ${asset.name}`);
      router.push(url("/assets"));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <>
      <PageHeader title={asset.name} description={`${asset.category} · ${asset.engine} · ${asset.id}${asset.brief ? ` · ${asset.brief}` : ""}`}>
        {canResume && <Button size="sm" variant="outline" onClick={resume}><RotateCcw /> Resume {version}</Button>}
        <Button size="sm" asChild><Link href={url(`/assets/new?asset=${id}${version ? `&from=${version}` : ""}`)}><GitBranch /> New version</Link></Button>
        <Button size="sm" variant="destructive" onClick={deleteAsset} disabled={deleting}>
          {deleting ? <Loader2 className="animate-spin" /> : <Trash2 />} Delete asset
        </Button>
      </PageHeader>
      <div className="grid gap-4 p-4 lg:grid-cols-[220px_minmax(0,1fr)]">
        <Card className="h-fit">
          <CardHeader><CardTitle className="text-sm">Versions</CardTitle></CardHeader>
          <CardContent className="grid gap-1">
            {[...asset.versions_detail].reverse().map((v) => (
              <button key={v.version} type="button" onClick={() => setPicked(v.version)}
                className={cn("grid gap-1 rounded-md px-2 py-1.5 text-left hover:bg-accent", v.version === version && "bg-accent")}>
                <span className="flex items-center gap-2 text-sm font-medium">{v.version}{v.parent && <span className="text-xs text-muted-foreground">from {v.parent}</span>}</span>
                <span className="flex flex-wrap gap-1"><LevelBadge level={v.level} />
                  {v.interrupted ? <RunStatus status={"interrupted"} />
                    : (v.status === "running" || v.status === "interrupted") ? <RunStatus status={"interrupted"} />
                    : v.status !== "completed" && <RunStatus status={v.status} />}</span>
              </button>
            ))}
            {asset.versions_detail.length === 0 && <p className="text-sm text-muted-foreground">No versions yet.</p>}
          </CardContent>
        </Card>

        {rec && (
          <div className="grid min-w-0 content-start gap-4">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <LevelBadge level={rec.level} />
              <LicenceBadge classification={rec.licence?.classification} />
              <RunStatus status={rec.interrupted ? "interrupted" : rec.status} />
              {rec.exported && rec.level !== "exported" && <span className="text-xs text-amber-300">Packaged, but not engine-verified</span>}
              <span className="text-xs text-muted-foreground">{rec.pipeline} · started {rec.started_at ?? "—"}{rec.ended_at ? ` · ended ${rec.ended_at}` : ""}</span>
            </div>
            {rec.error && <p className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-red-200">{rec.error}</p>}

            <Tabs value={tab} onValueChange={setTab}>
              <TabsList>
              <TabsTrigger value="overview">Overview</TabsTrigger>
              <TabsTrigger value="validation">Validation{rec.validation && !rec.validation.passed ? " ✗" : ""}</TabsTrigger>
              <TabsTrigger value="licence">Licence</TabsTrigger>
              <TabsTrigger value="provenance">Provenance</TabsTrigger>
              <TabsTrigger value="export">Export</TabsTrigger>
              <TabsTrigger value="compare">Compare</TabsTrigger>
              </TabsList>

              <TabsContent value="overview" className="grid gap-4 pt-2 xl:grid-cols-2">
                <Card>
                  <CardHeader><CardTitle className="text-sm">{main ? "Result" : "No result yet"}</CardTitle>
                    {main && <CardDescription className="font-mono text-xs">{main.path} · {formatBytes(main.bytes)}</CardDescription>}</CardHeader>
                  <CardContent className="grid gap-3">
                    {mainUrl ? <ModelView src={mainUrl} className="aspect-square" /> : <div className="checker aspect-square rounded-lg" />}
                    {sourceArt && main && sourceArt.path !== main.path && (
                      <details className="text-xs text-muted-foreground">
                        <summary className="cursor-pointer">Compare with the raw source</summary>
                        <ModelView src={lib(sourceArt.path)} className="mt-2 aspect-square" />
                      </details>
                    )}
                  </CardContent>
                </Card>
                <div className="grid content-start gap-4">
                  <Card>
                    <CardHeader><CardTitle className="text-sm">Stages</CardTitle></CardHeader>
                    <CardContent>
                      <StageTimeline
                        plan={rec.plan}
                        stages={rec.stages}
                        approvals={rec.approvals}
                        onOpenLog={(s) => rec.stages[s]?.log && open(rec.stages[s].log!)}
                        onDecide={(stageId) => {
                          const gate = rec.approvals.find((a) => a.stage_id === stageId);
                          setDecideDialog(gate ? { stage: stageId, when: gate.when } : { stage: stageId, when: "before" });
                        }}
                      />
                      {rec.plan.length === 0 && <p className="text-sm text-muted-foreground">Waiting for the job to start…</p>}
                    </CardContent>
                  </Card>
                  {pendingApprovals.length > 0 && (
                    <Card>
                      <CardHeader>
                        <CardTitle className="text-sm">Waiting on your decision</CardTitle>
                        <CardDescription>
                          Approve or reject the gate before the pipeline can continue to the next stage.
                        </CardDescription>
                      </CardHeader>
                      <CardContent className="grid gap-2">
                        {pendingApprovals.map((a) => (
                          <ApprovalRow key={`${a.stage_id}-${a.when}`} approval={a} assetId={id} version={version} />
                        ))}
                      </CardContent>
                    </Card>
                  )}
                  {jobId && <JobView id={jobId} compact />}
                </div>
              </TabsContent>

              <TabsContent value="validation" className="grid gap-4 pt-2">
                <Card>
                  <CardHeader><CardTitle className="text-sm">Asset checks</CardTitle><CardDescription>Measured on the processed file. Errors block “validated”; warnings do not.</CardDescription></CardHeader>
                  <CardContent>{validation ? <ValidationTable report={validation} /> : <p className="text-sm text-muted-foreground">Not validated yet.</p>}</CardContent>
                </Card>
                <Card>
                  <CardHeader><CardTitle className="text-sm">Engine check</CardTitle><CardDescription>Imported and loaded by the engine itself, headless.</CardDescription></CardHeader>
                  <CardContent>
                    {engineReport ? <ValidationTable report={engineReport} />
                      : <p className="text-sm text-muted-foreground">{rec.stages["engine-import"]?.reason ?? rec.stages["engine-import"]?.error ?? "Not run."}</p>}
                  </CardContent>
                </Card>
              </TabsContent>

              <TabsContent value="licence" className="pt-2">
                <Card><CardContent className="pt-4">{rec.licence ? <LicencePanel licence={rec.licence} /> : <p className="text-sm text-muted-foreground">No result yet, so no licence summary.</p>}</CardContent></Card>
              </TabsContent>

              <TabsContent value="provenance" className="grid gap-4 pt-2">
                <Card>
                  <CardHeader><CardTitle className="text-sm">Artifacts</CardTitle><CardDescription>Every file each stage made, with its checksum, the tool and version, and what it came from.</CardDescription></CardHeader>
                  <CardContent className="overflow-x-auto">
                    <table className="w-full text-xs">
                      <thead className="text-left text-muted-foreground"><tr><th className="py-1">Artifact</th><th>Kind</th><th>Provider</th><th>Model / seed</th><th>From</th><th>Licence</th><th>sha256</th></tr></thead>
                      <tbody>
                        {Object.entries(rec.artifacts).map(([key, a]) => (
                          <tr key={key} className="border-t border-border/50">
                            <td className="py-1.5 pr-2"><button type="button" className="font-mono hover:underline" onClick={() => open(a.path)}>{key}</button></td>
                            <td className="pr-2">{a.kind}</td>
                            <td className="pr-2">{a.provider}{a.provider_version ? ` ${a.provider_version}` : ""}</td>
                            <td className="pr-2">{a.model ?? ""}{a.seed !== null && a.seed !== undefined ? ` · ${a.seed}` : ""}</td>
                            <td className="pr-2 font-mono">{a.parents.join(", ")}</td>
                            <td className="pr-2"><LicenceBadge classification={a.licence.classification} /></td>
                            <td className="font-mono text-muted-foreground" title={a.sha256}>{a.sha256.slice(0, 12)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader><CardTitle className="text-sm">Settings</CardTitle></CardHeader>
                  <CardContent><pre className="overflow-x-auto rounded-md bg-muted/40 p-3 text-xs">{JSON.stringify(rec.params, null, 2)}</pre>
                    <p className="mt-2 text-xs text-muted-foreground">Full manifest: <button type="button" className="font-mono hover:underline" onClick={() => open("version.json")}>{rec.version}/version.json</button></p>
                  </CardContent>
                </Card>
              </TabsContent>

              <TabsContent value="export" className="grid gap-4 pt-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-sm">Package</CardTitle>
                    <CardDescription>{rec.exported ? `The ${asset.engine} package: model, manifest, validation reports and LICENSES.md.` : "Not packaged: the pipeline has not reached the package stage."}</CardDescription>
                  </CardHeader>
                  <CardContent className="grid gap-4">
                    {rec.exported && (
                      <LibraryFileList files={Object.values(rec.artifacts).filter((a) => a.stage === "package").map((a) => ({ name: a.path, url: lib(a.path), bytes: a.bytes }))} onOpen={setOpened} />
                    )}
                    {rec.exported && (
                      <div className="grid gap-1.5">
                        <span className="text-xs text-muted-foreground">Copy the package into your game (e.g. your Godot project&apos;s assets folder). Existing files are never overwritten.</span>
                        <div className="flex gap-2">
                          <Input value={dest} onChange={(e) => setDest(e.target.value)} placeholder="/path/to/game/assets/props" className="font-mono text-xs" />
                          <Button onClick={exportTo} disabled={!dest || exporting}>{exporting ? <Loader2 className="animate-spin" /> : <FolderOutput />} Copy</Button>
                        </div>
                      </div>
                    )}
                  </CardContent>
                </Card>
              </TabsContent>
              <TabsContent value="compare" className="grid gap-4 pt-2">
                <Card>
                  <CardHeader><CardTitle className="text-sm">Compare versions</CardTitle><CardDescription>View two processed versions of this asset side by side.</CardDescription></CardHeader>
                  <CardContent>
                    <VersionCompare assetId={asset.id} versions={versionRecords} />
                  </CardContent>
                </Card>
                {versionRecords.length === 0 && tab === "compare" && <p className="text-sm text-muted-foreground">Loading versions…</p>}
              </TabsContent>
            </Tabs>
          </div>
        )}
      </div>
      <LibraryFileDialog file={opened} onClose={() => setOpened(null)} />
      {decideDialog && (
        <Dialog open={!!decideDialog} onOpenChange={(open) => !open && setDecideDialog(null)}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Decide on {decideDialog.stage}</DialogTitle>
              <DialogDescription>
                {`${decideDialog.stage} · ${decideDialog.when} gate on ${version}`}
              </DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 py-2">
              <Label htmlFor="approve-note">Note (optional)</Label>
              <Textarea id="approve-note" value={decideNote} onChange={(e) => setDecideNote(e.target.value)} rows={2} />
            </div>
            <DialogFooter>
              <Button onClick={() => setDecideDialog(null)}>Cancel</Button>
              <Button onClick={() => decideStage(decideDialog.stage, true)}>Approve</Button>
              <Button variant="destructive" onClick={() => decideStage(decideDialog.stage, false)}>
                Reject
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}
    </>
  );
}
