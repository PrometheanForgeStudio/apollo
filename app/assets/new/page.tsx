"use client";

import { AlertTriangle, Loader2, Play } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { PageHeader } from "@/components/page-header";
import { defaults, ParamForm, visible, type ParamValues } from "@/components/studio/param-form";
import { StageTimeline } from "@/components/studio/panels";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { usePoll } from "@/hooks/use-poll";
import { useProjectUrl } from "@/hooks/use-project-url";
import type { AssetDetail, PipelineInfo, PlanRow, VersionRecord } from "@/lib/studio-types";

const CATEGORIES = ["prop", "environment", "character", "sprite", "texture", "ui", "audio", "music", "vfx", "other"];

/** Pipelines on the roadmap, shown so the user knows they are coming, never as if they worked. */
const PLANNED = [
  { title: "Prop from a brief", note: "text → concept image → background removal → image-to-3D → prop-3d" },
  { title: "Character", note: "mesh → rig (Blender Rigify) → CC0 animations → engine check" },
  { title: "Sprite / pixel art", note: "image model → pixelise → background removal → atlas" },
  { title: "Texture (PBR)", note: "tileable albedo → seam fix → derived maps" },
  { title: "Music & sound", note: "ACE-Step / procedural SFX → loudness → loop check" },
];

export default function NewAssetPage() {
  const url = useProjectUrl();
  const router = useRouter();
  const search = useSearchParams();
  const reviseId = search.get("asset");
  const fromVersion = search.get("from");
  const { data: pipelines } = usePoll<PipelineInfo[]>(url("/api/studio/pipelines"), 0);
  const { data: asset } = usePoll<AssetDetail>(reviseId ? url(`/api/assets/${reviseId}`) : null, 0);
  const { data: source } = usePoll<VersionRecord>(reviseId && fromVersion ? url(`/api/assets/${reviseId}/versions/${fromVersion}`) : null, 0);

  const [name, setName] = useState("");
  const [category, setCategory] = useState("prop");
  const [engine, setEngine] = useState("godot");
  const [brief, setBrief] = useState("");
  const [pipelineId, setPipelineId] = useState("prop-3d");
  const [edits, setEdits] = useState<ParamValues>({});
  const [plan, setPlan] = useState<{ ok: boolean; plan?: PlanRow[]; error?: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const pipeline = useMemo(() => pipelines?.find((p) => p.id === pipelineId), [pipelines, pipelineId]);

  // The pipeline's defaults (or the revised version's settings), with the user's edits on top.
  const values = useMemo<ParamValues>(() => {
    if (!pipeline) return {};
    const base = defaults(pipeline.params);
    if (brief) base.brief = brief;
    if (source) for (const [k, v] of Object.entries(source.params)) if (k in base && v !== null && v !== undefined) base[k] = String(v);
    return { ...base, ...edits };
  }, [pipeline, source, edits, brief]);

  // Effective pipeline for creation: image or text guidance wins over the manual pick,
  // so what is shown and planned is exactly what will run.
  const effectivePipelineId = useMemo(() => {
    if (reviseId) return pipelineId;
    if (values.image) return "prop-3d";
    if (brief) return "prop-3d-from-brief";
    return pipelineId;
  }, [reviseId, pipelineId, values.image, brief]);

  const effectivePipeline = useMemo(() => pipelines?.find((p) => p.id === effectivePipelineId), [pipelines, effectivePipelineId]);

  // Effective param values for the effective pipeline.
  const runValues = useMemo<ParamValues>(() => {
    if (reviseId) return values;
    const base = defaults(effectivePipeline?.params ?? []);
    if (effectivePipelineId === "prop-3d" && values.image) return { ...base, source: "image", image: values.image };
    if (effectivePipelineId === "prop-3d-from-brief" && brief) return { ...base, brief };
    return values;
  }, [reviseId, values, brief, effectivePipeline, effectivePipelineId]);

  // The plan for the effective values: which provider does each stage, and does it fit this machine.
  useEffect(() => {
    if (!effectivePipeline || !Object.keys(runValues).length) return;
    const shown = Object.fromEntries(effectivePipeline.params.filter((p) => visible(p, runValues)).map((p) => [p.name, runValues[p.name]]));
    const timer = setTimeout(async () => {
      const res = await fetch(url("/api/studio/plan"), { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pipeline: effectivePipeline.id, params: { ...shown, engine: asset?.engine ?? engine } }) });
      setPlan(await res.json());
    }, 400);
    return () => clearTimeout(timer);
  }, [runValues, effectivePipeline, engine, asset, url]);

  async function start() {
    if (!effectivePipeline) return;
    setBusy(true);
    try {
      let id = reviseId;
      if (!id) {
        if (!name.trim()) throw new Error("Give the asset a name");
        const res = await fetch(url("/api/assets"), { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, category, engine, brief }) });
        const body = await res.json();
        if (!res.ok) throw new Error(body.error);
        id = body.id as string;
      }
      const params = Object.fromEntries(effectivePipeline.params.filter((p) => visible(p, runValues)).map((p) => [p.name, runValues[p.name]]));
      // The asset brief (kept with the asset) drives the concept stage; it is not a declared
      // param on prop-3d-from-brief, so inject it here instead of duplicating a second "Brief" input.
      if (effectivePipeline.id === "prop-3d-from-brief" && brief) params.brief = brief;
      const res = await fetch(url(`/api/assets/${id}/run`), { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pipeline: effectivePipeline.id, params, fromVersion: fromVersion ?? undefined }) });
      const job = await res.json();
      if (!res.ok) throw new Error(job.error);
      toast.success(job.status === "queued" ? "Queued behind other heavy work" : "Started");
      router.push(url(`/assets/${id}?job=${job.id}`));
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  }

  const blocked = plan && !plan.ok;
  return (
    <>
      <PageHeader title={reviseId ? `Revise ${asset?.name ?? reviseId}` : "New asset"}
        description={reviseId ? `A new version${fromVersion ? ` starting from ${fromVersion}'s settings` : ""}; earlier versions stay as they are` : "Describe it, pick a pipeline, check the plan, run"} />
      <div className="grid gap-4 p-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,440px)]">
        <div className="grid content-start gap-4">
          {!reviseId && (
            <Card>
              <CardHeader><CardTitle className="text-sm">The asset</CardTitle></CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-3">
                <div className="grid gap-1.5 sm:col-span-3">
                  <Label htmlFor="name">Name</Label>
                  <Input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Oak crate" autoFocus />
                </div>
                <div className="grid gap-1.5">
                  <Label>Category</Label>
                  <Select value={category} onValueChange={setCategory}>
                    <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent>{CATEGORIES.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
                  </Select>
                </div>
                <div className="grid gap-1.5">
                  <Label>Engine</Label>
                  <Select value={engine} onValueChange={setEngine}>
                    <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="godot">Godot 4</SelectItem>
                      <SelectItem value="unreal">Unreal 4 (import check + package)</SelectItem>
                      <SelectItem value="generic">Generic GLB</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid gap-1.5 sm:col-span-3">
                  <Label htmlFor="brief">Brief</Label>
                  <Textarea id="brief" value={brief} onChange={(e) => setBrief(e.target.value)} rows={2} placeholder="What it is, style, where it is used (kept with the asset)" />
                </div>
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Pipeline</CardTitle>
              <CardDescription>{effectivePipeline?.description}</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4">
              <div className="flex flex-wrap gap-1.5">
                {pipelines?.map((p) => (
                  <button key={p.id} type="button" onClick={() => { setPipelineId(p.id); setEdits({}); }}
                    className={`rounded-full border px-3 py-1 text-xs ${p.id === effectivePipelineId ? "border-primary bg-primary/15 text-primary" : "hover:border-primary/40"}`}>
                    {p.title}
                  </button>
                ))}
                {!reviseId && PLANNED.map((p) => (
                  <span key={p.title} title={`Planned: ${p.note}`} className="cursor-not-allowed rounded-full border border-dashed px-3 py-1 text-xs text-muted-foreground">
                    {p.title} · planned
                  </span>
                ))}
              </div>
              {effectivePipeline && <ParamForm params={effectivePipeline.params} values={runValues} onChange={setEdits} />}
            </CardContent>
          </Card>
        </div>
        <div className="grid content-start gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Plan</CardTitle>
              <CardDescription>What will run, with which tool, and whether this machine can run it. Nothing runs until you start.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3">
              {!plan && <p className="text-sm text-muted-foreground">Working out the plan…</p>}
              {blocked && (
                <div className="flex gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-2 text-xs text-red-200">
                  <AlertTriangle className="size-4 shrink-0" /> {plan?.error}
                </div>
              )}
              {plan?.plan && <StageTimeline plan={plan.plan} />}
              {plan?.plan?.some((r) => r.remote) && (
                <p className="text-xs text-violet-300">This plan uses a remote service: your inputs would leave this machine.</p>
              )}
              <Button onClick={start} disabled={busy || !effectivePipeline || !!blocked || (!reviseId && !name.trim())}>
                {busy ? <Loader2 className="animate-spin" /> : <Play />} {reviseId ? "Run the new version" : "Create and run"}
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}
